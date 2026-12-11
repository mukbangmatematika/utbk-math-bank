"""Phase 7 tests: full backup ZIP, wipe-and-restore simulation, integrity check, safeguards, logs, and AI usage."""

import io
from pathlib import Path
import zipfile

from PIL import Image

from app.core.config import get_settings


def _make_png(color: tuple[int, int, int] = (50, 90, 140)) -> bytes:
    img = Image.new("RGB", (220, 160), color=color)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def test_full_backup_and_disaster_restore_simulation(test_client):
    # 1. Seed Original Question + Approved Modified Question with Provenance
    up = test_client.post(
        "/api/uploads",
        data={"title": "UTBK 2025 Geometri", "year": "2025"},
        files=[("files", ("geo1.png", _make_png(), "image/png"))],
    )
    assert up.status_code == 201
    doc_id = up.json()["id"]
    fid = up.json()["files"][0]["id"]

    imp_orig = test_client.post(
        "/api/ocr/import",
        json={
            "file_ids": [fid],
            "questions": [
                {
                    "question_number": "7",
                    "question_latex": "Luas segitiga dengan alas $6$ dan tinggi $4$ adalah $\\dots$",
                    "options": {"A": "10", "B": "12", "C": "14", "D": "16", "E": "24"},
                    "suggested_topic": "Geometri",
                }
            ],
        },
    )
    orig_id = imp_orig.json()["question_ids"][0]
    test_client.post(
        f"/api/reviews/questions/{orig_id}/decision",
        json={"action": "approve", "updates": {"correct_answer": "B"}},
    )

    imp_mod = test_client.post(
        "/api/generator/import",
        json={
            "reference_question_ids": [orig_id],
            "topic": "Geometri",
            "questions": [
                {
                    "question_latex": "Luas trapesium dengan sisi sejajar $4$ dan $8$ serta tinggi $5$ adalah $\\dots$",
                    "options": {"A": "20", "B": "25", "C": "30", "D": "35", "E": "40"},
                    "correct_answer": "C",
                    "solution_latex": "$L = \\frac{(4+8)\\times 5}{2} = 30$.",
                    "verification_expression": "(4 + 8) * 5 / 2",
                }
            ],
        },
    )
    mod_id = imp_mod.json()[0]["id"]
    test_client.post(f"/api/modified-questions/{mod_id}/decision", json={"action": "approve"})

    # Integrity check before backup -> ok
    int_ok = test_client.get("/api/system/integrity").json()
    assert int_ok["status"] == "ok"
    assert int_ok["checked_source_files"] == 1
    assert int_ok["missing_source_files_count"] == 0

    # 2. Create full portable backup ZIP
    bk_res = test_client.post(
        "/api/backups",
        json={"include_files": True, "label": "simulasi_utbk", "upload_to_drive": False},
    )
    assert bk_res.status_code == 201
    bk = bk_res.json()
    assert bk["valid"] is True
    assert bk["table_counts"]["original_questions"] == 1
    assert bk["table_counts"]["modified_questions"] == 1
    assert bk["file_count"] >= 1

    # Inspect downloaded ZIP contents (vendor-independent JSON + separate Original/Modified .tex)
    dl = test_client.get(f"/api/backups/{bk['filename']}/download")
    assert dl.status_code == 200
    with zipfile.ZipFile(io.BytesIO(dl.content)) as zf:
        names = set(zf.namelist())
        assert "manifest.json" in names
        assert "README.txt" in names
        assert "database/original_questions.json" in names
        assert "database/modified_questions.json" in names
        assert "latex/original_utbk_questions_approved.tex" in names
        assert "latex/modified_utbk_questions_approved.tex" in names

    # 3. Simulate disaster: delete modified question, delete original question, delete upload + scan file
    assert test_client.delete(f"/api/modified-questions/{mod_id}").status_code == 204
    assert test_client.delete(f"/api/library/questions/{orig_id}").status_code == 204
    assert test_client.delete(f"/api/uploads/{doc_id}?force=true").status_code == 204
    assert test_client.get("/api/library/questions").json()["total"] == 0
    assert len(test_client.get("/api/modified-questions?status=approved").json()) == 0

    # 4. Restore without proper confirmation text must be blocked (400)
    bad_restore = test_client.post(
        f"/api/backups/{bk['filename']}/restore",
        json={"confirm_text": "WRONG", "restore_files": True},
    )
    assert bad_restore.status_code == 400

    # 5. Execute real restore with confirmation -> recovers DB rows, provenance, and files on disk
    good_restore = test_client.post(
        f"/api/backups/{bk['filename']}/restore",
        json={"confirm_text": "RESTORE", "restore_files": True},
    )
    assert good_restore.status_code == 200
    restored = good_restore.json()
    assert restored["restored_counts"]["original_questions"] == 1
    assert restored["restored_counts"]["modified_questions"] == 1
    assert restored["files_restored"] >= 1
    assert restored["safety_backup"] is not None

    # Verify restored state end-to-end
    lib_after = test_client.get("/api/library/questions").json()
    assert lib_after["total"] == 1
    assert lib_after["items"][0]["id"] == orig_id

    mods_after = test_client.get("/api/modified-questions?status=approved").json()
    assert len(mods_after) == 1
    assert mods_after[0]["reference_links"][0]["original_question_id"] == orig_id

    int_after = test_client.get("/api/system/integrity").json()
    assert int_after["status"] == "ok"
    assert int_after["missing_source_files_count"] == 0


def test_overwrite_deletion_safeguards_version_rollback_and_logs(test_client):
    up = test_client.post(
        "/api/uploads",
        data={"title": "Safeguard Test", "year": "2025"},
        files=[("files", ("safe.png", _make_png(), "image/png"))],
    )
    doc_id = up.json()["id"]
    fid = up.json()["files"][0]["id"]

    imp = test_client.post(
        "/api/ocr/import",
        json={
            "file_ids": [fid],
            "questions": [{"question_latex": "Versi awal $x + 1 = 2$."}],
        },
    )
    qid = imp.json()["question_ids"][0]

    # Safe deletion guard: deleting SourceDocument while OriginalQuestion references it -> 409
    blocked_del = test_client.delete(f"/api/uploads/{doc_id}")
    assert blocked_del.status_code == 409

    # Overwrite protection: stale expected_updated_at -> 409 Conflict
    stale_patch = test_client.patch(
        f"/api/reviews/questions/{qid}",
        json={
            "question_latex": "Edit konflik",
            "expected_updated_at": "2020-01-01T00:00:00Z",
        },
    )
    assert stale_patch.status_code == 409

    # Valid edit then rollback to v1
    test_client.patch(
        f"/api/reviews/questions/{qid}",
        json={"question_latex": "Versi kedua $x + 5 = 10$."},
    )
    rollback = test_client.post(f"/api/reviews/questions/{qid}/restore-version/1")
    assert rollback.status_code == 200
    assert "Versi awal" in rollback.json()["question_latex"]
    assert len(rollback.json()["versions"]) == 3

    # Logs & extended AI usage endpoint respond cleanly
    logs = test_client.get("/api/system/logs").json()
    assert "log_file" in logs and isinstance(logs["lines"], list)

    usage = test_client.get("/api/ai/usage").json()
    assert "budget_utilization_pct" in usage
    assert "by_task" in usage and "by_model" in usage
