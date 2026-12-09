# Litera-Server

Серверный REST API бэкенд кроссплатформенного книжного онлайн-магазина **Litera** (FastAPI + SQLAlchemy 2.0 + PostgreSQL 16 + Redis 7).

## Возможности
- **22 OpenAPI-эндпоинта (`/api/v1`)** + `/health` и интерактивная документация Swagger UI (`/docs`, `/redoc`).
- **Аутентификация и RBAC**: регистрация, вход, обновление пары JWT-токенов (access + refresh), роли `CUSTOMER`, `WAREHOUSE_MANAGER`, `CONTENT_MANAGER`, `ADMIN`.
- **Каталог и превью**: полнотекстовый поиск (поддержка кириллицы в PostgreSQL и SQLite), фасетная фильтрация по рубрике/филиалу/цене/наличию, сортировка, пагинация, встроенный ридер ознакомительных фрагментов (`/books/{id}/preview`).
- **Корзина и синхронизация**: гостевые корзины (`session_id`), пользовательские корзины и слияние через `/cart/sync`.
- **Заказы и склад**: резервирование остатков по филиалам, расчет доставки (`COURIER`, `POSTAL_SERVICE`, `PICKUP_BRANCH`), списание бонусных баллов, онлайн-оплата, отмена с возвратом резерва, аудит-транзакции (`inventory_transactions`).
- **Гибкая инфраструктура**: работа с PostgreSQL 16 (`DATABASE_URL`) и автоматический fallback на SQLite (`sqlite:///./litera.db`), опциональный Redis-кэш с fallback в память.

## Локальный запуск

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

После запуска откройте:
- Swagger UI: http://localhost:8000/docs
- ReDoc: http://localhost:8000/redoc
- Health check: http://localhost:8000/health

## Запуск через Docker Compose (FastAPI + PostgreSQL 16 + Redis 7)

```bash
docker compose up --build
```

## Демонстрационные аккаунты (seeded)

| Роль | Email | Пароль |
|---|---|---|
| `CUSTOMER` (Demo) | `zaidal.kirill@litera.by` | `LiteraUser2026!` |
| `CUSTOMER` | `customer@litera.by` | `SecretPassword123!` |
| `WAREHOUSE_MANAGER` | `warehouse@litera.by` | `WarehousePassword123!` |
| `ADMIN` | `admin@litera.by` | `AdminPassword123!` |

## Тестирование и контроль качества

```bash
ruff check .
bandit -r app -ll
pytest -v --cov=app
```

## Postman-коллекция

Готовая коллекция Postman v2.1 находится в [docs/Litera_API.postman_collection.json](docs/Litera_API.postman_collection.json).
