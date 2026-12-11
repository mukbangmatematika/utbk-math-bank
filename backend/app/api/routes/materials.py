"""UTBK Material & Formula Library + Smart .tex/.zip Importer routes."""

from datetime import datetime, timezone
import hashlib
import mimetypes
from pathlib import Path
import re
import shutil
import tempfile
from typing import Literal
import uuid
import zipfile

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import require_user
from app.models.category import Category
from app.models.material import MaterialBlock
from app.models.question import OriginalQuestion, QuestionImage, QuestionVersion
from app.models.system import SystemSetting
from app.models.user import User
from app.services.activity import record_activity
from app.services.library.smart_tex_parser import (
    IMAGE_REF_RE,
    TIKZ_RE,
    clean_image_ref,
    parse_utbk_tex_document,
)
from app.services.ocr.ocr_pipeline import _generate_question_code
from app.services.storage.gdrive import GoogleDriveService
from app.services.storage.local_store import LocalStorageService

router = APIRouter(prefix="/materials", tags=["Material & Formula Library + Smart Importer"])

UTBK_ASSET_DRIVE_MAP_KEY = "utbk_asset_drive_map"
UTBK_CUSTOM_TOPICS_KEY = "utbk_custom_topics"
UTBK_LATEX_BUNDLES_KEY = "utbk_latex_bundles"
DEFAULT_UTBK_TOPICS: list[str] = [
    "Aljabar",
    "Bilangan & Operasi",
    "Geometri & Trigonometri",
    "Kalkulus Dasar",
    "Kombinatorika & Peluang",
    "Logika & Penalaran",
    "Statistika & Data",
]
MaterialType = Literal["theorem", "formula", "concept", "worked_example", "notes", "table"]


class MaterialCreate(BaseModel):
    category_id: uuid.UUID | None = None
    year: int | None = None
    topic: str | None = Field(default=None, max_length=150)
    subtopic: str | None = Field(default=None, max_length=200)
    title: str | None = Field(default=None, max_length=255)
    material_type: MaterialType = "concept"
    content_latex: str = Field(min_length=2)
    tags_json: list[str] = Field(default_factory=list)


class MaterialUpdate(BaseModel):
    category_id: uuid.UUID | None = None
    year: int | None = None
    topic: str | None = Field(default=None, max_length=150)
    subtopic: str | None = Field(default=None, max_length=200)
    title: str | None = Field(default=None, max_length=255)
    material_type: MaterialType | None = None
    content_latex: str | None = None
    is_archived: bool | None = None


class MaterialOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    material_code: str
    category_id: uuid.UUID | None
    year: int | None
    topic: str | None
    subtopic: str | None
    title: str | None
    material_type: str
    content_latex: str
    has_tikz: bool
    has_image: bool
    asset_files_json: list[str] | None
    source_file_name: str | None
    tags_json: list[str] | None
    is_archived: bool
    created_at: datetime
    updated_at: datetime


class MaterialListOut(BaseModel):
    total: int
    available_topics: list[str]
    available_subtopics: list[str]
    items: list[MaterialOut]


class TopicCatalogOut(BaseModel):
    topics: list[str]


class TopicCreateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=80)


class TopicCreateOut(BaseModel):
    topic: str
    topics: list[str]


class SmartParseTexRequest(BaseModel):
    raw_tex: str = Field(min_length=1)
    filename: str | None = None


class ParsedMaterialCandidate(BaseModel):
    temp_id: str
    topic: str | None = None
    subtopic: str | None = None
    title: str | None = None
    material_type: str = "concept"
    content_latex: str
    has_tikz: bool = False
    image_refs: list[str] = Field(default_factory=list)


class ParsedQuestionCandidate(BaseModel):
    temp_id: str
    topic: str | None = None
    subtopic: str | None = None
    question_number: str | None = None
    question_type: str = "mcq_5"
    question_latex: str
    options: dict[str, str] = Field(default_factory=dict)
    correct_answer: str | None = None
    solution_latex: str | None = None
    has_tikz: bool = False
    image_refs: list[str] = Field(default_factory=list)


class SmartParseResponse(BaseModel):
    source_filename: str
    found_image_refs: list[str]
    resolved_assets: dict[str, str]
    missing_image_refs: list[str]
    materials: list[ParsedMaterialCandidate]
    questions: list[ParsedQuestionCandidate]


class SmartCommitRequest(BaseModel):
    bundle_id: str | None = None
    source_filename: str | None = None
    category_id: uuid.UUID | None = None
    year: int | None = None
    default_topic: str | None = None
    default_topics: list[str] = Field(default_factory=list)
    default_subtopic: str | None = None
    difficulty: Literal["easy", "medium", "hard", "hots"] = "medium"
    question_status: Literal["approved", "pending_review"] = "approved"
    materials: list[ParsedMaterialCandidate] = Field(default_factory=list)
    questions: list[ParsedQuestionCandidate] = Field(default_factory=list)


