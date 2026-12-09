"""Books, catalog search, and preview reader endpoints."""

from __future__ import annotations

import math
from decimal import Decimal
from typing import Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import func, or_
from sqlalchemy.orm import Session, joinedload

from app.auth import require_roles
from app.cache import cache_service
from app.database import get_db
from app.models import Book, Branch, StockItem, User, UserRole
from app.schemas import (
    BookCreateRequest,
    BookDetail,
    BookListResponse,
    BookOut,
    BookPreviewResponse,
    BranchStockSummary,
    PreviewCallToAction,
)
from app.seed import SAMPLE_TEXTS
from app.serializers import serialize_book

router = APIRouter(prefix="/books", tags=["Books & Catalog"])


def _get_book_or_404(db: Session, book_id: str) -> Book:
    book = (
        db.query(Book)
        .options(joinedload(Book.stock_items).joinedload(StockItem.branch))
        .filter(Book.id == book_id, Book.is_active.is_(True))
        .first()
    )
    if book is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Книга с указанным идентификатором не найдена",
        )
    return book


@router.get("", response_model=BookListResponse)
def list_books(
    q: Optional[str] = Query(default=None, description="Поиск по названию, автору или ISBN"),
    category_id: Optional[str] = Query(default=None, description="UUID рубрики"),
    branch_id: Optional[str] = Query(default=None, description="UUID филиала с наличием"),
    min_price: Optional[float] = Query(default=None, ge=0),
    max_price: Optional[float] = Query(default=None, ge=0),
    in_stock: Optional[bool] = Query(default=None),
    sort: str = Query(
        default="popularity",
        pattern="^(popularity|price_asc|price_desc|rating|newest)$",
    ),
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
) -> BookListResponse:
    """Search, filter, sort, and paginate catalog books."""
    query = db.query(Book).filter(Book.is_active.is_(True))

    if q and q.strip():
        pattern = f"%{q.strip().lower()}%"
        query = query.filter(
            or_(
                func.lower(Book.title).like(pattern),
                func.lower(Book.author).like(pattern),
                func.lower(Book.isbn).like(pattern),
                func.lower(func.coalesce(Book.description, "")).like(pattern),
            )
        )

    if category_id:
        query = query.filter(Book.category_id == category_id)

    effective_price = func.coalesce(Book.discount_price, Book.price)
    if min_price is not None:
        query = query.filter(effective_price >= Decimal(str(min_price)))
    if max_price is not None:
        query = query.filter(effective_price <= Decimal(str(max_price)))

    if branch_id:
        branch_book_ids = (
            db.query(StockItem.book_id)
            .filter(
                StockItem.branch_id == branch_id,
                (StockItem.quantity - StockItem.reserved) > 0,
            )
        )
        query = query.filter(Book.id.in_(branch_book_ids))

    if in_stock is not None:
        stock_totals = (
            db.query(
                StockItem.book_id,
                func.coalesce(func.sum(StockItem.quantity - StockItem.reserved), 0).label("avail"),
            )
            .group_by(StockItem.book_id)
            .subquery()
        )
        query = query.outerjoin(stock_totals, Book.id == stock_totals.c.book_id)
        if in_stock:
            query = query.filter(func.coalesce(stock_totals.c.avail, 0) > 0)
        else:
            query = query.filter(func.coalesce(stock_totals.c.avail, 0) <= 0)

    sort_map = {
        "popularity": Book.reviews_count.desc(),
        "rating": Book.rating.desc(),
        "price_asc": effective_price.asc(),
        "price_desc": effective_price.desc(),
        "newest": Book.publication_year.desc(),
    }
    query = query.order_by(sort_map[sort], Book.title.asc())

    total = query.count()
    total_pages = math.ceil(total / limit) if total > 0 else 0
    books = query.offset((page - 1) * limit).limit(limit).all()

    return BookListResponse(
        items=[serialize_book(book) for book in books],
        total=total,
        page=page,
        limit=limit,
        total_pages=total_pages,
    )


