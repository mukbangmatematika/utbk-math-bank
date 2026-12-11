"""Smart UTBK LaTeX module parser: separates Materials/Formulas from Questions, handles pilgan/enumerate/theo/mdframed/TikZ/images."""

from pathlib import Path
import re
import uuid

from app.services.library.tex_importer import _extract_answer_and_solution, _extract_nested_options

IMAGE_REF_RE = re.compile(r"\\includegraphics(?:\[[^\]]*\])?\{([^}]+)\}")
TIKZ_RE = re.compile(r"\\begin\{tikzpicture\}.*?\\end\{tikzpicture\}", re.DOTALL)

UTBK_DOMAIN_KEYWORDS: list[tuple[str, list[str]]] = [
    ("Aljabar", ["aljabar", "algebra", "persamaan", "pertidaksamaan", "fungsi", "eksponen", "logaritma", "matriks", "barisan", "deret", "polinom"]),
    ("Geometri & Trigonometri", ["geometri", "geometry", "trigonometri", "segitiga", "lingkaran", "persegi", "sudut", "vektor", "transformasi"]),
    ("Bilangan & Operasi", ["bilangan", "teori bilangan", "fpb", "kpk", "modulo", "sisa pembagian", "aritmetika", "persentase"]),
    ("Kombinatorika & Peluang", ["kombinatorika", "peluang", "probabilitas", "permutasi", "kombinasi", "kaidah pencacahan"]),
    ("Statistika & Data", ["statistika", "rata-rata", "median", "modus", "simpangan", "data", "diagram"]),
    ("Kalkulus Dasar", ["limit", "turunan", "integral", "gradien garis singgung", "maksimum", "minimum"]),
    ("Logika & Penalaran", ["logika", "penalaran", "kuantor", "pernyataan", "kecukupan data"]),
]


def strip_latex_comments(text: str) -> str:
    """Remove unescaped % comments line-by-line while preserving \\%."""
    out_lines: list[str] = []
    for line in (text or "").splitlines():
        idx = 0
        cut = len(line)
        while idx < len(line):
            if line[idx] == "%":
                bs = 0
                j = idx - 1
                while j >= 0 and line[j] == "\\":
                    bs += 1
                    j -= 1
                if bs % 2 == 0:
                    cut = idx
                    break
            idx += 1
        out_lines.append(line[:cut])
    return "\n".join(out_lines)


def clean_image_ref(raw: str) -> str:
    """Normalize LaTeX \\includegraphics path by stripping whitespace and surrounding quotes."""
    return raw.strip().replace('"', "").replace("'", "").strip()


def extract_image_refs(text: str) -> list[str]:
    """Return unique cleaned image reference paths from \\includegraphics commands."""
    refs: list[str] = []
    seen: set[str] = set()
    for match in IMAGE_REF_RE.finditer(text or ""):
        cleaned = clean_image_ref(match.group(1))
        if cleaned and cleaned not in seen:
            seen.add(cleaned)
            refs.append(cleaned)
    return refs


def resolve_local_image(ref: str, base_dir: Path | None) -> Path | None:
    """Resolve a LaTeX \\includegraphics reference relative to base_dir (including subfolders & extensions)."""
    if base_dir is None or not base_dir.exists():
        return None
    cleaned = clean_image_ref(ref).replace("\\", "/")
    if not cleaned:
        return None
    candidate = (base_dir / cleaned).resolve()
    if candidate.is_file():
        return candidate
    for ext in (".png", ".jpg", ".jpeg", ".webp", ".pdf", ".PNG", ".JPG", ".JPEG"):
        with_ext = (base_dir / f"{cleaned}{ext}").resolve()
        if with_ext.is_file():
            return with_ext

    stem_name = Path(cleaned).name
    stem_low = Path(cleaned).stem.lower()
    search_dirs = [
        base_dir,
        base_dir / "images",
        base_dir / "img",
        base_dir / "figures",
        base_dir / "gambar",
        base_dir / "assets",
    ]
    for folder in search_dirs:
        if not folder.exists():
            continue
        direct = folder / stem_name
        if direct.is_file():
            return direct
        for ext in (".png", ".jpg", ".jpeg", ".webp", ".pdf"):
            alt = folder / f"{stem_name}{ext}"
            if alt.is_file():
                return alt
        try:
            for entry in folder.iterdir():
                if entry.is_file() and (
                    entry.name.lower() == stem_name.lower() or entry.stem.lower() == stem_low
                ):
                    return entry
        except OSError:
            pass
    # Fallback recursive search inside extracted temp folder
    try:
        for entry in base_dir.rglob("*"):
            if entry.is_file() and (
                entry.name.lower() == stem_name.lower() or entry.stem.lower() == stem_low
            ):
                return entry
    except OSError:
        pass
    return None