class SmartCommitResponse(BaseModel):
    materials_created: int
    questions_created: int
    material_ids: list[uuid.UUID]
    question_ids: list[uuid.UUID]


class StagedLatexBundleOut(BaseModel):
    bundle_id: str
    title: str
    filename: str
    tex_files: list[str]
    image_files: list[str]
    total_size_bytes: int
    gdrive_file_id: str | None = None
    category_id: str | None = None
    category_name: str | None = None
    year: int | None = None
    topics: list[str] = Field(default_factory=list)
    subtopic: str | None = None
    difficulty: str = "medium"
    question_status: str = "approved"
    status: str = "pending_antigravity"
    imported_materials_count: int = 0
    imported_questions_count: int = 0
    created_by: str | None = None
    created_at: str


class AssetUploadOut(BaseModel):
    asset_name: str
    latex_path: str
    gdrive_file_id: str | None = None


def _get_asset_drive_map(db: Session) -> dict[str, str]:
    row = db.get(SystemSetting, UTBK_ASSET_DRIVE_MAP_KEY)
    if row and isinstance(row.value_json, dict):
        return {str(k): str(v) for k, v in row.value_json.items()}
    return {}


def _get_latex_bundles(db: Session) -> list[dict]:
    row = db.get(SystemSetting, UTBK_LATEX_BUNDLES_KEY)
    if row and isinstance(row.value_json, list):
        return [dict(item) for item in row.value_json if isinstance(item, dict)]
    return []


def _save_latex_bundles(db: Session, bundles: list[dict]) -> None:
    row = db.get(SystemSetting, UTBK_LATEX_BUNDLES_KEY)
    if row:
        row.value_json = bundles
    else:
        db.add(SystemSetting(key=UTBK_LATEX_BUNDLES_KEY, value_json=bundles))
    db.flush()


def _save_asset_drive_map(db: Session, mapping: dict[str, str]) -> None:
    row = db.get(SystemSetting, UTBK_ASSET_DRIVE_MAP_KEY)
    if row:
        row.value_json = mapping
    else:
        db.add(SystemSetting(key=UTBK_ASSET_DRIVE_MAP_KEY, value_json=mapping))
    db.flush()


def _split_topics(raw: str | None) -> list[str]:
    out: list[str] = []
    seen: set[str] = set()
    for part in (raw or "").split(","):
        cleaned = " ".join(part.strip().split())
        if not cleaned:
            continue
        low = cleaned.lower()
        if low not in seen:
            seen.add(low)
            out.append(cleaned)
    return out


def _dedupe_topics(items: list[str]) -> list[str]:
    out: list[str] = []
    seen: set[str] = set()
    for item in items:
        for part in _split_topics(item):
            low = part.lower()
            if low not in seen:
                seen.add(low)
                out.append(part)
    return out


def _get_custom_topics(db: Session) -> list[str]:
    row = db.get(SystemSetting, UTBK_CUSTOM_TOPICS_KEY)
    if row and isinstance(row.value_json, list):
        return _dedupe_topics([str(x) for x in row.value_json])
    return []


def _save_custom_topics(db: Session, new_topics: list[str]) -> list[str]:
    merged = _dedupe_topics(_get_custom_topics(db) + new_topics)
    row = db.get(SystemSetting, UTBK_CUSTOM_TOPICS_KEY)
    if row:
        row.value_json = merged
    else:
        db.add(SystemSetting(key=UTBK_CUSTOM_TOPICS_KEY, value_json=merged))
    db.flush()
    return merged


def _collect_all_topics(db: Session) -> list[str]:
    mat_topics = list(
        db.scalars(
            select(MaterialBlock.topic)
            .where(
                MaterialBlock.deleted_at.is_(None),
                MaterialBlock.is_archived.is_(False),
                MaterialBlock.topic.is_not(None),
            )
            .distinct()
        ).all()
    )
    q_topics = list(
        db.scalars(
            select(OriginalQuestion.topic)
            .where(
                OriginalQuestion.deleted_at.is_(None),
                OriginalQuestion.is_archived.is_(False),
                OriginalQuestion.topic.is_not(None),
            )
            .distinct()
        ).all()
    )
    merged = _dedupe_topics(
        list(DEFAULT_UTBK_TOPICS)
        + _get_custom_topics(db)
        + [t for t in mat_topics if t]
        + [t for t in q_topics if t]
    )
    return sorted(merged, key=lambda s: s.lower())


