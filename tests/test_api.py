"""Comprehensive API test suite covering all 22 OpenAPI paths and /health."""

from __future__ import annotations

from typing import Dict

from fastapi.testclient import TestClient

from app.seed import (
    BOOK_CLEAN_CODE,
    BOOK_FAUST,
    BOOK_THUNMANHANDIYA,
    BRANCH_GALLERIA,
    CAT_FICTION,
    CAT_IT,
)


def _auth_header(client: TestClient, email: str, password: str) -> Dict[str, str]:
    resp = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200, resp.text
    token = resp.json()["tokens"]["access_token"]
    return {"Authorization": f"Bearer {token}"}


# ============================================================================
# Health & Root
# ============================================================================
def test_health_and_root(client: TestClient) -> None:
    root_resp = client.get("/")
    assert root_resp.status_code == 200
    assert root_resp.json()["docs"] == "/docs"

    health_resp = client.get("/health")
    assert health_resp.status_code == 200
    body = health_resp.json()
    assert body["status"] == "ok"
    assert body["database"] == "ok"
    assert body["service"] == "litera-server"


# ============================================================================
# Authentication
# ============================================================================
def test_register_login_refresh_and_me(client: TestClient) -> None:
    reg_payload = {
        "email": "new.reader@litera.by",
        "password": "StrongPassword123!",
        "full_name": "Новый Читатель",
        "phone": "+375291234500",
    }
    reg_resp = client.post("/api/v1/auth/register", json=reg_payload)
    assert reg_resp.status_code == 201
    reg_data = reg_resp.json()
    assert reg_data["user"]["email"] == "new.reader@litera.by"
    assert reg_data["user"]["role"] == "CUSTOMER"
    assert reg_data["tokens"]["token_type"] == "Bearer"

    # Duplicate email -> 409 Conflict
    dup_resp = client.post("/api/v1/auth/register", json=reg_payload)
    assert dup_resp.status_code == 409
    assert dup_resp.json()["error"] == "CONFLICT"

    # Login
    login_resp = client.post(
        "/api/v1/auth/login",
        json={"email": "new.reader@litera.by", "password": "StrongPassword123!"},
    )
    assert login_resp.status_code == 200
    tokens = login_resp.json()["tokens"]

    # Me
    me_resp = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {tokens['access_token']}"},
    )
    assert me_resp.status_code == 200
    assert me_resp.json()["full_name"] == "Новый Читатель"

    # Refresh
    refresh_resp = client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": tokens["refresh_token"]},
    )
    assert refresh_resp.status_code == 200
    assert "access_token" in refresh_resp.json()


def test_login_invalid_credentials_and_unauthenticated_me(client: TestClient) -> None:
    bad_login = client.post(
        "/api/v1/auth/login",
        json={"email": "zaidal.kirill@litera.by", "password": "WrongPassword"},
    )
    assert bad_login.status_code == 401

    unauth_me = client.get("/api/v1/auth/me")
    assert unauth_me.status_code == 401


def test_seeded_kirill_user_login(client: TestClient) -> None:
    headers = _auth_header(client, "zaidal.kirill@litera.by", "LiteraUser2026!")
    me = client.get("/api/v1/auth/me", headers=headers)
    assert me.status_code == 200
    assert me.json()["email"] == "zaidal.kirill@litera.by"


# ============================================================================
# Books, Catalog & Preview
# ============================================================================
def test_list_books_seeded_and_pagination(client: TestClient) -> None:
    resp = client.get("/api/v1/books?limit=5&page=1")
    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] >= 14
    assert len(data["items"]) == 5
    assert data["total_pages"] >= 3


def test_filter_books_cyrillic_search_and_category(client: TestClient) -> None:
    resp_figma = client.get("/api/v1/books?q=тунманхандия")
    assert resp_figma.status_code == 200
    titles = [b["title"] for b in resp_figma.json()["items"]]
    assert "Тунманхандия" in titles

    resp_cat = client.get(f"/api/v1/books?category_id={CAT_IT}&sort=price_asc")
    assert resp_cat.status_code == 200
    items = resp_cat.json()["items"]
    assert len(items) >= 4
    effective_prices = [b["discount_price"] or b["price"] for b in items]
    assert effective_prices == sorted(effective_prices)


def test_filter_books_by_branch_and_price(client: TestClient) -> None:
    resp = client.get(f"/api/v1/books?branch_id={BRANCH_GALLERIA}&min_price=20&max_price=45")
    assert resp.status_code == 200
    assert resp.json()["total"] >= 1


