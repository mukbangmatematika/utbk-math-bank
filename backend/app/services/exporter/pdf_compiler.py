"""Local LaTeX-to-PDF compiler wrapping MiKTeX / TeX Live (pdflatex / xelatex)."""

from dataclasses import dataclass
import os
from pathlib import Path
import shutil
import subprocess


@dataclass
class CompileResult:
    success: bool
    compiler_used: str | None
    pdf_path: Path | None
    log_excerpt: str


def find_latex_compiler(preferred: str = "pdflatex") -> tuple[str | None, str | None]:
    """Locate pdflatex or xelatex on PATH or standard Windows MiKTeX user install folders."""
    candidates = [preferred, "xelatex" if preferred == "pdflatex" else "pdflatex"]

    miktex_dirs = [
        Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "MiKTeX" / "miktex" / "bin" / "x64",
        Path("C:/Program Files/MiKTeX/miktex/bin/x64"),
    ]

    for binary in candidates:
        found = shutil.which(binary)
        if found:
            return binary, found
        for mdir in miktex_dirs:
            exe = mdir / f"{binary}.exe"
            if exe.exists():
                return binary, str(exe)

    return None, None


def compile_latex_to_pdf(
    tex_source: str, output_dir: Path, job_name: str, preferred_compiler: str = "pdflatex"
) -> CompileResult:
    """Write .tex source to output_dir and run local LaTeX compiler to build a PDF."""
    output_dir.mkdir(parents=True, exist_ok=True)
    tex_path = output_dir / f"{job_name}.tex"
    tex_path.write_text(tex_source, encoding="utf-8")

    compiler_name, compiler_exe = find_latex_compiler(preferred=preferred_compiler)
    if not compiler_exe:
        return CompileResult(
            success=False,
            compiler_used=None,
            pdf_path=None,
            log_excerpt=(
                "Compiler LaTeX (pdflatex/xelatex) tidak ditemukan di sistem. "
                "File .tex tetap tersimpan dan siap dikompilasi setelah MiKTeX/TeX Live terpasang."
            ),
        )

    cmd = [
        compiler_exe,
        "-interaction=nonstopmode",
        "-halt-on-error",
        f"-output-directory={str(output_dir)}",
        str(tex_path),
    ]

    try:
        proc = subprocess.run(
            cmd,
            cwd=str(output_dir),
            capture_output=True,
            text=True,
            timeout=90,
            check=False,
        )
    except subprocess.TimeoutExpired:
        return CompileResult(
            success=False,
            compiler_used=compiler_name,
            pdf_path=None,
            log_excerpt="Kompilasi LaTeX melebihi batas waktu 90 detik.",
        )
    except Exception as exc:
        return CompileResult(
            success=False,
            compiler_used=compiler_name,
            pdf_path=None,
            log_excerpt=f"Gagal menjalankan compiler LaTeX: {exc}",
        )

    pdf_path = output_dir / f"{job_name}.pdf"
    combined_log = (proc.stdout or "") + "\n" + (proc.stderr or "")
    tail_log = combined_log.strip()[-2500:]

    if proc.returncode == 0 and pdf_path.exists():
        return CompileResult(
            success=True,
            compiler_used=compiler_name,
            pdf_path=pdf_path,
            log_excerpt=tail_log,
        )

    return CompileResult(
        success=False,
        compiler_used=compiler_name,
        pdf_path=None,
        log_excerpt=tail_log or f"Compiler exited with code {proc.returncode}",
    )
