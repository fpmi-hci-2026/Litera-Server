"""Shopping cart CRUD and guest-to-user synchronization endpoints."""

from __future__ import annotations

from typing import List, Optional, Tuple

from fastapi import APIRouter, Depends, Header, HTTPException, status
from sqlalchemy import func
from sqlalchemy.orm import Session, joinedload

from app.auth import get_current_user, get_optional_user
from app.database import get_db
from app.models import Book, CartItem, StockItem, User
from app.schemas import (
    CartItemRequest,
    CartItemResponse,
    CartItemUpdateRequest,
    CartResponse,
    CartSyncRequest,
)
from app.serializers import serialize_book

router = APIRouter(prefix="/cart", tags=["Cart"])


def _get_book_available_stock(db: Session, book_id: str) -> int:
    total_avail = (
        db.query(func.coalesce(func.sum(StockItem.quantity - StockItem.reserved), 0))
        .filter(StockItem.book_id == book_id)
        .scalar()
    )
    return max(0, int(total_avail or 0))


def _query_cart_items(
    db: Session,
    current_user: Optional[User],
    session_id: Optional[str],
) -> List[CartItem]:
    query = db.query(CartItem).options(joinedload(CartItem.book))
    if current_user is not None:
        return (
            query.filter(CartItem.user_id == current_user.id)
            .order_by(CartItem.created_at.asc())
            .all()
        )
    if session_id:
        return (
            query.filter(CartItem.session_id == session_id, CartItem.user_id.is_(None))
            .order_by(CartItem.created_at.asc())
            .all()
        )
    return []


def _build_cart_response(
    db: Session,
    current_user: Optional[User],
    session_id: Optional[str],
) -> CartResponse:
    rows = _query_cart_items(db, current_user, session_id)
    items_out: List[CartItemResponse] = []
    items_count = 0
    subtotal = 0.0
    total_price = 0.0

    for row in rows:
        book = row.book
        if book is None or not book.is_active:
            continue
        base_price = float(book.price)
        effective_price = float(book.discount_price) if book.discount_price is not None else base_price
        line_total = round(effective_price * row.quantity, 2)
        items_count += row.quantity
        subtotal += round(base_price * row.quantity, 2)
        total_price += line_total

        items_out.append(
            CartItemResponse(
                id=row.id,
                book=serialize_book(book),
                quantity=row.quantity,
                item_total=line_total,
            )
        )

    subtotal = round(subtotal, 2)
    total_price = round(total_price, 2)
    discount_total = round(max(0.0, subtotal - total_price), 2)

    return CartResponse(
        items=items_out,
        items_count=items_count,
        subtotal=subtotal,
        discount_total=discount_total,
        total_price=total_price,
    )


def _resolve_owner(
    current_user: Optional[User],
    session_id: Optional[str],
) -> Tuple[Optional[str], Optional[str]]:
    if current_user is not None:
        return current_user.id, None
    if session_id and session_id.strip():
        return None, session_id.strip()
    raise HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail="Передайте заголовок session_id или JWT Bearer токен",
    )


def _upsert_cart_item(
    db: Session,
    user_id: Optional[str],
    session_id: Optional[str],
    book_id: str,
    add_quantity: int,
) -> None:
    book = db.query(Book).filter(Book.id == book_id, Book.is_active.is_(True)).first()
    if book is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Книга с указанным идентификатором не найдена",
        )

    existing_q = db.query(CartItem).filter(CartItem.book_id == book_id)
    if user_id is not None:
        existing_q = existing_q.filter(CartItem.user_id == user_id)
    else:
        existing_q = existing_q.filter(CartItem.session_id == session_id, CartItem.user_id.is_(None))
    existing = existing_q.first()

    new_quantity = (existing.quantity if existing is not None else 0) + add_quantity
    available = _get_book_available_stock(db, book_id)
    if new_quantity > available:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Превышен доступный остаток на складе (доступно: {available})",
        )

    if existing is not None:
        existing.quantity = new_quantity
    else:
        db.add(
            CartItem(
                user_id=user_id,
                session_id=session_id,
                book_id=book_id,
                quantity=add_quantity,
            )
        )