def test_get_single_book_detail_and_404(client: TestClient) -> None:
    resp = client.get(f"/api/v1/books/{BOOK_THUNMANHANDIYA}")
    assert resp.status_code == 200
    data = resp.json()
    assert data["title"] == "Тунманхандия"
    assert data["total_stock"] > 0
    assert len(data["available_branches"]) >= 2

    not_found = client.get("/api/v1/books/00000000-0000-0000-0000-000000000000")
    assert not_found.status_code == 404


def test_get_book_preview(client: TestClient) -> None:
    resp = client.get(f"/api/v1/books/{BOOK_FAUST}/preview")
    assert resp.status_code == 200
    body = resp.json()
    assert body["book_id"] == BOOK_FAUST
    assert body["preview_pages_count"] > 0
    assert body["call_to_action"]["currency"] == "BYN"
    assert body["sample_text"]


def test_books_crud_rbac_and_lifecycle(client: TestClient) -> None:
    customer_headers = _auth_header(client, "customer@litera.by", "SecretPassword123!")
    admin_headers = _auth_header(client, "admin@litera.by", "AdminPassword123!")

    new_book = {
        "isbn": "978-5-00-123456-7",
        "title": "Проектирование пользовательских интерфейсов",
        "author": "Алан Купер",
        "category_id": CAT_IT,
        "price": 75.00,
        "discount_price": 68.00,
        "pages": 624,
        "publication_year": 2024,
        "format": "HARDCOVER",
    }

    # Customer cannot create book -> 403
    forbidden = client.post("/api/v1/books", json=new_book, headers=customer_headers)
    assert forbidden.status_code == 403

    # Admin creates book -> 201
    created = client.post("/api/v1/books", json=new_book, headers=admin_headers)
    assert created.status_code == 201
    book_id = created.json()["id"]

    # Update book -> 200
    updated_payload = dict(new_book, title="Алан Купер: Интерфейс")
    updated = client.put(f"/api/v1/books/{book_id}", json=updated_payload, headers=admin_headers)
    assert updated.status_code == 200
    assert updated.json()["title"] == "Алан Купер: Интерфейс"

    # Delete book -> 204, then GET -> 404
    deleted = client.delete(f"/api/v1/books/{book_id}", headers=admin_headers)
    assert deleted.status_code == 204
    assert client.get(f"/api/v1/books/{book_id}").status_code == 404


# ============================================================================
# Categories & Branches
# ============================================================================
def test_list_categories(client: TestClient) -> None:
    resp = client.get("/api/v1/categories")
    assert resp.status_code == 200
    cats = resp.json()
    assert len(cats) >= 6
    assert any(c["id"] == CAT_FICTION for c in cats)


def test_list_branches_and_single_branch(client: TestClient) -> None:
    resp = client.get("/api/v1/branches")
    assert resp.status_code == 200
    branches = resp.json()
    assert len(branches) == 4
    assert any("Галерея" in b["name"] for b in branches)

    detail = client.get(f"/api/v1/branches/{BRANCH_GALLERIA}")
    assert detail.status_code == 200
    assert detail.json()["city"] == "Минск"

    missing = client.get("/api/v1/branches/00000000-0000-0000-0000-000000000000")
    assert missing.status_code == 404


# ============================================================================
# Inventory & Warehouse
# ============================================================================
def test_public_book_inventory_check(client: TestClient) -> None:
    resp = client.get(f"/api/v1/inventory/{BOOK_CLEAN_CODE}")
    assert resp.status_code == 200
    data = resp.json()
    assert data["book_id"] == BOOK_CLEAN_CODE
    assert data["total_available"] >= 35
    assert len(data["branches"]) >= 2


def test_warehouse_inventory_list_and_adjust(client: TestClient) -> None:
    customer_headers = _auth_header(client, "customer@litera.by", "SecretPassword123!")
    wh_headers = _auth_header(client, "warehouse@litera.by", "WarehousePassword123!")

    # Customer forbidden -> 403
    assert client.get("/api/v1/inventory", headers=customer_headers).status_code == 403

    inv_resp = client.get("/api/v1/inventory?low_stock_threshold=10", headers=wh_headers)
    assert inv_resp.status_code == 200
    low_items = inv_resp.json()
    assert len(low_items) >= 1

    target_item = low_items[0]
    before_qty = target_item["quantity"]
    adj_resp = client.post(
        "/api/v1/inventory/adjust",
        json={
            "stock_item_id": target_item["id"],
            "action": "RESTOCK",
            "delta_quantity": 10,
            "note": "Поставка новой партии",
        },
        headers=wh_headers,
    )
    assert adj_resp.status_code == 200
    assert adj_resp.json()["quantity"] == before_qty + 10


