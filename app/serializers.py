"""Shared ORM-to-Pydantic serialization helpers."""

from __future__ import annotations

from typing import List

from app.models import Book, Branch, Order, OrderItem, StockItem
from app.schemas import (
    BookOut,
    BranchOut,
    OrderItemOut,
    OrderOut,
    StockItemOut,
)


def serialize_book(book: Book) -> BookOut:
    """Convert Book ORM model to BookOut schema."""
    return BookOut(
        id=book.id,
        isbn=book.isbn,
        title=book.title,
        author=book.author,
        category_id=book.category_id,
        price=float(book.price),
        discount_price=float(book.discount_price) if book.discount_price is not None else None,
        cover_url=book.cover_url,
        preview_pdf_url=book.preview_pdf_url,
        format=book.format,
        rating=float(book.rating),
        reviews_count=book.reviews_count,
        publication_year=book.publication_year,
        pages=book.pages,
    )


def serialize_branch(branch: Branch) -> BranchOut:
    """Convert Branch ORM model to BranchOut schema."""
    return BranchOut(
        id=branch.id,
        name=branch.name,
        address=branch.address,
        city=branch.city,
        phone=branch.phone,
        work_hours=branch.work_hours,
        latitude=float(branch.latitude) if branch.latitude is not None else None,
        longitude=float(branch.longitude) if branch.longitude is not None else None,
        is_warehouse=branch.is_warehouse,
    )


def serialize_stock_item(item: StockItem) -> StockItemOut:
    """Convert StockItem ORM model to StockItemOut schema."""
    return StockItemOut(
        id=item.id,
        book_id=item.book_id,
        branch_id=item.branch_id,
        quantity=item.quantity,
        reserved=item.reserved,
        available=item.available,
        shelf_location=item.shelf_location,
        updated_at=item.updated_at,
    )


def serialize_order(order: Order) -> OrderOut:
    """Convert Order ORM model to OrderOut schema."""
    items_out: List[OrderItemOut] = []
    for oi in order.items:
        items_out.append(_serialize_order_item(oi))

    return OrderOut(
        id=order.id,
        order_number=order.order_number,
        user_id=order.user_id,
        status=order.status,
        payment_status=order.payment_status,
        payment_method=order.payment_method,
        delivery_type=order.delivery_type,
        branch_id=order.branch_id,
        delivery_address=order.delivery_address,
        contact_phone=order.contact_phone,
        contact_name=order.contact_name,
        items_total=float(order.items_total),
        delivery_cost=float(order.delivery_cost),
        total_price=float(order.total_price),
        items=items_out,
        cancel_reason=order.cancel_reason,
        created_at=order.created_at,
        updated_at=order.updated_at,
    )


def _serialize_order_item(oi: OrderItem) -> OrderItemOut:
    book_title = oi.book.title if oi.book is not None else "Книга"
    return OrderItemOut(
        id=oi.id,
        book_id=oi.book_id,
        book_title=book_title,
        quantity=oi.quantity,
        unit_price=float(oi.unit_price),
        total_price=float(oi.total_price),
    )
