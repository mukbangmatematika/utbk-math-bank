"""CRUD endpoints for editable UTBK/SNBT categories."""

import re
import uuid

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import require_admin
from app.models.category import Category
from app.schemas.category import CategoryCreate, CategoryOut, CategoryUpdate

router = APIRouter(prefix="/categories", tags=["Categories"])


def _slugify(value: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")
    return slug or f"cat-{uuid.uuid4().hex[:6]}"


@router.get("", response_model=list[CategoryOut])
def list_categories(include_inactive: bool = False, db: Session = Depends(get_db)) -> list[Category]:
    """Return UTBK/SNBT categories ordered by sort_order."""
    stmt = select(Category).order_by(Category.sort_order.asc(), Category.name.asc())
    if not include_inactive:
        stmt = stmt.where(Category.is_active.is_(True))
    return list(db.scalars(stmt).all())


@router.post("", response_model=CategoryOut, status_code=201, dependencies=[Depends(require_admin)])
def create_category(payload: CategoryCreate, db: Session = Depends(get_db)) -> Category:
    """Create a new editable UTBK/SNBT category."""
    slug = _slugify(payload.slug or payload.name)
    duplicate = db.scalar(
        select(Category).where((Category.name == payload.name) | (Category.slug == slug))
    )
    if duplicate:
        raise HTTPException(status_code=409, detail="Category with this name or slug already exists.")

    category = Category(
        name=payload.name.strip(),
        slug=slug,
        description=payload.description,
        is_active=payload.is_active,
        sort_order=payload.sort_order,
    )
    db.add(category)
    db.commit()
    db.refresh(category)
    return category


@router.patch("/{category_id}", response_model=CategoryOut, dependencies=[Depends(require_admin)])
def update_category(
    category_id: uuid.UUID, payload: CategoryUpdate, db: Session = Depends(get_db)
) -> Category:
    """Update an existing category's name, description, order, or active flag."""
    category = db.get(Category, category_id)
    if not category:
        raise HTTPException(status_code=404, detail="Category not found.")

    update_data = payload.model_dump(exclude_unset=True)
    if "name" in update_data and update_data["name"]:
        new_name = update_data["name"].strip()
        conflict = db.scalar(
            select(Category).where(Category.name == new_name, Category.id != category_id)
        )
        if conflict:
            raise HTTPException(status_code=409, detail="Another category already uses this name.")
        category.name = new_name
        category.slug = _slugify(new_name)

    for field in ("description", "is_active", "sort_order"):
        if field in update_data:
            setattr(category, field, update_data[field])

    db.commit()
    db.refresh(category)
    return category