def _match_topic_domain(text: str) -> str | None:
    low = (text or "").lower()
    for domain_name, keywords in UTBK_DOMAIN_KEYWORDS:
        if any(kw in low for kw in keywords):
            return domain_name
    return None


def _find_matching_end(text: str, start_idx: int, env_name: str) -> int:
    end_pat = re.compile(rf"\\end\{{{re.escape(env_name)}\}}")
    token_pat = re.compile(rf"\\(begin|end)\{{{re.escape(env_name)}\}}")
    depth = 0
    for m in token_pat.finditer(text, start_idx):
        if m.group(1) == "begin":
            depth += 1
        else:
            depth -= 1
            if depth == 0:
                return m.end()
    m_end = end_pat.search(text, start_idx)
    return m_end.end() if m_end else len(text)


def _extract_brace_arg(text: str, open_brace_idx: int) -> tuple[str, int]:
    if open_brace_idx >= len(text) or text[open_brace_idx] != "{":
        return "", open_brace_idx
    depth = 0
    i = open_brace_idx
    while i < len(text):
        ch = text[i]
        if ch == "\\" and i + 1 < len(text):
            i += 2
            continue
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return text[open_brace_idx + 1 : i], i + 1
        i += 1
    return text[open_brace_idx + 1 :], len(text)


def _split_top_level_items(enum_body: str) -> list[str]:
    nested_envs = {"enumerate", "itemize", "pilgan", "oneparchoices", "choices", "description"}
    token_pat = re.compile(r"\\(begin|end)\{([a-zA-Z*]+)\}|\\item\b")
    depth = 0
    item_starts: list[int] = []
    for m in token_pat.finditer(enum_body):
        if m.group(1) == "begin":
            if m.group(2) in nested_envs:
                depth += 1
        elif m.group(1) == "end":
            if m.group(2) in nested_envs and depth > 0:
                depth -= 1
        else:
            if depth == 0:
                item_starts.append(m.start())

    if not item_starts:
        return []

    items: list[str] = []
    for idx, pos in enumerate(item_starts):
        end = item_starts[idx + 1] if idx + 1 < len(item_starts) else len(enum_body)
        chunk = enum_body[pos:end]
        chunk = re.sub(r"^\\item\s*(?:\[[^\]]*\])?\s*", "", chunk, count=1)
        items.append(chunk.strip())
    return items


def _clean_spacing_commands(tex: str) -> str:
    cleaned = tex.strip()
    cleaned = re.sub(
        r"(?:\s*\\(?:clearpage|newpage|vfill|columnbreak|vspace\*?\{[^}]*\}))+\s*$",
        "",
        cleaned,
    )
    cleaned = re.sub(r"\\(?:clearpage|newpage|vfill|columnbreak)\b", "", cleaned)
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)
    return cleaned.strip()


def _extract_choices(item_tex: str) -> tuple[str, dict[str, str], str]:
    """Extract MCQ choices from \\begin{pilgan}, \\begin{oneparchoices}, \\begin{choices}, nested enumerate, or (A)-(E)."""
    for env in ("pilgan", "oneparchoices", "choices"):
        m_start = re.search(rf"\\begin\{{{env}\}}(?:\[[^\]]*\])?", item_tex)
        if m_start:
            end_idx = _find_matching_end(item_tex, m_start.start(), env)
            inner = item_tex[m_start.end() : end_idx - len(f"\\end{{{env}}}")]
            choice_items = _split_top_level_items(inner)
            if not choice_items and env == "choices":
                choice_items = [
                    p.strip()
                    for p in re.split(r"\\(?:choice|CorrectChoice)\b", inner)[1:]
                    if p.strip()
                ]
            letters = ["A", "B", "C", "D", "E"]
            options = {
                letters[i]: _clean_spacing_commands(c)
                for i, c in enumerate(choice_items[: len(letters)])
            }
            stem = (item_tex[: m_start.start()] + "\n" + item_tex[end_idx:]).strip()
            return _clean_spacing_commands(stem), options, ("mcq_5" if options else "short_answer")

    stem, options = _extract_nested_options(item_tex)
    qtype = "mcq_5" if len(options) >= 2 else "short_answer"
    return _clean_spacing_commands(stem), options, qtype


