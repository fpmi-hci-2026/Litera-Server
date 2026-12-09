"""Order lifecycle endpoints: list, create, detail, cancel, pay, status update."""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from typing import Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session, joinedload

from app.auth import get_current_user, require_roles
from app.database import get_db
from app.models import (
    Book,
    Branch,
    CartItem,
    DeliveryType,
    InventoryAction,
    InventoryTransaction,
    Order,
    OrderItem,
    OrderStatus,
    PaymentMethod,
    PaymentStatus,
    StockItem,
    User,
    UserRole,
)
from app.schemas import (
    OrderCancelRequest,
    OrderCreateRequest,
    OrderListResponse,
    OrderOut,
    OrderPayRequest,
    OrderStatusUpdateRequest,
    PaymentSessionResponse,
)
from app.serializers import serialize_order

router = APIRouter(prefix="/orders", tags=["Orders"])

DELIVERY_FEES: Dict[DeliveryType, Decimal] = {
    DeliveryType.COURIER: Decimal("5.00"),
    DeliveryType.POSTAL_SERVICE: Decimal("4.00"),
    DeliveryType.PICKUP_BRANCH: Decimal("0.00"),
}

CANCELLABLE_STATUSES = (
    OrderStatus.PENDING_PAYMENT,
    OrderStatus.PAID,
    OrderStatus.PROCESSING,
)


def _generate_order_number() -> str:
    date_part = datetime.now(timezone.utc).strftime("%Y%m%d")
    seq_val = str(uuid.uuid4().int % 100000).zfill(5)
    return f"LIT-{date_part}-{seq_val}"


def _load_order_or_404(db: Session, order_id: str) -> Order:
    order = (
        db.query(Order)
        .options(joinedload(Order.items).joinedload(OrderItem.book))
        .filter(Order.id == order_id)
        .first()
    )
    if order is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Заказ с указанным идентификатором не найден",
        )
    return order


def _assert_order_access(order: Order, user: User) -> None:
    if user.role in (UserRole.ADMIN, UserRole.WAREHOUSE_MANAGER):
        return
    if order.user_id != user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Недостаточно прав для доступа к данному заказу",
        )


def _select_stock_for_item(
    db: Session,
    book_id: str,
    branch_id: Optional[str],
    qty: int,
) -> StockItem:
    if branch_id:
        stock_item = (
            db.query(StockItem)
            .filter(StockItem.book_id == book_id, StockItem.branch_id == branch_id)
            .first()
        )
    else:
        stock_item = (
            db.query(StockItem)
            .filter(StockItem.book_id == book_id)
            .order_by((StockItem.quantity - StockItem.reserved).desc())
            .first()
        )

    available = stock_item.available if stock_item is not None else 0
    if stock_item is None or available < qty:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Недостаточно остатков книги '{book_id}' (запрошено: {qty}, доступно: {available})",
        )
    return stock_item


