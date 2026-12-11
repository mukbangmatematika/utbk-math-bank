"""Crops non-LaTeX diagrams/charts/figures from high-res source scans and links them in LaTeX."""

from pathlib import Path
import re
import uuid

from PIL import Image

from app.services.ai.base import ExtractedDiagramRegion
from app.services.storage.local_store import LocalStorageService


def _clamp(value: int, low: int, high: int) -> int:
    return max(low, min(high, value))


class DiagramCropperService:
    """Extracts figure regions from source images and rewrites <<FIGURE:...>> placeholders."""

    def __init__(self, local_store: LocalStorageService | None = None) -> None:
        self.local_store = local_store or LocalStorageService()

    def crop_and_attach(
        self,
        question_id: uuid.UUID,
        image_paths: list[Path],
        diagrams: list[ExtractedDiagramRegion],
        question_latex: str,
    ) -> tuple[str, list[tuple[str, Path]]]:
        """Crop each diagram region and replace <<FIGURE:label>> with \\includegraphics blocks."""
        if not diagrams:
            return question_latex, []

        saved_figures: list[tuple[str, Path]] = []
        updated_latex = question_latex

        for idx, diag in enumerate(diagrams, start=1):
            label = re.sub(r"[^A-Za-z0-9_-]+", "_", diag.figure_label or f"fig_{idx}")
            if diag.image_index < 0 or diag.image_index >= len(image_paths):
                continue
            if len(diag.box_2d) != 4:
                continue

            src_path = image_paths[diag.image_index]
            ymin, xmin, ymax, xmax = diag.box_2d
            if ymax <= ymin or xmax <= xmin:
                continue

            with Image.open(src_path) as img:
                w, h = img.size
                pad = 12
                left = _clamp(int((xmin / 1000.0) * w) - pad, 0, w - 1)
                top = _clamp(int((ymin / 1000.0) * h) - pad, 0, h - 1)
                right = _clamp(int((xmax / 1000.0) * w) + pad, left + 1, w)
                bottom = _clamp(int((ymax / 1000.0) * h) + pad, top + 1, h)

                cropped = img.crop((left, top, right, bottom)).convert("RGB")
                fig_filename = f"{label}.png"
                fig_dir = (self.local_store.base_dir / "figures" / str(question_id)).resolve()
                fig_dir.mkdir(parents=True, exist_ok=True)
                fig_path = fig_dir / fig_filename
                cropped.save(fig_path, format="PNG", optimize=True)

            saved_figures.append((label, fig_path))
            latex_include = (
                f"\\begin{{center}}\n"
                f"\\includegraphics[width=0.65\\linewidth]{{figures/{question_id}/{label}.png}}\n"
                f"\\end{{center}}"
            )
            placeholder = f"<<FIGURE:{diag.figure_label}>>"
            if placeholder in updated_latex:
                updated_latex = updated_latex.replace(placeholder, latex_include)
            else:
                updated_latex = f"{updated_latex}\n\n{latex_include}"

        return updated_latex, saved_figures
