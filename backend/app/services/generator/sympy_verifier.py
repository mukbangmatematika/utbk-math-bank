"""Independent mathematical verification using SymPy (safe expression parsing, no raw eval)."""

from dataclasses import dataclass
import re

import sympy as sp
from sympy.parsing.sympy_parser import (
    convert_xor,
    implicit_multiplication_application,
    parse_expr,
    standard_transformations,
)

SAFE_SYMPY_LOCALS = {
    "sqrt": sp.sqrt,
    "log": sp.log,
    "ln": sp.log,
    "exp": sp.exp,
    "sin": sp.sin,
    "cos": sp.cos,
    "tan": sp.tan,
    "pi": sp.pi,
    "E": sp.E,
    "Abs": sp.Abs,
    "Rational": sp.Rational,
    "factorial": sp.factorial,
    "binomial": sp.binomial,
    "x": sp.Symbol("x"),
    "y": sp.Symbol("y"),
    "n": sp.Symbol("n"),
}

TRANSFORMS = standard_transformations + (implicit_multiplication_application, convert_xor)


@dataclass
class VerificationResult:
    status: str  # verified | flagged_uncertain | unverified
    notes: str
    computed_value: str | None = None
    matching_option_keys: list[str] | None = None


def _latex_to_sympy_str(raw: str) -> str:
    """Convert common LaTeX numeric/algebraic expressions into SymPy-parseable syntax."""
    s = (raw or "").strip()
    s = s.replace("$", "").replace("\\,", "").replace("\\ ", "").replace(" ", "")
    s = s.replace("\\cdot", "*").replace("\\times", "*").replace("\\div", "/")
    s = s.replace("\\pi", "pi")
    # Convert \frac{a}{b} -> ((a)/(b)) iteratively for non-nested & simple nested fractions
    for _ in range(4):
        s_new = re.sub(r"\\frac\{([^{}]+)\}\{([^{}]+)\}", r"((\1)/(\2))", s)
        if s_new == s:
            break
        s = s_new
    # Convert \sqrt{a} -> sqrt(a)
    for _ in range(3):
        s_new = re.sub(r"\\sqrt\{([^{}]+)\}", r"sqrt(\1)", s)
        if s_new == s:
            break
        s = s_new
    s = s.replace("{", "(").replace("}", ")")
    return s


def _safe_parse(expr_str: str) -> sp.Expr | None:
    cleaned = _latex_to_sympy_str(expr_str)
    if not cleaned or len(cleaned) > 200:
        return None
    if any(bad in cleaned for bad in ("__", "import", "exec", "eval", "open", "os.", "sys.")):
        return None
    try:
        return parse_expr(cleaned, local_dict=SAFE_SYMPY_LOCALS, transformations=TRANSFORMS, evaluate=True)
    except Exception:
        return None


def _expressions_equal(a: sp.Expr, b: sp.Expr) -> bool:
    try:
        diff = sp.simplify(a - b)
        if diff == 0:
            return True
        if diff.is_number and abs(complex(diff.evalf())) < 1e-9:
            return True
        return False
    except Exception:
        return False


def verify_question_math(
    verification_expression: str | None,
    correct_answer: str | None,
    options: dict[str, str] | None,
    question_type: str = "mcq_5",
) -> VerificationResult:
    """Verify calculated answer with SymPy and check uniqueness among multiple-choice options."""
    if not verification_expression or not verification_expression.strip():
        return VerificationResult(
            status="flagged_uncertain",
            notes="Tidak ada ekspresi komputasi SymPy yang diberikan; wajib verifikasi manual.",
        )

    computed = _safe_parse(verification_expression)
    if computed is None:
        return VerificationResult(
            status="flagged_uncertain",
            notes=f"Ekspresi '{verification_expression}' tidak dapat diparsing oleh SymPy; periksa manual.",
        )

    computed_simplified = sp.simplify(computed)
    computed_str = str(computed_simplified)

    if question_type == "short_answer" or not options:
        if not correct_answer:
            return VerificationResult(
                status="flagged_uncertain",
                notes=f"SymPy menghitung {computed_str}, namun kunci jawaban belum diisi.",
                computed_value=computed_str,
            )
        ans_expr = _safe_parse(correct_answer)
        if ans_expr is not None and _expressions_equal(computed_simplified, ans_expr):
            return VerificationResult(
                status="verified",
                notes=f"Terverifikasi SymPy: nilai komputasi ({computed_str}) cocok dengan kunci jawaban.",
                computed_value=computed_str,
            )
        return VerificationResult(
            status="flagged_uncertain",
            notes=f"Ketidaksesuaian! SymPy menghitung {computed_str}, sedangkan kunci tercatat '{correct_answer}'.",
            computed_value=computed_str,
        )

    # Multiple-choice option uniqueness & distractor verification
    matching_keys: list[str] = []
    unparseable_keys: list[str] = []
    parsed_options: dict[str, sp.Expr] = {}

    for key, val in sorted(options.items()):
        parsed = _safe_parse(val)
        if parsed is None:
            unparseable_keys.append(key)
            continue
        parsed_options[key] = sp.simplify(parsed)
        if _expressions_equal(computed_simplified, parsed_options[key]):
            matching_keys.append(key)

    # Check duplicate distractor values
    duplicate_pairs: list[str] = []
    keys = list(parsed_options.keys())
    for i in range(len(keys)):
        for j in range(i + 1, len(keys)):
            if _expressions_equal(parsed_options[keys[i]], parsed_options[keys[j]]):
                duplicate_pairs.append(f"{keys[i]}={keys[j]}")

    if duplicate_pairs:
        return VerificationResult(
            status="flagged_uncertain",
            notes=(
                f"Terdeteksi opsi bernilai identik ({', '.join(duplicate_pairs)}). "
                f"SymPy menghitung {computed_str}."
            ),
            computed_value=computed_str,
            matching_option_keys=matching_keys,
        )

    normalized_key = (correct_answer or "").strip().upper()
    if len(matching_keys) == 1 and matching_keys[0].upper() == normalized_key and not unparseable_keys:
        return VerificationResult(
            status="verified",
            notes=(
                f"Terverifikasi SymPy: hasil = {computed_str}, tepat 1 opsi cocok ({matching_keys[0]}), "
                "seluruh distraktor unik."
            ),
            computed_value=computed_str,
            matching_option_keys=matching_keys,
        )

    if len(matching_keys) == 0:
        return VerificationResult(
            status="flagged_uncertain",
            notes=(
                f"Peringatan: hasil SymPy ({computed_str}) tidak cocok dengan opsi A–E mana pun "
                f"(kunci tercatat: {normalized_key or '-'})."
            ),
            computed_value=computed_str,
            matching_option_keys=matching_keys,
        )

    if len(matching_keys) > 1:
        return VerificationResult(
            status="flagged_uncertain",
            notes=(
                f"Ambigu! Lebih dari satu opsi cocok dengan hasil SymPy ({computed_str}): "
                f"{', '.join(matching_keys)}."
            ),
            computed_value=computed_str,
            matching_option_keys=matching_keys,
        )

    return VerificationResult(
        status="flagged_uncertain",
        notes=(
            f"Perlu cek manual: SymPy menghitung {computed_str} (cocok opsi {matching_keys}), "
            f"kunci tercatat '{normalized_key}', opsi non-numerik: {unparseable_keys}."
        ),
        computed_value=computed_str,
        matching_option_keys=matching_keys,
    )
