"""Exports selected Original or Modified questions into a clean Indonesian LaTeX (.tex) document."""

from app.models.question import OriginalQuestion


def render_questions_to_latex(
    questions: list[OriginalQuestion],
    title: str = "Kumpulan Soal UTBK Matematika",
    include_answers: bool = False,
    include_solutions: bool = False,
) -> str:
    """Build a standalone XeLaTeX/pdfLaTeX document from selected library questions."""
    escaped_title = title.replace("&", "\\&").replace("%", "\\%").replace("_", "\\_")

    lines: list[str] = [
        r"\documentclass[11pt,a4paper]{article}",
        r"\usepackage[utf8]{inputenc}",
        r"\usepackage[indonesian]{babel}",
        r"\usepackage{amsmath,amssymb,amsthm}",
        r"\usepackage{graphicx}",
        r"\usepackage{enumitem}",
        r"\usepackage[margin=2cm]{geometry}",
        "",
        f"\\title{{{escaped_title}}}",
        r"\date{\today}",
        "",
        r"\begin{document}",
        r"\maketitle",
        "",
        r"\begin{enumerate}[leftmargin=*, itemsep=1.2em]",
    ]

    for q in questions:
        meta_comment = (
            f"% {q.question_code} | Tahun: {getattr(q, 'year', None) or '-'} | Topik: {q.topic or '-'}"
        )
        lines.append(meta_comment)
        lines.append(r"\item " + (q.question_latex or "").strip())

        opts = q.options_json or {}
        if opts:
            lines.append(r"\begin{enumerate}[label=(\Alph*), itemsep=0.25em]")
            for key in sorted(opts.keys()):
                lines.append(f"  \\item {opts[key]}")
            lines.append(r"\end{enumerate}")

        if include_answers and q.correct_answer:
            lines.append(f"\\par\\textbf{{Kunci Jawaban:}} {q.correct_answer}")

        if include_solutions and q.solution_latex:
            lines.append(f"\\par\\textbf{{Pembahasan:}} {q.solution_latex}")

        lines.append("")

    lines.extend([r"\end{enumerate}", r"\end{document}", ""])
    return "\n".join(lines)