def _copy_asset_and_sync(
    src_path: Path, db: Session, drive_map: dict[str, str]
) -> tuple[str, Path]:
    local_store = LocalStorageService()
    assets_dir = (local_store.base_dir / "utbk_assets").resolve()
    assets_dir.mkdir(parents=True, exist_ok=True)

    raw_bytes = src_path.read_bytes()
    digest = hashlib.sha256(raw_bytes).hexdigest()[:12]
    safe_stem = re.sub(r"[^a-zA-Z0-9_-]+", "_", src_path.stem)[:40] or "fig"
    ext = src_path.suffix.lower() or ".png"
    target_name = f"{safe_stem}_{digest}{ext}"
    target_path = assets_dir / target_name
    if not target_path.exists():
        target_path.write_bytes(raw_bytes)

    if target_name not in drive_map:
        try:
            gdrive = GoogleDriveService(db=db)
            status = gdrive.get_status()
            if status.enabled and status.authenticated:
                mime = mimetypes.guess_type(target_name)[0] or "image/png"
                up = gdrive.upload_file(
                    local_path=target_path,
                    mime_type=mime,
                    subfolder="02_Extracted_Figures",
                    target_name=f"utbk_asset_{target_name}",
                )
                drive_map[target_name] = up["file_id"]
        except Exception:
            pass
    return target_name, target_path


def _rewrite_includegraphics(tex: str, ref_to_copied: dict[str, str]) -> str:
    if not ref_to_copied:
        return tex

    def _repl(match: re.Match) -> str:
        full = match.group(0)
        raw_ref = match.group(1)
        cleaned = clean_image_ref(raw_ref)
        copied_name = ref_to_copied.get(cleaned) or ref_to_copied.get(raw_ref.strip())
        if not copied_name:
            return full
        idx = full.rfind("{")
        return f"{full[:idx]}{{utbk_assets/{copied_name}}}"

    return IMAGE_REF_RE.sub(_repl, tex)


def _extract_asset_filenames_from_tex(tex: str) -> list[str]:
    names: list[str] = []
    for match in re.finditer(r"utbk_assets/([A-Za-z0-9_.-]+)", tex or ""):
        fname = match.group(1)
        if fname not in names:
            names.append(fname)
    return names


@router.get("", response_model=MaterialListOut)
def list_materials(
    q: str | None = None,
    category_id: uuid.UUID | None = None,
    topic: str | None = None,
    subtopic: str | None = None,
    material_type: str | None = None,
    include_archived: bool = False,
    limit: int = 100,
    offset: int = 0,
    db: Session = Depends(get_db),
) -> MaterialListOut:
    """List reusable UTBK Material / Formula / Theorem blocks."""
    stmt = select(MaterialBlock).where(
        MaterialBlock.deleted_at.is_(None),
        MaterialBlock.is_archived.is_(include_archived),
    )
    if q and q.strip():
        kw = f"%{q.strip()}%"
        stmt = stmt.where(
            or_(
                MaterialBlock.material_code.ilike(kw),
                MaterialBlock.title.ilike(kw),
                MaterialBlock.topic.ilike(kw),
                MaterialBlock.subtopic.ilike(kw),
                MaterialBlock.content_latex.ilike(kw),
            )
        )
    if category_id is not None:
        stmt = stmt.where(MaterialBlock.category_id == category_id)
    if topic and topic.strip():
        stmt = stmt.where(MaterialBlock.topic.ilike(f"%{topic.strip()}%"))
    if subtopic and subtopic.strip():
        stmt = stmt.where(MaterialBlock.subtopic.ilike(f"%{subtopic.strip()}%"))
    if material_type and material_type.strip():
        stmt = stmt.where(MaterialBlock.material_type == material_type.strip())

    stmt = stmt.order_by(MaterialBlock.created_at.desc())
    all_rows = list(db.scalars(stmt).all())
    paged = all_rows[offset : offset + min(limit, 200)]

    topics = list(
        db.scalars(
            select(MaterialBlock.topic)
            .where(
                MaterialBlock.deleted_at.is_(None),
                MaterialBlock.is_archived.is_(False),
                MaterialBlock.topic.is_not(None),
            )
            .distinct()
            .order_by(MaterialBlock.topic.asc())
        ).all()
    )
    subtopics = list(
        db.scalars(
            select(MaterialBlock.subtopic)
            .where(
                MaterialBlock.deleted_at.is_(None),
                MaterialBlock.is_archived.is_(False),
                MaterialBlock.subtopic.is_not(None),
            )
            .distinct()
            .order_by(MaterialBlock.subtopic.asc())
        ).all()
    )
    return MaterialListOut(
        total=len(all_rows),
        available_topics=sorted(_dedupe_topics([t for t in topics if t]), key=lambda s: s.lower()),
        available_subtopics=[s for s in subtopics if s],
        items=[MaterialOut.model_validate(x) for x in paged],
    )


@router.get("/topics", response_model=TopicCatalogOut)
def list_utbk_topics(db: Session = Depends(get_db)) -> TopicCatalogOut:
    """List built-in, previously used, and custom UTBK topics."""
    return TopicCatalogOut(topics=_collect_all_topics(db))


