"""Parses existing typed LaTeX (.tex) files or pasted LaTeX blocks into structured UTBK questions."""

from dataclasses import dataclass, field
import re


@dataclass
class ParsedTexQuestion:
    question_number: str | None
    question_latex: str
    options: dict[str, str] = field(default_factory=dict)
    correct_answer: str | None = None
    solution_latex: str | None = None
    question_type: str = "mcq_5"


def _strip_document_wrapper(tex: str) -> str:
    """Keep body between \\begin{document} and \\end{document} if present, stripping comments."""
    cleaned_lines = []
    for line in (tex or "").splitlines():
        # Strip unescaped % comments
        cleaned_lines.append(re.sub(r"(?<!\\)%.*$", "", line))
    body = "\n".join(cleaned_lines)

    begin_doc = re.search(r"\\begin\{document\}", body)
    if begin_doc:
        body = body[begin_doc.end() :]
    end_doc = re.search(r"\\end\{document\}", body)
    if end_doc:
        body = body[: end_doc.start()]

    body = re.sub(r"\\maketitle\b", "", body)
    return body.strip()


def _split_top_level_items(body: str) -> list[tuple[str | None, str]]:
    """Split top-level \\item entries while keeping nested enumerate/itemize blocks intact."""
    # Unwrap outer enumerate if the entire body is inside one
    outer = re.search(r"\\begin\{enumerate\}(?:\[[^\]]*\])?", body)
    if outer:
        # Walk with depth tracking to find top-level \item inside depth 1
        token_re = re.compile(
            r"(\\begin\{(?:enumerate|itemize)\}(?:\[[^\]]*\])?|"
            r"\\end\{(?:enumerate|itemize)\}|"
            r"\\item(?:\[([^\]]*)\])?)"
        )
        depth = 0
        positions: list[tuple[int, int, str | None]] = []
        end_pos = len(body)
        for m in token_re.finditer(body):
            tok = m.group(1)
            if tok.startswith(r"\begin{"):
                depth += 1
            elif tok.startswith(r"\end{"):
                if depth == 1 and positions:
                    end_pos = m.start()
                    break
                depth = max(0, depth - 1)
            elif tok.startswith(r"\item") and depth == 1:
                custom_lbl = m.group(2)
                if custom_lbl:
                    custom_lbl = custom_lbl.strip().rstrip(".")
                positions.append((m.start(), m.end(), custom_lbl))

        if positions:
            chunks: list[tuple[str | None, str]] = []
            for idx, (_, content_start, lbl) in enumerate(positions):
                next_start = positions[idx + 1][0] if idx + 1 < len(positions) else end_pos
                chunks.append((lbl or str(idx + 1), body[content_start:next_start].strip()))
            return chunks

    # Fallback: split by blank-line separated numbered blocks like "1. ..." or "1) ..."
    numbered = re.split(r"(?m)^(?=\s*\d+[\.\)]\s+)", body)
    chunks = []
    for part in numbered:
        part = part.strip()
        if not part:
            continue
        m = re.match(r"^(\d+)[\.\)]\s+([\s\S]+)$", part)
        if m:
            chunks.append((m.group(1), m.group(2).strip()))
        else:
            chunks.append((None, part))
    return chunks if chunks else ([("1", body)] if body else [])


def _extract_nested_options(block: str) -> tuple[str, dict[str, str]]:
    """Extract nested \\begin{enumerate}...\\end{enumerate} or inline (A)-(E) options."""
    enum_match = re.search(
        r"\\begin\{enumerate\}(?:\[[^\]]*\])?([\s\S]*?)\\end\{enumerate\}", block
    )
    if enum_match:
        inner = enum_match.group(1)
        raw_items = re.split(r"\\item(?:\[[^\]]*\])?\s*", inner)
        opt_values = [it.strip() for it in raw_items[1:] if it.strip()]
        if 2 <= len(opt_values) <= 5:
            keys = ["A", "B", "C", "D", "E"]
            options = {keys[i]: opt_values[i] for i in range(len(opt_values))}
            stem = (block[: enum_match.start()] + "\n" + block[enum_match.end() :]).strip()
            return stem, options

    # Fallback: line-based (A) ... or A. ... options
    lines = block.splitlines()
    stem_lines: list[str] = []
    options: dict[str, str] = {}
    current_opt: str | None = None
    for line in lines:
        opt_m = re.match(r"^\s*\(?([A-E])[\)\.]\s+(.*)$", line)
        if opt_m:
            current_opt = opt_m.group(1)
            options[current_opt] = opt_m.group(2).strip()
        elif current_opt and line.strip():
            options[current_opt] += " " + line.strip()
        else:
            if not current_opt:
                stem_lines.append(line)
            else:
                current_opt = None
                stem_lines.append(line)

    if len(options) >= 2:
        return "\n".join(stem_lines).strip(), options
    return block.strip(), {}


def _extract_answer_and_solution(block: str) -> tuple[str, str | None, str | None]:
    """Pull optional Kunci Jawaban and Pembahasan markers out of a question block."""
    answer: str | None = None
    solution: str | None = None
    remaining = block

    sol_match = re.search(
        r"(?:\\par\s*)?(?:\\textbf\{)?Pembahasan\s*:?\}?\s*:?\s*([\s\S]+)$",
        remaining,
        flags=re.IGNORECASE,
    )
    if sol_match:
        solution = sol_match.group(1).strip()
        remaining = remaining[: sol_match.start()].strip()

    ans_match = re.search(
        r"(?:\\par\s*)?(?:\\textbf\{)?Kunci(?:\s+Jawaban)?\s*:?\}?\s*:?\s*([^\n]+)",
        remaining,
        flags=re.IGNORECASE,
    )
    if ans_match:
        answer = ans_match.group(1).strip().strip("().")
        remaining = (remaining[: ans_match.start()] + "\n" + remaining[ans_match.end() :]).strip()

    return remaining, answer, solution


def parse_latex_questions(raw_tex: str) -> list[ParsedTexQuestion]:
    """Parse raw LaTeX source into a list of structured questions ready for direct import."""
    body = _strip_document_wrapper(raw_tex)
    if not body:
        return []

    raw_chunks = _split_top_level_items(body)
    parsed: list[ParsedTexQuestion] = []

    for idx, (num_label, chunk) in enumerate(raw_chunks, start=1):
        if not chunk.strip():
            continue
        without_sol, answer, solution = _extract_answer_and_solution(chunk)
        stem, options = _extract_nested_options(without_sol)
        if not stem:
            continue
        q_type = "mcq_5" if len(options) >= 2 else "short_answer"
        parsed.append(
            ParsedTexQuestion(
                question_number=num_label or str(idx),
                question_latex=stem,
                options=options,
                correct_answer=answer,
                solution_latex=solution,
                question_type=q_type,
            )
        )

    return parsed