# ============================================================================
# Cart CRUD & Sync
# ============================================================================
def test_guest_cart_crud_flow(client: TestClient) -> None:
    guest_headers = {"session_id": "guest-session-abc-123"}

    empty_cart = client.get("/api/v1/cart", headers=guest_headers)
    assert empty_cart.status_code == 200
    assert empty_cart.json()["items_count"] == 0

    # Add item
    add_resp = client.post(
        "/api/v1/cart/items",
        json={"book_id": BOOK_CLEAN_CODE, "quantity": 2},
        headers=guest_headers,
    )
    assert add_resp.status_code == 200
    cart_data = add_resp.json()
    assert cart_data["items_count"] == 2
    assert cart_data["total_price"] == 117.80
    item_id = cart_data["items"][0]["id"]

    # Exceeding stock -> 400
    over_resp = client.post(
        "/api/v1/cart/items",
        json={"book_id": BOOK_CLEAN_CODE, "quantity": 99},
        headers=guest_headers,
    )
    assert over_resp.status_code == 400

    # Patch quantity
    patch_resp = client.patch(
        f"/api/v1/cart/items/{item_id}",
        json={"quantity": 3},
        headers=guest_headers,
    )
    assert patch_resp.status_code == 200
    assert patch_resp.json()["items_count"] == 3

    # Delete item
    del_resp = client.delete(f"/api/v1/cart/items/{item_id}", headers=guest_headers)
    assert del_resp.status_code == 200
    assert del_resp.json()["items_count"] == 0


def test_cart_sync_after_login(client: TestClient) -> None:
    headers = _auth_header(client, "zaidal.kirill@litera.by", "LiteraUser2026!")
    sync_resp = client.post(
        "/api/v1/cart/sync",
        json={
            "guest_items": [
                {"book_id": BOOK_THUNMANHANDIYA, "quantity": 2},
                {"book_id": BOOK_FAUST, "quantity": 1},
            ]
        },
        headers=headers,
    )
    assert sync_resp.status_code == 200
    body = sync_resp.json()
    assert body["items_count"] == 3
    assert body["discount_total"] > 0


# ============================================================================
# Orders Lifecycle (Create, List, Detail, Pay, Cancel, Status Update)
# ============================================================================
def test_order_create_pay_and_status_flow(client: TestClient) -> None:
    cust_headers = _auth_header(client, "zaidal.kirill@litera.by", "LiteraUser2026!")
    wh_headers = _auth_header(client, "warehouse@litera.by", "WarehousePassword123!")

    # Create courier order
    create_resp = client.post(
        "/api/v1/orders",
        json={
            "delivery_type": "COURIER",
            "delivery_address": "г. Минск, пр-т Независимости, 4, кв. 12",
            "payment_method": "CARD_ONLINE",
            "contact_phone": "+375291112233",
            "contact_name": "Кирилл Зайдаль",
            "bonus_points_to_spend": 100,
            "items": [{"book_id": BOOK_THUNMANHANDIYA, "quantity": 2}],
        },
        headers=cust_headers,
    )
    assert create_resp.status_code == 201
    order = create_resp.json()
    assert order["status"] == "PENDING_PAYMENT"
    assert order["delivery_cost"] == 5.0
    assert order["items_total"] == 45.0
    assert order["total_price"] == 49.0  # 45.0 + 5.0 delivery - 1.0 (100 bonus points)
    order_id = order["id"]

    # List orders & Get order detail
    list_resp = client.get("/api/v1/orders", headers=cust_headers)
    assert list_resp.status_code == 200
    assert list_resp.json()["total"] >= 2

    detail_resp = client.get(f"/api/v1/orders/{order_id}", headers=cust_headers)
    assert detail_resp.status_code == 200
    assert detail_resp.json()["id"] == order_id

    # Pay order
    pay_resp = client.post(
        f"/api/v1/orders/{order_id}/pay",
        json={"payment_method": "CARD_ONLINE", "return_url": "https://litera.by/success"},
        headers=cust_headers,
    )
    assert pay_resp.status_code == 200
    assert pay_resp.json()["payment_id"].startswith("pay_session_")

    # Paying twice -> 409 Conflict
    pay_again = client.post(
        f"/api/v1/orders/{order_id}/pay",
        json={"payment_method": "CARD_ONLINE"},
        headers=cust_headers,
    )
    assert pay_again.status_code == 409

    # Customer cannot update order status -> 403
    forbidden_status = client.patch(
        f"/api/v1/orders/{order_id}/status",
        json={"status": "SHIPPED"},
        headers=cust_headers,
    )
    assert forbidden_status.status_code == 403

    # Warehouse manager marks SHIPPED -> 200
    shipped_resp = client.patch(
        f"/api/v1/orders/{order_id}/status",
        json={"status": "SHIPPED", "comment": "Передано курьеру"},
        headers=wh_headers,
    )
    assert shipped_resp.status_code == 200
    assert shipped_resp.json()["status"] == "SHIPPED"

    # Cancelling a SHIPPED order -> 409 Conflict
    cancel_shipped = client.post(
        f"/api/v1/orders/{order_id}/cancel",
        json={"reason": "Передумал покупать книгу"},
        headers=cust_headers,
    )
    assert cancel_shipped.status_code == 409


