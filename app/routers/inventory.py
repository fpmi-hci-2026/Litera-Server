"""Inventory & warehouse stock management endpoints."""

from __future__ import annotations

from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session, joinedload

from app.auth import require_roles
from app.database import get_db
from app.models import (
    Book,
    Branch,
    InventoryAction,
    InventoryTransaction,
    StockItem,
    User,
    UserRole,
)
from app.schemas import (
    BookAvailability,
    BranchStockSummary,
    InventoryAdjustRequest,
    StockItemOut,
)
from app.serializers import serialize_stock_item

router = APIRouter(prefix="/inventory", tags=["Inventory & Warehouse"])


@router.get("", response_model=List[StockItemOut])
def list_inventory(
    branch_id: Optional[str] = Query(default=None),
    book_id: Optional[str] = Query(default=None),
    low_stock_threshold: Optional[int] = Query(default=None, ge=0),
    db: Session = Depends(get_db),
    _current_user: User = Depends(require_roles(UserRole.WAREHOUSE_MANAGER, UserRole.ADMIN)),
) -> List[StockItemOut]:
    """List stock levels across all branches (Warehouse Manager / Admin)."""
    query = db.query(StockItem)
    if branch_id:
        query = query.filter(StockItem.branch_id == branch_id)
    if book_id:
        query = query.filter(StockItem.book_id == book_id)
    if low_stock_threshold is not None:
        query = query.filter((StockItem.quantity - StockItem.reserved) < low_stock_threshold)

    items = query.order_by(StockItem.updated_at.desc()).all()
    return [serialize_stock_item(item) for item in items]


@router.post("/adjust", response_model=StockItemOut)
def adjust_inventory(
    payload: InventoryAdjustRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.WAREHOUSE_MANAGER, UserRole.ADMIN)),
) -> StockItemOut:
    """Adjust stock item quantity and record an audit transaction."""
    stock_item = db.query(StockItem).filter(StockItem.id == payload.stock_item_id).first()
    if stock_item is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Складская позиция не найдена",
        )

    action_enum = InventoryAction(payload.action)
    if action_enum == InventoryAction.RESTOCK:
        if payload.delta_quantity <= 0:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Для пополнения (RESTOCK) delta_quantity должно быть положительным",
            )
        actual_delta = payload.delta_quantity
    elif action_enum == InventoryAction.WRITE_OFF:
        actual_delta = -abs(payload.delta_quantity)
        if actual_delta == 0:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Для списания (WRITE_OFF) укажите ненулевое количество",
            )
    else:
        actual_delta = payload.delta_quantity

    new_quantity = stock_item.quantity + actual_delta
    if new_quantity < 0 or new_quantity < stock_item.reserved:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                f"Недопустимый остаток: итоговое количество ({new_quantity}) "
                f"меньше зарезервированного ({stock_item.reserved})"
            ),
        )

    stock_item.quantity = new_quantity
    tx = InventoryTransaction(
        stock_item_id=stock_item.id,
        action=action_enum,
        delta_quantity=actual_delta,
        delta_reserved=0,
        performed_by=current_user.id,
        note=payload.note,
    )
    db.add(tx)
    db.commit()
    db.refresh(stock_item)
    return serialize_stock_item(stock_item)


@router.get("/{book_id}", response_model=BookAvailability)
def check_book_inventory(book_id: str, db: Session = Depends(get_db)) -> BookAvailability:
    """Check public stock availability for a specific book across branches."""
    book = db.query(Book).filter(Book.id == book_id, Book.is_active.is_(True)).first()
    if book is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Книга с указанным идентификатором не найдена",
        )

    stock_items = (
        db.query(StockItem)
        .options(joinedload(StockItem.branch))
        .filter(StockItem.book_id == book_id)
        .all()
    )

    branches_out: List[BranchStockSummary] = []
    total_available = 0
    for item in stock_items:
        branch: Optional[Branch] = item.branch
        if branch is None or not branch.is_active:
            continue
        avail = item.available
        total_available += avail
        branches_out.append(
            BranchStockSummary(
                branch_id=branch.id,
                branch_name=branch.name,
                available_quantity=avail,
                can_pickup_today=(avail > 0 and not branch.is_warehouse),
            )
        )

    return BookAvailability(
        book_id=book_id,
        total_available=total_available,
        branches=branches_out,
    )
