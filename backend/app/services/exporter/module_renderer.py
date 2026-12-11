"""Professional Indonesian LaTeX module generator for Original & Modified UTBK documents."""

from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class ModuleQuestionEntry:
    question_code: str
    question_source: str  # original | modified
    question_latex: str
    options_json: dict[str, str] | None = None
    correct_answer: str | None = None
    solution_latex: str | None = None
    year: int | None = None
    topic: str | None = None
    custom_number: str | None = None


@dataclass
class ModuleRenderConfig:
    title: str
    subtitle: str = "Modul Latihan & Pembahasan Matematika UTBK/SNBT"
    author: str = "Tutor Matematika"
    institution: str = "Program Persiapan UTBK/SNBT"
    module_type: str = "original_module"  # original_module | modified_simulation | mixed_custom
    output_mode: str = "questions_only"  # questions_only | answer_key | full_solutions
    include_cover: bool = True
    header_left: str = "UTBK/SNBT Matematika"
    header_right: str = ""
    footer_left: str = "Dokumen Privat Tutor"
    footer_right: str = "Halaman \\thepage"
    start_number: int = 1
    include_tikz: bool = True
    instructions: str = (
        "Kerjakan setiap soal dengan teliti. Pilihlah satu jawaban yang paling tepat "
        "dari pilihan (A), (B), (C), (D), atau (E)."
    )
    graphics_base_dir: Path | None = None
    compiler: str = "pdflatex"  # pdflatex | xelatex


def _tex_escape(text: str) -> str:
    """Escape plain metadata text (titles, headers, author) for LaTeX safety."""
    replacements = [
        ("\\", r"\textbackslash{}"),
        ("&", r"\&"),
        ("%", r"\%"),
        ("$", r"\$"),
        ("#", r"\#"),
        ("_", r"\_"),
        ("{", r"\{"),
        ("}", r"\}"),
        ("~", r"\textasciitilde{}"),
        ("^", r"\textasciicircum{}"),
    ]
    out = text or ""
    for src, dst in replacements:
        out = out.replace(src, dst)
    return out


def _module_badge(module_type: str) -> str:
    if module_type == "original_module":
        return "ORIGINAL UTBK MODULE"
    if module_type == "modified_simulation":
        return "MODIFIED UTBK SIMULATION MODULE"
    return "CUSTOM UTBK MODULE"