@router.get("", response_model=OrderListResponse)
def list_orders(
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=10, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> OrderListResponse:
    """List order history for current customer (or all orders for staff)."""
    query = db.query(Order).options(joinedload(Order.items).joinedload(OrderItem.book))
    if current_user.role not in (UserRole.ADMIN, UserRole.WAREHOUSE_MANAGER):
        query = query.filter(Order.user_id == current_user.id)

    total = query.count()
    orders = (
        query.order_by(Order.created_at.desc())
        .offset((page - 1) * limit)
        .limit(limit)
        .all()
    )
    return OrderListResponse(
        items=[serialize_order(o) for o in orders],
        total=total,
        page=page,
        limit=limit,
    )


@router.post("", response_model=OrderOut, status_code=status.HTTP_201_CREATED)
def create_order(
    payload: OrderCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> OrderOut:
    """Create a new order, reserve stock, and calculate delivery & bonus discounts."""
    if payload.delivery_type == DeliveryType.PICKUP_BRANCH:
        if not payload.branch_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Для самовывоза необходимо указать идентификатор филиала (branch_id)",
            )
        branch = (
            db.query(Branch)
            .filter(Branch.id == payload.branch_id, Branch.is_active.is_(True))
            .first()
        )
        if branch is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Указанный филиал самовывоза не найден",
            )
    elif not payload.delivery_address or not payload.delivery_address.strip():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Для выбранного типа доставки необходимо указать delivery_address",
        )

    if payload.bonus_points_to_spend > current_user.bonus_balance:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Недостаточно бонусных баллов на счете пользователя",
        )

    order_id = str(uuid.uuid4())
    items_total = Decimal("0.00")
    order_items: List[OrderItem] = []
    reserve_txs: List[InventoryTransaction] = []
    ordered_book_ids: List[str] = []
    assigned_branch_id = payload.branch_id

    for req_item in payload.items:
        book = db.query(Book).filter(Book.id == req_item.book_id, Book.is_active.is_(True)).first()
        if book is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Книга '{req_item.book_id}' не найдена в каталоге",
            )

        stock_item = _select_stock_for_item(db, book.id, payload.branch_id, req_item.quantity)
        stock_item.reserved += req_item.quantity
        if assigned_branch_id is None:
            assigned_branch_id = stock_item.branch_id

        unit_price = book.discount_price if book.discount_price is not None else book.price
        line_total = (unit_price * req_item.quantity).quantize(Decimal("0.01"))
        items_total += line_total
        ordered_book_ids.append(book.id)

        order_items.append(
            OrderItem(
                order_id=order_id,
                book_id=book.id,
                quantity=req_item.quantity,
                unit_price=unit_price,
                total_price=line_total,
            )
        )
        reserve_txs.append(
            InventoryTransaction(
                stock_item_id=stock_item.id,
                order_id=order_id,
                action=InventoryAction.RESERVE,
                delta_quantity=0,
                delta_reserved=req_item.quantity,
                performed_by=current_user.id,
                note=f"Резерв под заказ {order_id}",
            )
        )

    delivery_cost = DELIVERY_FEES[payload.delivery_type]
    bonus_discount = min(
        items_total,
        (Decimal(payload.bonus_points_to_spend) / Decimal("100")).quantize(Decimal("0.01")),
    )
    if payload.bonus_points_to_spend > 0:
        current_user.bonus_balance -= payload.bonus_points_to_spend

    total_price = max(Decimal("0.00"), items_total + delivery_cost - bonus_discount).quantize(
        Decimal("0.01")
    )

    order = Order(
        id=order_id,
        order_number=_generate_order_number(),
        user_id=current_user.id,
        branch_id=assigned_branch_id,
        status=OrderStatus.PENDING_PAYMENT,
        payment_method=payload.payment_method,
        payment_status=PaymentStatus.PENDING,
        items_total=items_total.quantize(Decimal("0.01")),
        delivery_cost=delivery_cost,
        total_price=total_price,
        delivery_type=payload.delivery_type,
        delivery_address=payload.delivery_address.strip() if payload.delivery_address else None,
        contact_phone=payload.contact_phone.strip(),
        contact_name=payload.contact_name.strip(),
    )
    db.add(order)
    db.flush()
    db.add_all(order_items)
    db.add_all(reserve_txs)

    if ordered_book_ids:
        (
            db.query(CartItem)
            .filter(CartItem.user_id == current_user.id, CartItem.book_id.in_(ordered_book_ids))
            .delete(synchronize_session=False)
        )

    db.commit()
    return serialize_order(_load_order_or_404(db, order.id))


