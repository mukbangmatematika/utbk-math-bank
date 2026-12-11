"""Database seeding helpers for initial UTBK/SNBT categories and default settings."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.category import Category
from app.models.system import SystemSetting

INITIAL_UTBK_CATEGORIES: list[tuple[str, str, str]] = [
    ("Penalaran Umum", "penalaran-umum", "Penalaran induktif, deduktif, dan kuantitatif umum"),
    (
        "Pengetahuan dan Pemahaman Umum",
        "pengetahuan-dan-pemahaman-umum",
        "Pemahaman kosakata, ide pokok, dan relasi makna",
    ),
    (
        "Pemahaman Bacaan dan Menulis",
        "pemahaman-bacaan-dan-menulis",
        "Ejaan, kalimat efektif, dan pemahaman wacana",
    ),
    (
        "Pengetahuan Kuantitatif",
        "pengetahuan-kuantitatif",
        "Aljabar, geometri, bilangan, fungsi, dan kecukupan data",
    ),
    (
        "Literasi dalam Bahasa Indonesia",
        "literasi-bahasa-indonesia",
        "Pemahaman teks sastra, sains, dan sosial berbahasa Indonesia",
    ),
    (
        "Literasi dalam Bahasa Inggris",
        "literasi-bahasa-inggris",
        "Reading comprehension dan inferensi teks berbahasa Inggris",
    ),
    (
        "Penalaran Matematika",
        "penalaran-matematika",
        "Pemodelan dan pemecahan masalah matematika kontekstual",
    ),
]


def seed_initial_data(db: Session) -> None:
    """Insert initial UTBK categories and default AI/budget settings idempotently."""
    existing_slugs = set(db.scalars(select(Category.slug)).all())
    for idx, (name, slug, description) in enumerate(INITIAL_UTBK_CATEGORIES, start=1):
        if slug not in existing_slugs:
            db.add(
                Category(
                    name=name,
                    slug=slug,
                    description=description,
                    is_active=True,
                    sort_order=idx,
                )
            )

    settings = get_settings()
    default_settings = {
        "ai_routing": {
            "ocr_model": settings.ai_default_ocr_model,
            "reasoning_model": settings.ai_default_reasoning_model,
            "monthly_budget_usd": settings.ai_monthly_budget_usd,
        },
        "storage_config": {
            "google_drive_enabled": settings.google_drive_enabled,
            "root_folder_name": settings.google_drive_root_folder_name,
        },
    }
    for key, value in default_settings.items():
        if db.get(SystemSetting, key) is None:
            db.add(SystemSetting(key=key, value_json=value))

    db.commit()