@router.post("", response_model=BookOut, status_code=status.HTTP_201_CREATED)
def create_book(
    payload: BookCreateRequest,
    db: Session = Depends(get_db),
    _current_user: User = Depends(require_roles(UserRole.ADMIN, UserRole.CONTENT_MANAGER)),
) -> BookOut:
    """Create a new book entry (Admin or Content Manager)."""
    if payload.discount_price is not None and payload.discount_price > payload.price:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Цена со скидкой не может превышать базовую цену",
        )

    existing = db.query(Book).filter(Book.isbn == payload.isbn.strip()).first()
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Книга с таким ISBN уже существует",
        )

    book = Book(
        isbn=payload.isbn.strip(),
        title=payload.title.strip(),
        author=payload.author.strip(),
        category_id=payload.category_id,
        price=Decimal(str(payload.price)),
        discount_price=Decimal(str(payload.discount_price)) if payload.discount_price is not None else None,
        cover_url=payload.cover_url,
        preview_pdf_url=payload.preview_pdf_url,
        description=payload.description,
        publication_year=payload.publication_year,
        pages=payload.pages,
        format=payload.format,
    )
    db.add(book)
    db.commit()
    db.refresh(book)
    cache_service.delete_prefix("books:")
    return serialize_book(book)


@router.get("/{id}", response_model=BookDetail)
def get_book_by_id(id: str, db: Session = Depends(get_db)) -> BookDetail:
    """Return full book detail including per-branch stock availability."""
    book = _get_book_or_404(db, id)

    branch_summaries: List[BranchStockSummary] = []
    total_stock = 0
    for item in book.stock_items:
        branch: Optional[Branch] = item.branch
        if branch is None or not branch.is_active:
            continue
        avail = item.available
        total_stock += avail
        branch_summaries.append(
            BranchStockSummary(
                branch_id=branch.id,
                branch_name=branch.name,
                available_quantity=avail,
                can_pickup_today=(avail > 0 and not branch.is_warehouse),
            )
        )

    base = serialize_book(book).model_dump()
    return BookDetail(
        **base,
        description=book.description,
        total_stock=total_stock,
        available_branches=branch_summaries,
    )


@router.put("/{id}", response_model=BookOut)
def update_book(
    id: str,
    payload: BookCreateRequest,
    db: Session = Depends(get_db),
    _current_user: User = Depends(require_roles(UserRole.ADMIN, UserRole.CONTENT_MANAGER)),
) -> BookOut:
    """Update an existing book card (Admin or Content Manager)."""
    book = _get_book_or_404(db, id)

    if payload.discount_price is not None and payload.discount_price > payload.price:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Цена со скидкой не может превышать базовую цену",
        )

    isbn_owner = db.query(Book).filter(Book.isbn == payload.isbn.strip(), Book.id != id).first()
    if isbn_owner is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Другая книга уже использует указанный ISBN",
        )

    book.isbn = payload.isbn.strip()
    book.title = payload.title.strip()
    book.author = payload.author.strip()
    book.category_id = payload.category_id
    book.price = Decimal(str(payload.price))
    book.discount_price = Decimal(str(payload.discount_price)) if payload.discount_price is not None else None
    book.cover_url = payload.cover_url
    book.preview_pdf_url = payload.preview_pdf_url
    book.description = payload.description
    book.publication_year = payload.publication_year
    book.pages = payload.pages
    book.format = payload.format

    db.commit()
    db.refresh(book)
    cache_service.delete_prefix("books:")
    return serialize_book(book)


@router.delete("/{id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_book(
    id: str,
    db: Session = Depends(get_db),
    _current_user: User = Depends(require_roles(UserRole.ADMIN, UserRole.CONTENT_MANAGER)),
) -> Response:
    """Soft-delete a book from the active catalog."""
    book = _get_book_or_404(db, id)
    book.is_active = False
    db.commit()
    cache_service.delete_prefix("books:")
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/{id}/preview", response_model=BookPreviewResponse)
def get_book_preview(id: str, db: Session = Depends(get_db)) -> BookPreviewResponse:
    """Return metadata and protected stream link for the embedded preview reader."""
    cache_key = f"books:preview:{id}"
    cached: Optional[Dict[str, object]] = cache_service.get_json(cache_key)
    if cached is not None:
        return BookPreviewResponse(**cached)

    book = _get_book_or_404(db, id)
    effective_price = float(book.discount_price) if book.discount_price is not None else float(book.price)
    sample_text = SAMPLE_TEXTS.get(
        book.id,
        f"{book.title} — {book.author}.\n\n{book.description or 'Ознакомительный фрагмент издания.'}",
    )

    resp = BookPreviewResponse(
        book_id=book.id,
        title=book.title,
        author=book.author,
        preview_pages_count=min(24, max(8, (book.pages or 200) // 15)),
        stream_url=book.preview_pdf_url or f"https://reader.litera.by/stream/preview/{book.id}.epub",
        sample_text=sample_text,
        call_to_action=PreviewCallToAction(price=effective_price, currency="BYN"),
    )
    cache_service.set_json(cache_key, resp.model_dump(), ttl_seconds=120)
    return resp
