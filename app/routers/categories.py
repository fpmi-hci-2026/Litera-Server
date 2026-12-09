"""Categories router."""

from __future__ import annotations

from typing import List

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.cache import cache_service
from app.database import get_db
from app.models import Category
from app.schemas import CategoryOut

router = APIRouter(prefix="/categories", tags=["Categories"])


@router.get("", response_model=List[CategoryOut])
def list_categories(db: Session = Depends(get_db)) -> List[CategoryOut]:
    """Return all catalog categories."""
    cached = cache_service.get_json("categories:all")
    if cached is not None:
        return [CategoryOut(**item) for item in cached]

    categories = db.query(Category).order_by(Category.name.asc()).all()
    result = [CategoryOut.model_validate(cat) for cat in categories]
    cache_service.set_json("categories:all", [c.model_dump() for c in result], ttl_seconds=120)
    return result