@router.post("/topics", response_model=TopicCreateOut, status_code=201)
def create_utbk_topic(
    payload: TopicCreateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_user),
) -> TopicCreateOut:
    """Persist a new custom UTBK topic in the shared catalog."""
    cleaned = " ".join(payload.name.replace(",", " ").strip().split())
    if not cleaned:
        raise HTTPException(status_code=400, detail="Nama topik tidak boleh kosong.")
    existing = _collect_all_topics(db)
    match = next((t for t in existing if t.lower() == cleaned.lower()), None)
    if match:
        return TopicCreateOut(topic=match, topics=existing)

    _save_custom_topics(db, [cleaned])
    db.commit()
    record_activity(
        db,
        current_user,
        action="create_topic",
        entity_type="material",
        summary=f'Menambah topik baru "{cleaned}"',
    )
    return TopicCreateOut(topic=cleaned, topics=_collect_all_topics(db))


@router.post("", response_model=MaterialOut, status_code=201)
def create_material(
    payload: MaterialCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_user),
) -> MaterialOut:
    """Create a standalone Material / Formula / Theorem entry."""
    tex = payload.content_latex.strip()
    mat = MaterialBlock(
        material_code=f"MAT-{uuid.uuid4().hex[:6].upper()}",
        category_id=payload.category_id,
        year=payload.year,
        topic=payload.topic.strip() if payload.topic else None,
        subtopic=payload.subtopic.strip() if payload.subtopic else None,
        title=payload.title.strip() if payload.title else None,
        material_type=payload.material_type,
        content_latex=tex,
        has_tikz=bool(TIKZ_RE.search(tex)),
        has_image=bool(IMAGE_REF_RE.search(tex)),
        asset_files_json=_extract_asset_filenames_from_tex(tex) or None,
        tags_json=payload.tags_json or [],
    )
    db.add(mat)
    db.commit()
    db.refresh(mat)
    record_activity(
        db,
        current_user,
        action="create_material",
        entity_type="material",
        entity_id=mat.id,
        summary=f'Menambah materi {mat.material_code}: "{mat.title or mat.topic or "Tanpa Judul"}"',
    )
    return MaterialOut.model_validate(mat)


@router.patch("/{material_id}", response_model=MaterialOut)
def update_material(
    material_id: uuid.UUID,
    payload: MaterialUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_user),
) -> MaterialOut:
    """Update a Material / Formula block."""
    mat = db.get(MaterialBlock, material_id)
    if not mat or mat.deleted_at is not None:
        raise HTTPException(status_code=404, detail="Materi tidak ditemukan.")
    data = payload.model_dump(exclude_unset=True)
    for k, v in data.items():
        setattr(mat, k, v)
    if "content_latex" in data and mat.content_latex is not None:
        mat.has_tikz = bool(TIKZ_RE.search(mat.content_latex))
        mat.has_image = bool(IMAGE_REF_RE.search(mat.content_latex))
        mat.asset_files_json = _extract_asset_filenames_from_tex(mat.content_latex) or None
    db.commit()
    db.refresh(mat)
    record_activity(
        db,
        current_user,
        action="edit_material",
        entity_type="material",
        entity_id=mat.id,
        summary=f"Mengedit materi {mat.material_code}",
    )
    return MaterialOut.model_validate(mat)


@router.delete("/{material_id}", status_code=204)
def delete_material(
    material_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_user),
) -> None:
    """Delete a Material / Formula block."""
    mat = db.get(MaterialBlock, material_id)
    if not mat or mat.deleted_at is not None:
        raise HTTPException(status_code=404, detail="Materi tidak ditemukan.")
    code = mat.material_code
    db.delete(mat)
    db.commit()
    record_activity(
        db,
        current_user,
        action="delete_material",
        entity_type="material",
        entity_id=material_id,
        summary=f"Menghapus materi {code}",
    )


@router.get("/assets/{filename}")
def serve_utbk_asset(filename: str, db: Session = Depends(get_db)) -> FileResponse:
    """Serve an imported .tex/.zip image asset from utbk_assets (with Drive cache recovery)."""
    local_store = LocalStorageService()
    safe_name = Path(filename).name
    target = local_store.resolve_safe_path(f"utbk_assets/{safe_name}")
    if not target.exists():
        drive_map = _get_asset_drive_map(db)
        drive_id = drive_map.get(safe_name)
        if drive_id:
            try:
                gdrive = GoogleDriveService(db=db)
                st = gdrive.get_status()
                if st.enabled and st.authenticated:
                    gdrive.download_file(drive_id, target)
            except Exception:
                pass
    if not target.exists():
        raise HTTPException(status_code=404, detail="Gambar aset tidak ditemukan.")
    mime = mimetypes.guess_type(target.name)[0] or "image/png"
    return FileResponse(path=target, media_type=mime)


