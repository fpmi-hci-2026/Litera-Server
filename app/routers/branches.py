"""Branches and pickup points router."""

from __future__ import annotations

from typing import List

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.cache import cache_service
from app.database import get_db
from app.models import Branch
from app.schemas import BranchOut
from app.serializers import serialize_branch

router = APIRouter(prefix="/branches", tags=["Branches"])


@router.get("", response_model=List[BranchOut])
def list_branches(db: Session = Depends(get_db)) -> List[BranchOut]:
    """Return all active branches and pickup hubs."""
    cached = cache_service.get_json("branches:all")
    if cached is not None:
        return [BranchOut(**item) for item in cached]

    branches = db.query(Branch).filter(Branch.is_active.is_(True)).order_by(Branch.name.asc()).all()
    result = [serialize_branch(b) for b in branches]
    cache_service.set_json("branches:all", [b.model_dump() for b in result], ttl_seconds=120)
    return result


@router.get("/{id}", response_model=BranchOut)
def get_branch_by_id(id: str, db: Session = Depends(get_db)) -> BranchOut:
    """Return branch details by UUID."""
    branch = db.query(Branch).filter(Branch.id == id, Branch.is_active.is_(True)).first()
    if branch is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Филиал с указанным идентификатором не найден",
        )
    return serialize_branch(branch)