def _classify_material_type(content: str) -> tuple[str, str | None]:
    m_theo = re.search(r"\\begin\{theo\}\[([^\]]+)\]", content)
    if m_theo:
        return "theorem", m_theo.group(1).strip()
    if r"\begin{table}" in content or r"\begin{tabular}" in content:
        return "table", None
    if re.search(r"\\textbf\{(?:Example|Contoh)\s*:?\}", content, re.IGNORECASE):
        return "worked_example", None
    if re.search(r"(?:Formula|Rumus|\\boxed\{)", content, re.IGNORECASE):
        return "formula", None
    if re.search(r"\\textbf\{(?:Notes?|Catatan|Ide|Idea)\s*:?\}", content, re.IGNORECASE):
        return "notes", None
    return "concept", None


def _is_meaningful_material(text: str) -> bool:
    stripped = _clean_spacing_commands(text)
    plain = re.sub(
        r"\\(?:noindent|centering|renewcommand\{[^}]*\}\{[^}]*\}|setlength\{[^}]*\}\{[^}]*\}|"
        r"definecolor\{[^}]*\}\{[^}]*\}\{[^}]*\}|newcommand\{[^}]*\}\{[^}]*\}|"
        r"arrayrulecolor\{[^}]*\}|fancyhead\[[^\]]*\]\{[^}]*\}|setcounter\{[^}]*\}\{[^}]*\})",
        "",
        stripped,
    )
    plain = re.sub(r"\s+", " ", plain).strip()
    if len(plain) < 18:
        return False
    has_rich = any(
        k in stripped
        for k in (
            r"\begin{theo}",
            r"\begin{mdframed}",
            r"\begin{tikzpicture}",
            r"\begin{table}",
            r"\begin{tabular}",
            r"\includegraphics",
            r"\boxed",
            r"\begin{align",
            r"\[",
            "Note",
            "Catatan",
            "Formula",
            "Rumus",
            "Definisi",
            "Teorema",
            "Sifat",
            "Contoh",
            "Example",
            "Ingat",
        )
    )
    return has_rich or len(plain) >= 60