@router.post("/import/parse-tex", response_model=SmartParseResponse)
def parse_pasted_smart_tex(payload: SmartParseTexRequest) -> SmartParseResponse:
    """Auto-detect and split pasted LaTeX into Materials and Questions."""
    parsed = parse_utbk_tex_document(payload.raw_tex, filename=payload.filename)
    return SmartParseResponse(
        source_filename=parsed["source_filename"],
        found_image_refs=parsed["found_image_refs"],
        resolved_assets={},
        missing_image_refs=parsed["missing_image_refs"],
        materials=[ParsedMaterialCandidate(**m) for m in parsed["materials"]],
        questions=[ParsedQuestionCandidate(**q) for q in parsed["questions"]],
    )


@router.post("/import/parse-upload", response_model=SmartParseResponse)
async def parse_uploaded_tex_or_zip(
    files: list[UploadFile] = File(...),
    db: Session = Depends(get_db),
) -> SmartParseResponse:
    """Upload a .zip (containing .tex + PNG images) OR .tex + image files, split Materials & Questions."""
    if not files:
        raise HTTPException(status_code=400, detail="Minimal 1 file .tex atau .zip harus diunggah.")

    with tempfile.TemporaryDirectory(prefix="utbk_tex_") as tmp:
        tmp_dir = Path(tmp).resolve()
        for up in files:
            raw_name = up.filename or "upload.tex"
            safe_name = Path(raw_name).name
            content = await up.read()
            if not content:
                continue
            if safe_name.lower().endswith(".zip"):
                zip_path = tmp_dir / safe_name
                zip_path.write_bytes(content)
                try:
                    with zipfile.ZipFile(zip_path, "r") as zf:
                        for member in zf.infolist():
                            if member.is_dir():
                                continue
                            member_rel = Path(member.filename)
                            if member_rel.is_absolute() or ".." in member_rel.parts:
                                continue
                            dest = (tmp_dir / member_rel).resolve()
                            if not dest.is_relative_to(tmp_dir):
                                continue
                            dest.parent.mkdir(parents=True, exist_ok=True)
                            with zf.open(member) as src, open(dest, "wb") as out_fh:
                                shutil.copyfileobj(src, out_fh)
                except zipfile.BadZipFile as exc:
                    raise HTTPException(status_code=400, detail="File ZIP tidak valid atau rusak.") from exc
            else:
                dest = tmp_dir / safe_name
                dest.write_bytes(content)

        tex_candidates = sorted(
            p for p in tmp_dir.rglob("*") if p.is_file() and p.suffix.lower() in {".tex", ".txt"}
        )
        if not tex_candidates:
            raise HTTPException(
                status_code=400, detail="Tidak ditemukan file .tex di dalam unggahan atau arsip ZIP."
            )
        tex_file = tex_candidates[0]
        try:
            raw_tex = tex_file.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            raw_tex = tex_file.read_text(encoding="latin-1")

        parsed = parse_utbk_tex_document(
            raw_tex=raw_tex,
            filename=tex_file.name,
            base_dir=tex_file.parent,
        )

        drive_map = _get_asset_drive_map(db)
        ref_to_copied: dict[str, str] = {}
        for ref, local_src in list(parsed["resolved_local_images"].items()):
            copied_name, _copied_path = _copy_asset_and_sync(Path(local_src), db, drive_map)
            ref_to_copied[ref] = copied_name

        if ref_to_copied:
            _save_asset_drive_map(db, drive_map)
            db.commit()

        for m in parsed["materials"]:
            m["content_latex"] = _rewrite_includegraphics(m["content_latex"], ref_to_copied)
            m["image_refs"] = _extract_asset_filenames_from_tex(m["content_latex"])
        for q in parsed["questions"]:
            q["question_latex"] = _rewrite_includegraphics(q["question_latex"], ref_to_copied)
            q["image_refs"] = _extract_asset_filenames_from_tex(q["question_latex"])

        return SmartParseResponse(
            source_filename=parsed["source_filename"],
            found_image_refs=parsed["found_image_refs"],
            resolved_assets=ref_to_copied,
            missing_image_refs=parsed["missing_image_refs"],
            materials=[ParsedMaterialCandidate(**m) for m in parsed["materials"]],
            questions=[ParsedQuestionCandidate(**q) for q in parsed["questions"]],
        )