def test_order_cancel_releases_reserved_stock(client: TestClient) -> None:
    cust_headers = _auth_header(client, "customer@litera.by", "SecretPassword123!")

    before_avail = client.get(f"/api/v1/inventory/{BOOK_CLEAN_CODE}").json()["total_available"]

    order_resp = client.post(
        "/api/v1/orders",
        json={
            "delivery_type": "PICKUP_BRANCH",
            "branch_id": BRANCH_GALLERIA,
            "payment_method": "SBP",
            "contact_phone": "+375449876543",
            "contact_name": "Анна-Мария Савицкая",
            "items": [{"book_id": BOOK_CLEAN_CODE, "quantity": 2}],
        },
        headers=cust_headers,
    )
    assert order_resp.status_code == 201
    order_id = order_resp.json()["id"]

    during_avail = client.get(f"/api/v1/inventory/{BOOK_CLEAN_CODE}").json()["total_available"]
    assert during_avail == before_avail - 2

    cancel_resp = client.post(
        f"/api/v1/orders/{order_id}/cancel",
        json={"reason": "Изменились планы, закажу позже"},
        headers=cust_headers,
    )
    assert cancel_resp.status_code == 200
    assert cancel_resp.json()["status"] == "CANCELLED"

    after_avail = client.get(f"/api/v1/inventory/{BOOK_CLEAN_CODE}").json()["total_available"]
    assert after_avail == before_avail


def test_order_insufficient_stock_returns_400(client: TestClient) -> None:
    cust_headers = _auth_header(client, "customer@litera.by", "SecretPassword123!")
    resp = client.post(
        "/api/v1/orders",
        json={
            "delivery_type": "PICKUP_BRANCH",
            "branch_id": BRANCH_GALLERIA,
            "payment_method": "CARD_ONLINE",
            "contact_phone": "+375449876543",
            "contact_name": "Анна-Мария Савицкая",
            "items": [{"book_id": BOOK_CLEAN_CODE, "quantity": 999}],
        },
        headers=cust_headers,
    )
    assert resp.status_code == 400


def test_books_sort_rating_newest_and_in_stock_filter(client: TestClient) -> None:
    resp_rating = client.get("/api/v1/books?sort=rating&in_stock=true")
    assert resp_rating.status_code == 200
    ratings = [b["rating"] for b in resp_rating.json()["items"]]
    assert ratings == sorted(ratings, reverse=True)

    resp_newest = client.get("/api/v1/books?sort=newest")
    assert resp_newest.status_code == 200
    years = [b["publication_year"] for b in resp_newest.json()["items"] if b["publication_year"]]
    assert years == sorted(years, reverse=True)


def test_create_book_duplicate_isbn_and_invalid_discount(client: TestClient) -> None:
    admin_headers = _auth_header(client, "admin@litera.by", "AdminPassword123!")

    bad_discount = client.post(
        "/api/v1/books",
        json={
            "isbn": "978-5-00-999999-1",
            "title": "Тестовая книга",
            "author": "Автор",
            "price": 20.0,
            "discount_price": 30.0,
        },
        headers=admin_headers,
    )
    assert bad_discount.status_code == 400

    dup_isbn = client.post(
        "/api/v1/books",
        json={
            "isbn": "978-5-4461-0923-4",
            "title": "Дубликат",
            "author": "Автор",
            "price": 25.0,
        },
        headers=admin_headers,
    )
    assert dup_isbn.status_code == 409