def render_module_latex(
    entries: list[ModuleQuestionEntry], config: ModuleRenderConfig
) -> str:
    """Render a complete, compilable Indonesian academic LaTeX module."""
    esc_title = _tex_escape(config.title)
    esc_subtitle = _tex_escape(config.subtitle)
    esc_author = _tex_escape(config.author)
    esc_inst = _tex_escape(config.institution)
    esc_hdr_l = _tex_escape(config.header_left or config.title)
    esc_hdr_r = _tex_escape(config.header_right or _module_badge(config.module_type))
    esc_ftr_l = _tex_escape(config.footer_left)
    ftr_r = config.footer_right or r"Halaman \thepage"

    preamble: list[str] = [
        r"\documentclass[11pt,a4paper]{article}",
    ]
    if config.compiler != "xelatex":
        preamble.extend(
            [
                r"\usepackage[utf8]{inputenc}",
                r"\usepackage[T1]{fontenc}",
            ]
        )

    preamble.extend(
        [
            r"\usepackage{amsmath,amssymb,amsthm}",
            r"\usepackage{graphicx}",
            r"\usepackage{array,booktabs}",
            r"\usepackage{enumitem}",
            r"\usepackage{xcolor}",
            r"\usepackage[margin=2.2cm, headheight=14pt]{geometry}",
            r"\usepackage{fancyhdr}",
        ]
    )

    if config.include_tikz:
        preamble.append(r"\usepackage{tikz}")

    if config.graphics_base_dir is not None:
        posix_dir = config.graphics_base_dir.resolve().as_posix().rstrip("/") + "/"
        preamble.append(f"\\graphicspath{{{{{posix_dir}}}}}")

    preamble.extend(
        [
            "",
            r"\pagestyle{fancy}",
            r"\fancyhf{}",
            f"\\lhead{{\\small\\color{{gray}} {esc_hdr_l}}}",
            f"\\rhead{{\\small\\color{{gray}} {esc_hdr_r}}}",
            f"\\lfoot{{\\small\\color{{gray}} {esc_ftr_l}}}",
            f"\\rfoot{{\\small\\color{{gray}} {ftr_r}}}",
            r"\renewcommand{\headrulewidth}{0.4pt}",
            r"\renewcommand{\footrulewidth}{0.4pt}",
            "",
            r"\begin{document}",
        ]
    )

    body: list[str] = []

    if config.include_cover:
        mode_label = {
            "questions_only": "Naskah Soal",
            "answer_key": "Kunci Jawaban",
            "full_solutions": "Kunci Jawaban \\& Pembahasan Lengkap",
        }.get(config.output_mode, "Naskah Soal")

        body.extend(
            [
                r"\begin{titlepage}",
                r"\centering",
                r"\vspace*{2.2cm}",
                f"{{\\large\\bfseries\\color{{gray}} {_module_badge(config.module_type)}\\par}}",
                r"\vspace{0.6cm}",
                f"{{\\Huge\\bfseries {esc_title}\\par}}",
                r"\vspace{0.5cm}",
                f"{{\\Large {esc_subtitle}\\par}}",
                r"\vspace{1.2cm}",
                f"{{\\large\\bfseries Mode Dokumen: {mode_label}\\par}}",
                r"\vspace{0.4cm}",
                f"{{\\normalsize Jumlah Soal: {len(entries)} butir\\par}}",
                r"\vspace{2.5cm}",
                r"\begin{minipage}{0.82\textwidth}",
                r"\centering",
                r"\textbf{Petunjuk Pengerjaan}\\[0.5em]",
                _tex_escape(config.instructions),
                r"\end{minipage}",
                r"\vfill",
                f"{{\\large\\bfseries {esc_author}\\par}}",
                f"{{\\normalsize {esc_inst}\\par}}",
                r"\vspace{0.4cm}",
                r"{\small \today\par}",
                r"\end{titlepage}",
                r"\setcounter{page}{1}",
            ]
        )
    else:
        body.extend(
            [
                r"\begin{center}",
                f"{{\\LARGE\\bfseries {esc_title}}}\\\\[0.3em]",
                f"{{\\normalsize {esc_subtitle}}}",
                r"\end{center}",
                r"\hrule",
                r"\vspace{0.8cm}",
            ]
        )

    if config.output_mode == "answer_key":
        body.extend(
            [
                r"\section*{Kunci Jawaban}",
                r"\begin{center}",
                r"\begin{tabular}{|c|l|c|l|}",
                r"\hline",
                r"\textbf{No.} & \textbf{Kode Soal} & \textbf{Kunci} & \textbf{Topik} \\",
                r"\hline",
            ]
        )
        for idx, entry in enumerate(entries):
            num = entry.custom_number or str(config.start_number + idx)
            ans = _tex_escape(entry.correct_answer or "-")
            code = _tex_escape(entry.question_code)
            topic = _tex_escape(entry.topic or "-")
            body.append(f"{_tex_escape(num)} & \\texttt{{{code}}} & \\textbf{{{ans}}} & {topic} \\\\")
            body.append(r"\hline")
        body.extend([r"\end{tabular}", r"\end{center}"])

    else:
        section_title = (
            "Pembahasan Lengkap" if config.output_mode == "full_solutions" else "Daftar Soal"
        )
        body.append(f"\\section*{{{section_title}}}")
        body.append(
            f"\\begin{{enumerate}}[leftmargin=*, itemsep=1.2em, start={max(1, config.start_number)}]"
        )

        for idx, entry in enumerate(entries):
            source_tag = "MODIFIED" if entry.question_source == "modified" else "ORIGINAL"
            body.append(f"% [{source_tag}] {entry.question_code}")

            item_prefix = (
                f"\\item[{_tex_escape(entry.custom_number)}.] "
                if entry.custom_number
                else r"\item "
            )
            body.append(item_prefix + (entry.question_latex or "").strip())

            opts = entry.options_json or {}
            if opts:
                body.append(r"\begin{enumerate}[label=(\Alph*), itemsep=0.25em, topsep=0.4em]")
                for key in sorted(opts.keys()):
                    body.append(f"  \\item {opts[key]}")
                body.append(r"\end{enumerate}")

            if config.output_mode == "full_solutions":
                ans_text = _tex_escape(entry.correct_answer or "-")
                body.append(f"\\par\\vspace{{0.3em}}\\textbf{{Kunci Jawaban:}} {ans_text}")
                sol = (entry.solution_latex or "").strip()
                if sol:
                    body.append(f"\\par\\textbf{{Pembahasan:}} {sol}")
                else:
                    body.append(r"\par\textit{Pembahasan belum tersedia.}")

            body.append("")

        body.append(r"\end{enumerate}")

    body.append(r"\end{document}")
    return "\n".join(preamble + [""] + body) + "\n"