def _split_chunk_into_material_and_questions(
    chunk: str,
    domain: str | None,
    section_title: str,
    subsection_title: str | None,
    materials_out: list[dict],
    questions_out: list[dict],
) -> None:
    subtopic_label = (
        f"{section_title} — {subsection_title}"
        if subsection_title and subsection_title.lower() not in section_title.lower()
        else section_title
    )
    subtopic_clean = re.sub(r"\s+", " ", subtopic_label).strip()

    protected_spans: list[tuple[int, int]] = []
    pos = 0
    prot_re = re.compile(r"\\begin\{(theo|mdframed|table|tikzpicture)\}")
    while pos < len(chunk):
        m = prot_re.search(chunk, pos)
        if not m:
            break
        end_pos = _find_matching_end(chunk, m.start(), m.group(1))
        protected_spans.append((m.start(), end_pos))
        pos = end_pos

    def _in_protected(idx: int) -> bool:
        return any(s <= idx < e for s, e in protected_spans)

    ex_marker_pat = re.compile(
        r"(?:\\noindent\s*)?(?:\\textbf\{)?\s*(?:Exercises?|Latihan(?:\s+Soal)?|Practice\s+Problems?|Soal(?:\s+Latihan)?|Bank\s+Soal)\s*:?\s*\}?",
        re.IGNORECASE,
    )
    split_idx: int | None = None
    for m in ex_marker_pat.finditer(chunk):
        if not _in_protected(m.start()) and r"\begin{enumerate}" in chunk[m.end() :]:
            split_idx = m.start()
            break

    if split_idx is None:
        enum_pat = re.compile(r"\\begin\{enumerate\}")
        for m in enum_pat.finditer(chunk):
            if _in_protected(m.start()):
                continue
            before_snippet = chunk[max(0, m.start() - 120) : m.start()]
            if re.search(
                r"(?:Notes?|Catatan|Tahu bahwa|Rumus Penting|Formula|Sifat|Langkah)\s*:?\s*(?:\\begin\{multicols\}\{\d+\})?\s*$",
                before_snippet,
                re.IGNORECASE,
            ):
                continue
            split_idx = m.start()
            m_wrap = re.search(
                r"\\begin\{(?:multicols|minipage)\}(?:\{[^}]*\})+\s*$", chunk[: m.start()]
            )
            if m_wrap:
                split_idx = m_wrap.start()
            break

    if split_idx is None:
        mat_part = chunk
        ex_part = ""
    else:
        mat_part = chunk[:split_idx]
        ex_part = chunk[split_idx:]

    mat_cleaned = _clean_spacing_commands(mat_part)
    if _is_meaningful_material(mat_cleaned):
        mat_type, box_title = _classify_material_type(mat_cleaned)
        materials_out.append(
            {
                "temp_id": f"mat-{uuid.uuid4().hex[:8]}",
                "topic": domain or section_title,
                "subtopic": subtopic_clean,
                "title": box_title or subtopic_clean,
                "material_type": mat_type,
                "content_latex": mat_cleaned,
                "has_tikz": bool(TIKZ_RE.search(mat_cleaned)),
                "image_refs": extract_image_refs(mat_cleaned),
            }
        )

    if not ex_part:
        return

    scan_pos = 0
    block_pat = re.compile(r"\\begin\{(enumerate|theo|mdframed)\}")
    q_counter = 0
    while scan_pos < len(ex_part):
        m = block_pat.search(ex_part, scan_pos)
        if not m:
            break
        env_name = m.group(1)
        end_pos = _find_matching_end(ex_part, m.start(), env_name)
        block_text = ex_part[m.start() : end_pos]
        scan_pos = end_pos

        if env_name in ("theo", "mdframed"):
            cleaned_box = _clean_spacing_commands(block_text)
            if _is_meaningful_material(cleaned_box):
                mat_type, box_title = _classify_material_type(cleaned_box)
                materials_out.append(
                    {
                        "temp_id": f"mat-{uuid.uuid4().hex[:8]}",
                        "topic": domain or section_title,
                        "subtopic": subtopic_clean,
                        "title": box_title or subtopic_clean,
                        "material_type": mat_type,
                        "content_latex": cleaned_box,
                        "has_tikz": bool(TIKZ_RE.search(cleaned_box)),
                        "image_refs": extract_image_refs(cleaned_box),
                    }
                )
            continue

        open_match = re.match(r"\\begin\{enumerate\}(?:\[[^\]]*\])?", block_text)
        inner_start = open_match.end() if open_match else len(r"\begin{enumerate}")
        inner_body = block_text[inner_start : -len(r"\end{enumerate}")]
        inner_body = re.sub(r"\\begin\{multicols\}\{\d+\}", "", inner_body)
        inner_body = re.sub(r"\\end\{multicols\}", "", inner_body)

        raw_items = _split_top_level_items(inner_body)
        for raw_item in raw_items:
            if not raw_item.strip():
                continue
            without_sol, answer, solution = _extract_answer_and_solution(raw_item)
            stem, options, qtype = _extract_choices(without_sol)
            if len(stem) < 5:
                continue
            q_counter += 1
            questions_out.append(
                {
                    "temp_id": f"q-{uuid.uuid4().hex[:8]}",
                    "topic": domain or section_title,
                    "subtopic": subtopic_clean,
                    "question_number": str(q_counter),
                    "question_type": qtype,
                    "question_latex": stem,
                    "options": options,
                    "correct_answer": answer,
                    "solution_latex": solution,
                    "has_tikz": bool(TIKZ_RE.search(stem)),
                    "image_refs": extract_image_refs(stem),
                }
            )