def test_cart_requires_owner_and_handles_missing_item(client: TestClient) -> None:
    no_owner = client.post(
        "/api/v1/cart/items",
        json={"book_id": BOOK_CLEAN_CODE, "quantity": 1},
    )
    assert no_owner.status_code == 400

    missing_patch = client.patch(
        "/api/v1/cart/items/00000000-0000-0000-0000-000000000000",
        json={"quantity": 2},
    )
    assert missing_patch.status_code == 404


def test_cart_authenticated_user_crud(client: TestClient) -> None:
    headers = _auth_header(client, "customer@litera.by", "SecretPassword123!")
    add_resp = client.post(
        "/api/v1/cart/items",
        json={"book_id": BOOK_FAUST, "quantity": 1},
        headers=headers,
    )
    assert add_resp.status_code == 200
    assert add_resp.json()["items_count"] == 1

    get_resp = client.get("/api/v1/cart", headers=headers)
    assert get_resp.status_code == 200
    assert get_resp.json()["items"][0]["book"]["id"] == BOOK_FAUST


def test_order_validation_missing_branch_or_address(client: TestClient) -> None:
    headers = _auth_header(client, "customer@litera.by", "SecretPassword123!")

    missing_branch = client.post(
        "/api/v1/orders",
        json={
            "delivery_type": "PICKUP_BRANCH",
            "payment_method": "CARD_ONLINE",
            "contact_phone": "+375449876543",
            "contact_name": "Анна-Мария",
            "items": [{"book_id": BOOK_CLEAN_CODE, "quantity": 1}],
        },
        headers=headers,
    )
    assert missing_branch.status_code == 400

    missing_addr = client.post(
        "/api/v1/orders",
        json={
            "delivery_type": "COURIER",
            "payment_method": "CARD_ONLINE",
            "contact_phone": "+375449876543",
            "contact_name": "Анна-Мария",
            "items": [{"book_id": BOOK_CLEAN_CODE, "quantity": 1}],
        },
        headers=headers,
    )
    assert missing_addr.status_code == 400


def test_order_access_forbidden_for_other_customer(client: TestClient) -> None:
    kirill_headers = _auth_header(client, "zaidal.kirill@litera.by", "LiteraUser2026!")
    # Order 66666666-...-6601 belongs to customer@litera.by
    resp = client.get(
        "/api/v1/orders/66666666-6666-6666-6666-666666666601",
        headers=kirill_headers,
    )
    assert resp.status_code == 403


def test_inventory_adjust_write_off_and_guard(client: TestClient) -> None:
    wh_headers = _auth_header(client, "warehouse@litera.by", "WarehousePassword123!")
    inv = client.get("/api/v1/inventory", headers=wh_headers).json()
    item = inv[0]

    # Excessive write-off below reserved/0 -> 400
    bad_wo = client.post(
        "/api/v1/inventory/adjust",
        json={
            "stock_item_id": item["id"],
            "action": "WRITE_OFF",
            "delta_quantity": item["quantity"] + 10,
            "note": "Списание сверх остатка",
        },
        headers=wh_headers,
    )
    assert bad_wo.status_code == 400

    # Valid write-off of 1 unit if available >= 1
    if item["available"] >= 1:
        ok_wo = client.post(
            "/api/v1/inventory/adjust",
            json={
                "stock_item_id": item["id"],
                "action": "WRITE_OFF",
                "delta_quantity": 1,
                "note": "Брак обложки",
            },
            headers=wh_headers,
        )
        assert ok_wo.status_code == 200
        assert ok_wo.json()["quantity"] == item["quantity"] - 1


def test_refresh_token_invalid_returns_401(client: TestClient) -> None:
    resp = client.post("/api/v1/auth/refresh", json={"refresh_token": "not-a-valid-jwt"})
    assert resp.status_code == 401


def test_cors_headers_present_for_litera_web(client: TestClient) -> None:
    resp = client.options(
        "/api/v1/books",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert resp.status_code == 200
    assert resp.headers.get("access-control-allow-origin") == "http://localhost:5173"