@router.get("", response_model=CartResponse)
def get_cart(
    session_id: Optional[str] = Header(default=None, alias="session_id"),
    current_user: Optional[User] = Depends(get_optional_user),
    db: Session = Depends(get_db),
) -> CartResponse:
    """Return current user's or guest session's shopping cart."""
    return _build_cart_response(db, current_user, session_id)


@router.post("/items", response_model=CartResponse)
def add_to_cart(
    payload: CartItemRequest,
    session_id: Optional[str] = Header(default=None, alias="session_id"),
    current_user: Optional[User] = Depends(get_optional_user),
    db: Session = Depends(get_db),
) -> CartResponse:
    """Add a book to cart or increment quantity."""
    user_id, guest_session = _resolve_owner(current_user, session_id)
    _upsert_cart_item(db, user_id, guest_session, payload.book_id, payload.quantity)
    db.commit()
    return _build_cart_response(db, current_user, guest_session)


def _find_owned_cart_item(
    db: Session,
    item_id: str,
    current_user: Optional[User],
    session_id: Optional[str],
) -> CartItem:
    item = db.query(CartItem).filter(CartItem.id == item_id).first()
    if item is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Позиция в корзине не найдена",
        )
    if current_user is not None:
        if item.user_id != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Позиция в корзине не найдена",
            )
    elif item.user_id is not None or (session_id and item.session_id != session_id):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Позиция в корзине не найдена",
        )
    return item


@router.patch("/items/{id}", response_model=CartResponse)
def update_cart_item_quantity(
    id: str,
    payload: CartItemUpdateRequest,
    session_id: Optional[str] = Header(default=None, alias="session_id"),
    current_user: Optional[User] = Depends(get_optional_user),
    db: Session = Depends(get_db),
) -> CartResponse:
    """Update quantity of a specific cart item."""
    item = _find_owned_cart_item(db, id, current_user, session_id)
    available = _get_book_available_stock(db, item.book_id)
    if payload.quantity > available:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Превышен доступный остаток на складе (доступно: {available})",
        )
    item.quantity = payload.quantity
    db.commit()
    effective_session = session_id or item.session_id
    return _build_cart_response(db, current_user, effective_session)


@router.delete("/items/{id}", response_model=CartResponse)
def remove_cart_item(
    id: str,
    session_id: Optional[str] = Header(default=None, alias="session_id"),
    current_user: Optional[User] = Depends(get_optional_user),
    db: Session = Depends(get_db),
) -> CartResponse:
    """Remove an item from the cart."""
    item = _find_owned_cart_item(db, id, current_user, session_id)
    effective_session = session_id or item.session_id
    db.delete(item)
    db.commit()
    return _build_cart_response(db, current_user, effective_session)


@router.post("/sync", response_model=CartResponse)
def sync_cart(
    payload: CartSyncRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CartResponse:
    """Merge guest cart items into authenticated user's cart."""
    for guest_item in payload.guest_items:
        book = db.query(Book).filter(Book.id == guest_item.book_id, Book.is_active.is_(True)).first()
        if book is None:
            continue
        available = _get_book_available_stock(db, guest_item.book_id)
        if available <= 0:
            continue

        existing = (
            db.query(CartItem)
            .filter(CartItem.user_id == current_user.id, CartItem.book_id == guest_item.book_id)
            .first()
        )
        desired_qty = min(99, available, (existing.quantity if existing else 0) + guest_item.quantity)
        if desired_qty <= 0:
            continue
        if existing is not None:
            existing.quantity = desired_qty
        else:
            db.add(
                CartItem(
                    user_id=current_user.id,
                    session_id=None,
                    book_id=guest_item.book_id,
                    quantity=desired_qty,
                )
            )
    db.commit()
    return _build_cart_response(db, current_user, None)