def parse_utbk_tex_document(
    raw_tex: str,
    filename: str | None = None,
    base_dir: Path | None = None,
) -> dict:
    """Parse a UTBK .tex module into separated Material blocks, Questions, and resolved image refs."""
    cleaned_full = strip_latex_comments(raw_tex)
    m_doc = re.search(r"\\begin\{document\}", cleaned_full)
    body = cleaned_full[m_doc.end() :] if m_doc else cleaned_full
    m_end = re.search(r"\\end\{document\}", body)
    if m_end:
        body = body[: m_end.start()]
    body = re.sub(r"\\maketitle\b", "", body).strip()

    materials: list[dict] = []
    questions: list[dict] = []

    heading_pat = re.compile(
        r"(\\section\*?\{|\\subsection\*?\{|\\fancyhead\[L\]\{|\\Large\s*\\textbf\{)"
    )
    events: list[tuple[int, int, str, str]] = []
    for m in heading_pat.finditer(body):
        token = m.group(1)
        brace_idx = m.end() - 1
        arg_text, end_idx = _extract_brace_arg(body, brace_idx)
        if token.startswith(r"\section"):
            kind = "section"
        elif token.startswith(r"\subsection"):
            kind = "subsection"
        elif token.startswith(r"\fancyhead"):
            kind = "fancyhead"
        else:
            kind = "banner"
        events.append((m.start(), end_idx, kind, arg_text.strip()))

    if not events:
        _split_chunk_into_material_and_questions(
            chunk=body,
            domain=_match_topic_domain(body[:600]),
            section_title=(Path(filename).stem if filename else "Materi & Soal UTBK"),
            subsection_title=None,
            materials_out=materials,
            questions_out=questions,
        )
    else:
        current_domain: str | None = None
        current_section = "Materi & Soal UTBK"
        current_subsection: str | None = None

        for idx, (_start, end, kind, arg_text) in enumerate(events):
            next_start = events[idx + 1][0] if idx + 1 < len(events) else len(body)
            content_after = body[end:next_start]

            if kind in ("banner", "fancyhead"):
                matched = _match_topic_domain(arg_text)
                if matched:
                    current_domain = matched
                if r"\begin{theo}" in content_after or r"\begin{enumerate}" in content_after:
                    m_theo_title = re.search(r"\\begin\{theo\}\[([^\]]+)\]", content_after)
                    fallback_sec = (
                        m_theo_title.group(1).strip() if m_theo_title else (current_domain or current_section)
                    )
                    _split_chunk_into_material_and_questions(
                        chunk=content_after,
                        domain=current_domain,
                        section_title=fallback_sec,
                        subsection_title=None,
                        materials_out=materials,
                        questions_out=questions,
                    )
            elif kind == "section":
                current_section = arg_text
                current_subsection = None
                domain_from_sec = _match_topic_domain(arg_text) or current_domain
                _split_chunk_into_material_and_questions(
                    chunk=content_after,
                    domain=domain_from_sec,
                    section_title=current_section,
                    subsection_title=None,
                    materials_out=materials,
                    questions_out=questions,
                )
            elif kind == "subsection":
                current_subsection = arg_text
                domain_from_sub = _match_topic_domain(f"{current_section} {arg_text}") or current_domain
                _split_chunk_into_material_and_questions(
                    chunk=content_after,
                    domain=domain_from_sub,
                    section_title=current_section,
                    subsection_title=current_subsection,
                    materials_out=materials,
                    questions_out=questions,
                )

    all_refs: list[str] = []
    seen_refs: set[str] = set()
    for item in materials + questions:
        for ref in item.get("image_refs", []):
            if ref not in seen_refs:
                seen_refs.add(ref)
                all_refs.append(ref)

    resolved_local: dict[str, str] = {}
    missing_refs: list[str] = []
    for ref in all_refs:
        found = resolve_local_image(ref, base_dir)
        if found:
            resolved_local[ref] = str(found)
        else:
            missing_refs.append(ref)

    return {
        "source_filename": filename or "pasted_module.tex",
        "found_image_refs": all_refs,
        "resolved_local_images": resolved_local,
        "missing_image_refs": missing_refs,
        "materials": materials,
        "questions": questions,
    }
