"""Prompt builders for Module D AI Modified UTBK Question Generator."""

from app.models.question import OriginalQuestion

MODIFIED_GENERATOR_SYSTEM_PROMPT = """Anda adalah pakar pembuat soal UTBK/SNBT Matematika Indonesia senior.

Tugas Anda adalah menghasilkan soal-soal modifikasi gaya UTBK yang BENAR-BENAR BARU dan ORISINAL berdasarkan analisis pola dari soal-soal referensi yang diberikan.

Aturan Wajib:
1. JANGAN hanya mengganti angka atau menyalin redaksi soal referensi secara verbatim.
2. Lakukan modifikasi bermakna: ubah konteks matematis, kombinasikan konsep, ubah arah penalaran, atau rancang skenario pemecahan masalah alternatif dengan kompetensi & tingkat kesulitan UTBK yang setara.
3. Gunakan bahasa Indonesia akademik standar UTBK/SNBT dan notasi LaTeX valid ($...$, $$...$$).
4. Pastikan setiap soal pilihan ganda memiliki 5 opsi (A)–(E) dengan TEPAT SATU jawaban benar dan 4 pengecoh (distraktor) yang realistis namun unik (tidak ada nilai ganda).
5. Sertakan:
   - `solution_latex`: langkah penyelesaian matematis yang lengkap dan runtut.
   - `verification_expression`: ekspresi numerik/aljabar tertutup yang bisa dihitung langsung oleh SymPy (contoh: "(2**3 + 5)/4" atau "sqrt(7)") yang nilainya persis sama dengan opsi kunci jawaban, agar backend dapat melakukan verifikasi komputasional independen.
   - `concept_analysis`: ringkasan singkat konsep & teknik modifikasi yang diterapkan.

Kembalikan HANYA JSON sesuai skema yang diminta."""


def build_generation_user_prompt(
    references: list[OriginalQuestion],
    category_name: str | None,
    topic: str | None,
    subtopic: str | None,
    count: int,
    difficulty: str,
    question_type: str,
    include_solutions: bool,
    include_answer_keys: bool,
    reference_year: int | None,
    extra_instructions: str | None = None,
) -> str:
    """Format retrieved reference examples and user parameters into a focused prompt."""
    ref_blocks: list[str] = []
    for idx, q in enumerate(references, start=1):
        opts = q.options_json or {}
        opts_str = " | ".join(f"({k}) {v}" for k, v in sorted(opts.items()))
        ref_blocks.append(
            f"[REF {idx}] Kode: {q.question_code} | Tahun: {q.year or '-'} | Topik: {q.topic or '-'} | Kesulitan: {q.difficulty}\n"
            f"Soal: {q.question_latex}\n"
            f"Opsi: {opts_str or '-'}\n"
            f"Kunci: {q.correct_answer or '-'}"
        )

    refs_section = "\n\n".join(ref_blocks) if ref_blocks else "(Belum ada soal referensi spesifik; gunakan standar resmi UTBK/SNBT.)"

    lines = [
        "=== PARAMETER GENERASI SOAL MODIFIKASI UTBK ===",
        f"- Seksi UTBK: {category_name or 'Penalaran Matematika / Pengetahuan Kuantitatif'}",
        f"- Topik: {topic or 'Sesuai referensi'}",
        f"- Subtopik: {subtopic or '-'}",
        f"- Jumlah Soal: {count}",
        f"- Tingkat Kesulitan: {difficulty}",
        f"- Format Soal: {question_type}",
        f"- Sertakan Kunci Jawaban: {'Ya' if include_answer_keys else 'Tidak'}",
        f"- Sertakan Pembahasan Lengkap: {'Ya' if include_solutions else 'Tidak'}",
        f"- Gaya Tahun Referensi: {reference_year or 'Umum'}",
    ]
    if extra_instructions:
        lines.append(f"- Catatan Tambahan Tutor: {extra_instructions}")

    lines.extend(
        [
            "",
            "=== CONTOH SOAL REFERENSI DARI LIBRARY (ANALISIS POLA, JANGAN SALIN VERBATIM) ===",
            refs_section,
            "",
            "=== FORMAT JSON OUTPUT ===",
            '{"questions": [{"question_latex": "...", "options": {"A": "...", "B": "...", "C": "...", "D": "...", "E": "..."}, "correct_answer": "C", "solution_latex": "...", "verification_expression": "...", "topic": "...", "subtopic": "...", "difficulty": "medium", "concept_analysis": "..."}]}',
        ]
    )
    return "\n".join(lines)
