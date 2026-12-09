"""Pydantic v2 schemas matching OpenAPI 3.0.3 contracts (Python 3.9+ compatible)."""

from __future__ import annotations

from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.models import BookFormat, DeliveryType, OrderStatus, PaymentMethod, PaymentStatus, UserRole


class ErrorDetail(BaseModel):
    field: str
    issue: str


class ErrorResponse(BaseModel):
    status: int
    error: str
    message: str
    timestamp: datetime
    details: Optional[List[ErrorDetail]] = None


# ----------------------------------------------------------------------------
# Auth & Users
# ----------------------------------------------------------------------------
class UserRegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=8, max_length=128)
    full_name: str = Field(..., min_length=2, max_length=150)
    phone: Optional[str] = Field(default=None, max_length=20)


class UserLoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=1)


class RefreshTokenRequest(BaseModel):
    refresh_token: str = Field(..., min_length=1)


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "Bearer"
    expires_in: int = 900


class UserProfile(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    email: str
    full_name: str
    phone: Optional[str] = None
    role: UserRole
    bonus_balance: int
    created_at: datetime


class AuthResponse(BaseModel):
    user: UserProfile
    tokens: TokenResponse


# ----------------------------------------------------------------------------
# Categories & Books
# ----------------------------------------------------------------------------
class CategoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    slug: str
    description: Optional[str] = None


class BranchStockSummary(BaseModel):
    branch_id: str
    branch_name: str
    available_quantity: int
    can_pickup_today: bool


class BookOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    isbn: str
    title: str
    author: str
    category_id: Optional[str] = None
    price: float
    discount_price: Optional[float] = None
    cover_url: Optional[str] = None
    preview_pdf_url: Optional[str] = None
    format: BookFormat
    rating: float
    reviews_count: int
    publication_year: Optional[int] = None
    pages: Optional[int] = None


class BookDetail(BookOut):
    description: Optional[str] = None
    total_stock: int = 0
    available_branches: List[BranchStockSummary] = Field(default_factory=list)


class BookCreateRequest(BaseModel):
    isbn: str = Field(..., min_length=5, max_length=20)
    title: str = Field(..., min_length=1, max_length=255)
    author: str = Field(..., min_length=1, max_length=255)
    category_id: Optional[str] = None
    price: float = Field(..., ge=0)
    discount_price: Optional[float] = Field(default=None, ge=0)
    cover_url: Optional[str] = None
    preview_pdf_url: Optional[str] = None
    description: Optional[str] = None
    publication_year: Optional[int] = Field(default=None, ge=1000, le=2100)
    pages: Optional[int] = Field(default=None, ge=1)
    format: BookFormat = BookFormat.HARDCOVER


class BookListResponse(BaseModel):
    items: List[BookOut]
    total: int
    page: int
    limit: int
    total_pages: int


class PreviewCallToAction(BaseModel):
    price: float
    currency: str = "BYN"


class BookPreviewResponse(BaseModel):
    book_id: str
    title: str
    author: str
    preview_pages_count: int
    stream_url: str
    sample_text: Optional[str] = None
    call_to_action: PreviewCallToAction


# ----------------------------------------------------------------------------
# Branches & Inventory
# ----------------------------------------------------------------------------
class BranchOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    address: str
    city: str
    phone: Optional[str] = None
    work_hours: str
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    is_warehouse: bool = False


class StockItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    book_id: str
    branch_id: str
    quantity: int
    reserved: int
    available: int
    shelf_location: Optional[str] = None
    updated_at: datetime


class BookAvailability(BaseModel):
    book_id: str
    total_available: int
    branches: List[BranchStockSummary]


class InventoryAdjustRequest(BaseModel):
    stock_item_id: str
    action: str = Field(..., pattern="^(RESTOCK|WRITE_OFF|AUDIT_ADJUSTMENT)$")
    delta_quantity: int
    note: Optional[str] = None


# ----------------------------------------------------------------------------
# Cart
# ----------------------------------------------------------------------------
class CartItemRequest(BaseModel):
    book_id: str
    quantity: int = Field(..., ge=1, le=99)


class CartItemUpdateRequest(BaseModel):
    quantity: int = Field(..., ge=1, le=99)


class CartSyncRequest(BaseModel):
    guest_items: List[CartItemRequest]


class CartItemResponse(BaseModel):
    id: str
    book: BookOut
    quantity: int
    item_total: float


class CartResponse(BaseModel):
    items: List[CartItemResponse]
    items_count: int
    subtotal: float
    discount_total: float
    total_price: float


# ----------------------------------------------------------------------------
# Orders
# ----------------------------------------------------------------------------
class OrderCreateRequest(BaseModel):
    delivery_type: DeliveryType
    branch_id: Optional[str] = None
    delivery_address: Optional[str] = None
    payment_method: PaymentMethod
    contact_phone: str = Field(..., min_length=5, max_length=20)
    contact_name: str = Field(..., min_length=2, max_length=150)
    bonus_points_to_spend: int = Field(default=0, ge=0)
    items: List[CartItemRequest] = Field(..., min_length=1)


class OrderItemOut(BaseModel):
    id: str
    book_id: str
    book_title: str
    quantity: int
    unit_price: float
    total_price: float


class OrderOut(BaseModel):
    id: str
    order_number: str
    user_id: Optional[str] = None
    status: OrderStatus
    payment_status: PaymentStatus
    payment_method: PaymentMethod
    delivery_type: DeliveryType
    branch_id: Optional[str] = None
    delivery_address: Optional[str] = None
    contact_phone: str
    contact_name: str
    items_total: float
    delivery_cost: float
    total_price: float
    items: List[OrderItemOut]
    cancel_reason: Optional[str] = None
    created_at: datetime
    updated_at: datetime


class OrderListResponse(BaseModel):
    items: List[OrderOut]
    total: int
    page: int
    limit: int


class OrderCancelRequest(BaseModel):
    reason: str = Field(..., min_length=5, max_length=500)


class OrderPayRequest(BaseModel):
    payment_method: str = Field(..., pattern="^(CARD_ONLINE|SBP|BONUS_POINTS)$")
    return_url: Optional[str] = None


class PaymentSessionResponse(BaseModel):
    payment_id: str
    payment_url: str
    expires_at: datetime


class OrderStatusUpdateRequest(BaseModel):
    status: OrderStatus
    comment: Optional[str] = None