@router.post("/import/commit", response_model=SmartCommitResponse, status_code=201)
def commit_smart_tex_import(
    payload: SmartCommitRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_user),
) -> SmartCommitResponse:
    """Save separated Materials to MaterialBlock and Questions to OriginalQuestion."""
    if not payload.materials and not payload.questions:
        raise HTTPException(status_code=400, detail="Pilih minimal 1 materi atau soal untuk diimpor.")

    cat_slug = None
    if payload.category_id is not None:
        cat = db.get(Category, payload.category_id)
        if cat:
            cat_slug = cat.slug

    drive_map = _get_asset_drive_map(db)
    local_store = LocalStorageService()

    resolved_topics = _dedupe_topics(list(payload.default_topics) + _split_topics(payload.default_topic))
    if resolved_topics:
        _save_custom_topics(db, resolved_topics)
    joined_default_topic = ", ".join(resolved_topics)[:150] if resolved_topics else None

    mat_ids: list[uuid.UUID] = []
    for m in payload.materials:
        tex = m.content_latex.strip()
        if not tex:
            continue
        assets = _extract_asset_filenames_from_tex(tex)
        mat = MaterialBlock(
            material_code=f"MAT-{uuid.uuid4().hex[:6].upper()}",
            category_id=payload.category_id,
            year=payload.year,
            topic=joined_default_topic or (m.topic or "").strip() or None,
            subtopic=(payload.default_subtopic or m.subtopic or "").strip() or None,
            title=(m.title or m.subtopic or "").strip() or None,
            material_type=m.material_type if m.material_type in ("theorem", "formula", "concept", "worked_example", "notes", "table") else "concept",
            content_latex=tex,
            has_tikz=bool(TIKZ_RE.search(tex)),
            has_image=bool(assets or IMAGE_REF_RE.search(tex)),
            asset_files_json=assets or None,
            tags_json=resolved_topics or None,
            source_file_name=payload.source_filename,
        )
        db.add(mat)
        db.flush()
        mat_ids.append(mat.id)

    q_ids: list[uuid.UUID] = []
    for q in payload.questions:
        stem = q.question_latex.strip()
        if not stem:
            continue
        assets = _extract_asset_filenames_from_tex(stem)
        question = OriginalQuestion(
            question_code=_generate_question_code(payload.year, cat_slug),
            category_id=payload.category_id,
            year=payload.year,
            subject="Matematika",
            topic=joined_default_topic or (q.topic or "").strip() or None,
            subtopic=(payload.default_subtopic or q.subtopic or "").strip() or None,
            question_number=q.question_number,
            question_type=q.question_type,
            question_latex=stem,
            options_json=q.options,
            correct_answer=q.correct_answer,
            solution_latex=q.solution_latex,
            difficulty=payload.difficulty,
            status=payload.question_status,
            tags_json=resolved_topics or None,
            has_diagram=bool(assets or IMAGE_REF_RE.search(stem)),
            ocr_model_used="smart-tex-zip-import",
        )
        db.add(question)
        db.flush()

        for sort_idx, asset_fname in enumerate(assets):
            asset_path = local_store.resolve_safe_path(f"utbk_assets/{Path(asset_fname).name}")
            db.add(
                QuestionImage(
                    question_id=question.id,
                    image_role="extracted_diagram",
                    figure_label=Path(asset_fname).stem,
                    local_path=str(asset_path),
                    gdrive_file_id=drive_map.get(asset_fname),
                    sort_order=sort_idx,
                )
            )

        db.add(
            QuestionVersion(
                question_id=question.id,
                version_number=1,
                snapshot_json={
                    "question_latex": question.question_latex,
                    "options_json": question.options_json,
                    "correct_answer": question.correct_answer,
                    "solution_latex": question.solution_latex,
                    "topic": question.topic,
                    "difficulty": question.difficulty,
                    "status": question.status,
                },
                change_note=f"Smart .tex/.zip import ({payload.source_filename or 'manual'})",
            )
        )
        q_ids.append(question.id)

    if payload.bundle_id:
        bundles = _get_latex_bundles(db)
        changed_bundle = False
        for b in bundles:
            if b.get("bundle_id") == payload.bundle_id:
                b["status"] = "imported"
                b["imported_materials_count"] = len(mat_ids)
                b["imported_questions_count"] = len(q_ids)
                changed_bundle = True
                break
        if changed_bundle:
            _save_latex_bundles(db, bundles)

    db.commit()
    record_activity(
        db,
        current_user,
        action="smart_tex_import",
        entity_type="material",
        summary=f'Mengimpor {len(mat_ids)} materi & {len(q_ids)} soal dari "{payload.source_filename or "LaTeX"}"',
    )
    return SmartCommitResponse(
        materials_created=len(mat_ids),
        questions_created=len(q_ids),
        material_ids=mat_ids,
        question_ids=q_ids,
    )