@router.get("/{id}", response_model=OrderOut)
def get_order_by_id(
    id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> OrderOut:
    """Get detailed status and items for a single order."""
    order = _load_order_or_404(db, id)
    _assert_order_access(order, current_user)
    return serialize_order(order)


@router.post("/{id}/cancel", response_model=OrderOut)
def cancel_order(
    id: str,
    payload: OrderCancelRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> OrderOut:
    """Cancel an order and release reserved stock if still in a cancellable stage."""
    order = _load_order_or_404(db, id)
    _assert_order_access(order, current_user)

    if order.status not in CANCELLABLE_STATUSES:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Невозможно отменить заказ в статусе '{order.status.value}'",
        )

    reserve_txs = (
        db.query(InventoryTransaction)
        .filter(
            InventoryTransaction.order_id == order.id,
            InventoryTransaction.action == InventoryAction.RESERVE,
        )
        .all()
    )

    if reserve_txs:
        for rtx in reserve_txs:
            stk = db.query(StockItem).filter(StockItem.id == rtx.stock_item_id).first()
            if stk is not None:
                release_qty = min(stk.reserved, rtx.delta_reserved)
                stk.reserved -= release_qty
                db.add(
                    InventoryTransaction(
                        stock_item_id=stk.id,
                        order_id=order.id,
                        action=InventoryAction.RELEASE_RESERVE,
                        delta_quantity=0,
                        delta_reserved=-release_qty,
                        performed_by=current_user.id,
                        note=f"Отмена заказа: {payload.reason.strip()}",
                    )
                )
    else:
        for oi in order.items:
            stk_query = db.query(StockItem).filter(StockItem.book_id == oi.book_id)
            if order.branch_id:
                stk_query = stk_query.filter(StockItem.branch_id == order.branch_id)
            stk = stk_query.order_by(StockItem.reserved.desc()).first()
            if stk is not None and stk.reserved > 0:
                release_qty = min(stk.reserved, oi.quantity)
                stk.reserved -= release_qty

    if order.payment_status == PaymentStatus.CAPTURED:
        order.payment_status = PaymentStatus.REFUNDED
    order.status = OrderStatus.CANCELLED
    order.cancel_reason = payload.reason.strip()
    db.commit()
    return serialize_order(_load_order_or_404(db, order.id))


@router.post("/{id}/pay", response_model=PaymentSessionResponse)
def pay_order(
    id: str,
    payload: OrderPayRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> PaymentSessionResponse:
    """Initialize online payment and mark pending order as PAID."""
    order = _load_order_or_404(db, id)
    _assert_order_access(order, current_user)

    if order.status != OrderStatus.PENDING_PAYMENT or order.payment_status == PaymentStatus.CAPTURED:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Заказ уже оплачен или отменен",
        )

    order.payment_method = PaymentMethod(payload.payment_method)
    order.payment_status = PaymentStatus.CAPTURED
    order.status = OrderStatus.PAID
    db.commit()

    payment_id = f"pay_session_{uuid.uuid4().hex[:10]}"
    expires_at = datetime.now(timezone.utc) + timedelta(minutes=15)
    return PaymentSessionResponse(
        payment_id=payment_id,
        payment_url=f"https://secure-bank.by/checkout/{payment_id}",
        expires_at=expires_at,
    )


@router.patch("/{id}/status", response_model=OrderOut)
def update_order_status(
    id: str,
    payload: OrderStatusUpdateRequest,
    current_user: User = Depends(require_roles(UserRole.WAREHOUSE_MANAGER, UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> OrderOut:
    """Update order fulfillment status (Warehouse Manager / Admin)."""
    order = _load_order_or_404(db, id)
    prev_status = order.status
    order.status = payload.status

    if payload.status in (OrderStatus.SHIPPED, OrderStatus.DELIVERED) and prev_status not in (
        OrderStatus.SHIPPED,
        OrderStatus.DELIVERED,
        OrderStatus.CANCELLED,
        OrderStatus.REFUNDED,
    ):
        reserve_txs = (
            db.query(InventoryTransaction)
            .filter(
                InventoryTransaction.order_id == order.id,
                InventoryTransaction.action == InventoryAction.RESERVE,
            )
            .all()
        )
        for rtx in reserve_txs:
            stk = db.query(StockItem).filter(StockItem.id == rtx.stock_item_id).first()
            if stk is not None:
                dispatch_qty = min(stk.reserved, rtx.delta_reserved)
                if dispatch_qty > 0:
                    stk.reserved -= dispatch_qty
                    stk.quantity = max(0, stk.quantity - dispatch_qty)
                    db.add(
                        InventoryTransaction(
                            stock_item_id=stk.id,
                            order_id=order.id,
                            action=InventoryAction.DISPATCH,
                            delta_quantity=-dispatch_qty,
                            delta_reserved=-dispatch_qty,
                            performed_by=current_user.id,
                            note=payload.comment or f"Отгрузка заказа {order.order_number}",
                        )
                    )

    db.commit()
    return serialize_order(_load_order_or_404(db, order.id))