@router.post("/import/stage-bundle", response_model=StagedLatexBundleOut, status_code=201)
async def stage_latex_bundle(
    files: list[UploadFile] = File(...),
    title: str = Form(""),
    category_id: str | None = Form(None),
    year: int | None = Form(None),
    topics: str = Form(""),
    subtopic: str | None = Form(None),
    difficulty: str = Form("medium"),
    question_status: str = Form("approved"),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_user),
) -> StagedLatexBundleOut:
    """Store an uploaded .zip (or .tex + images) bundle for clean processing by Antigravity."""
    non_empty: list[tuple[str, bytes]] = []
    for up in files:
        content = await up.read()
        if content:
            non_empty.append((Path(up.filename or "modul.tex").name, content))

    if not non_empty:
        raise HTTPException(status_code=400, detail="Minimal 1 file .zip atau .tex tidak boleh kosong.")

    bundle_id = uuid.uuid4().hex[:12]
    local_store = LocalStorageService()
    bundles_root = (local_store.base_dir / "latex_bundles").resolve()
    bundle_dir = (bundles_root / bundle_id).resolve()
    bundle_dir.mkdir(parents=True, exist_ok=True)
    bundle_zip_path = bundle_dir / "bundle.zip"

    tex_files: list[str] = []
    image_files: list[str] = []
    image_exts = {".png", ".jpg", ".jpeg", ".webp", ".pdf"}

    try:
        if len(non_empty) == 1 and non_empty[0][0].lower().endswith(".zip"):
            archive_name, raw_zip = non_empty[0]
            bundle_zip_path.write_bytes(raw_zip)
            try:
                with zipfile.ZipFile(bundle_zip_path, "r") as zf:
                    for member in zf.infolist():
                        if member.is_dir():
                            continue
                        rel = Path(member.filename)
                        if rel.is_absolute() or ".." in rel.parts or any(
                            p.startswith("__MACOSX") or p == ".DS_Store" for p in rel.parts
                        ):
                            continue
                        norm_name = "/".join(rel.parts)
                        suf = rel.suffix.lower()
                        if suf in {".tex", ".txt"}:
                            tex_files.append(norm_name)
                        elif suf in image_exts:
                            image_files.append(norm_name)
            except zipfile.BadZipFile as exc:
                shutil.rmtree(bundle_dir, ignore_errors=True)
                raise HTTPException(status_code=400, detail="File ZIP tidak valid atau rusak.") from exc
        else:
            zip_entries = [name for name, _ in non_empty if name.lower().endswith(".zip")]
            if zip_entries:
                shutil.rmtree(bundle_dir, ignore_errors=True)
                raise HTTPException(
                    status_code=400,
                    detail="Unggah 1 file .zip saja, atau pilih file .tex + gambar PNG/JPG tanpa .zip.",
                )
            archive_name = (
                f"{Path(non_empty[0][0]).stem}.zip"
                if non_empty[0][0]
                else f"modul_{bundle_id}.zip"
            )
            with zipfile.ZipFile(bundle_zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
                for fname, raw_bytes in non_empty:
                    zf.writestr(fname, raw_bytes)
                    suf = Path(fname).suffix.lower()
                    if suf in {".tex", ".txt"}:
                        tex_files.append(fname)
                    elif suf in image_exts:
                        image_files.append(fname)

        if not tex_files:
            shutil.rmtree(bundle_dir, ignore_errors=True)
            raise HTTPException(
                status_code=400,
                detail="Tidak ditemukan file .tex di dalam unggahan atau arsip ZIP.",
            )
    except HTTPException:
        raise
    except Exception:
        shutil.rmtree(bundle_dir, ignore_errors=True)
        raise

    parsed_topics = _split_topics(topics)
    if parsed_topics:
        _save_custom_topics(db, parsed_topics)

    clean_cat_id: str | None = None
    cat_name: str | None = None
    if category_id and category_id.strip():
        try:
            cat_uuid = uuid.UUID(category_id.strip())
            cat = db.get(Category, cat_uuid)
            if cat:
                clean_cat_id = str(cat.id)
                cat_name = cat.name
        except ValueError:
            pass

    gdrive_file_id: str | None = None
    try:
        gdrive = GoogleDriveService(db=db)
        st = gdrive.get_status()
        if st.enabled and st.authenticated:
            up = gdrive.upload_file(
                local_path=bundle_zip_path,
                mime_type="application/zip",
                subfolder="01_Original_Uploads",
                target_name=f"latex_bundle_{bundle_id}_{archive_name}",
            )
            gdrive_file_id = up.get("file_id")
    except Exception:
        pass

    clean_title = (title or "").strip() or Path(archive_name).stem
    clean_diff = difficulty if difficulty in {"easy", "medium", "hard", "hots"} else "medium"
    clean_status = question_status if question_status in {"approved", "pending_review"} else "approved"

    record = {
        "bundle_id": bundle_id,
        "title": clean_title,
        "filename": archive_name,
        "tex_files": sorted(tex_files),
        "image_files": sorted(image_files),
        "total_size_bytes": bundle_zip_path.stat().st_size,
        "gdrive_file_id": gdrive_file_id,
        "category_id": clean_cat_id,
        "category_name": cat_name,
        "year": year,
        "topics": parsed_topics,
        "subtopic": (subtopic or "").strip() or None,
        "difficulty": clean_diff,
        "question_status": clean_status,
        "status": "pending_antigravity",
        "imported_materials_count": 0,
        "imported_questions_count": 0,
        "created_by": current_user.username,
        "created_at": datetime.now(timezone.utc).isoformat(),
    }

    bundles = _get_latex_bundles(db)
    bundles.insert(0, record)
    _save_latex_bundles(db, bundles)
    db.commit()

    record_activity(
        db,
        current_user,
        action="stage_latex_bundle",
        entity_type="material",
        summary=f'Mengunggah paket LaTeX "{clean_title}" ({len(tex_files)} .tex, {len(image_files)} gambar) menunggu Antigravity',
    )
    return StagedLatexBundleOut(**record)


@router.get("/import/bundles", response_model=list[StagedLatexBundleOut])
def list_latex_bundles(db: Session = Depends(get_db)) -> list[StagedLatexBundleOut]:
    """List staged LaTeX/ZIP bundles uploaded for Antigravity processing."""
    return [StagedLatexBundleOut(**b) for b in _get_latex_bundles(db)]


@router.get("/import/bundles/{bundle_id}/download")
def download_latex_bundle(
    bundle_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_user),
) -> FileResponse:
    """Download the staged .zip bundle (with Google Drive cache-miss recovery)."""
    bundles = _get_latex_bundles(db)
    meta = next((b for b in bundles if b.get("bundle_id") == bundle_id), None)
    if not meta:
        raise HTTPException(status_code=404, detail="Paket modul LaTeX tidak ditemukan.")

    safe_bid = re.sub(r"[^a-zA-Z0-9_-]", "", bundle_id)
    local_store = LocalStorageService()
    bundles_root = (local_store.base_dir / "latex_bundles").resolve()
    target = (bundles_root / safe_bid / "bundle.zip").resolve()
    if not target.is_relative_to(bundles_root):
        raise HTTPException(status_code=400, detail="Bundle ID tidak valid.")
    target.parent.mkdir(parents=True, exist_ok=True)
    if not target.exists() and meta.get("gdrive_file_id"):
        try:
            gdrive = GoogleDriveService(db=db)
            st = gdrive.get_status()
            if st.enabled and st.authenticated:
                gdrive.download_file(str(meta["gdrive_file_id"]), target)
        except Exception:
            pass
    if not target.exists():
        raise HTTPException(status_code=404, detail="File ZIP paket modul tidak ditemukan di storage.")

    return FileResponse(
        path=target,
        media_type="application/zip",
        filename=str(meta.get("filename") or f"{bundle_id}.zip"),
    )


@router.delete("/import/bundles/{bundle_id}", status_code=204)
def delete_latex_bundle(
    bundle_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_user),
) -> None:
    """Delete a staged LaTeX/ZIP bundle from queue and disk."""
    bundles = _get_latex_bundles(db)
    meta = next((b for b in bundles if b.get("bundle_id") == bundle_id), None)
    if not meta:
        raise HTTPException(status_code=404, detail="Paket modul LaTeX tidak ditemukan.")

    remaining = [b for b in bundles if b.get("bundle_id") != bundle_id]
    _save_latex_bundles(db, remaining)

    safe_bid = re.sub(r"[^a-zA-Z0-9_-]", "", bundle_id)
    local_store = LocalStorageService()
    bundles_root = (local_store.base_dir / "latex_bundles").resolve()
    bundle_dir = (bundles_root / safe_bid).resolve()
    if bundle_dir.is_relative_to(bundles_root) and bundle_dir.exists():
        shutil.rmtree(bundle_dir, ignore_errors=True)

    db.commit()
    record_activity(
        db,
        current_user,
        action="delete_latex_bundle",
        entity_type="material",
        summary=f'Menghapus paket LaTeX "{meta.get("title") or bundle_id}"',
    )


@router.post("/import/upload-asset", response_model=AssetUploadOut, status_code=201)
async def upload_single_utbk_asset(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_user),
) -> AssetUploadOut:
    """Upload and Google-Drive-sync a single figure PNG/JPG for utbk_assets referencing."""
    raw_bytes = await file.read()
    if not raw_bytes:
        raise HTTPException(status_code=400, detail="File gambar aset kosong.")

    safe_name = Path(file.filename or "figure.png").name
    drive_map = _get_asset_drive_map(db)
    with tempfile.TemporaryDirectory(prefix="utbk_asset_") as tmp:
        tmp_path = Path(tmp) / safe_name
        tmp_path.write_bytes(raw_bytes)
        copied_name, _ = _copy_asset_and_sync(tmp_path, db, drive_map)

    _save_asset_drive_map(db, drive_map)
    db.commit()
    return AssetUploadOut(
        asset_name=copied_name,
        latex_path=f"utbk_assets/{copied_name}",
        gdrive_file_id=drive_map.get(copied_name),
    )
