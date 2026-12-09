"""Idempotent domain seeding for Litera (Figma + Lab 4-6 + schema.sql data)."""

from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal
from typing import Dict, List

from sqlalchemy.orm import Session

from app.auth import hash_password
from app.models import (
    Book,
    BookFormat,
    Branch,
    Category,
    DeliveryType,
    Order,
    OrderItem,
    OrderStatus,
    PaymentMethod,
    PaymentStatus,
    StockItem,
    User,
    UserRole,
)

# Fixed UUIDs matching Litera/database/schema.sql & openapi.yaml examples
CAT_IT = "11111111-1111-1111-1111-111111111101"
CAT_FICTION = "11111111-1111-1111-1111-111111111102"
CAT_SCIFI = "11111111-1111-1111-1111-111111111103"
CAT_PSYCH = "11111111-1111-1111-1111-111111111104"
CAT_TRANSLATIONS = "11111111-1111-1111-1111-111111111105"
CAT_CHILDREN = "11111111-1111-1111-1111-111111111106"

USER_ADMIN = "22222222-2222-2222-2222-222222222201"
USER_WAREHOUSE = "22222222-2222-2222-2222-222222222202"
USER_CUSTOMER = "22222222-2222-2222-2222-222222222203"
USER_KIRILL = "22222222-2222-2222-2222-222222222204"

BRANCH_PLATONOVA = "33333333-3333-3333-3333-333333333301"
BRANCH_GALLERIA = "33333333-3333-3333-3333-333333333302"
BRANCH_DANA = "33333333-3333-3333-3333-333333333303"
BRANCH_COLOMBO = "33333333-3333-3333-3333-333333333304"

BOOK_CLEAN_CODE = "44444444-4444-4444-4444-444444444401"
BOOK_MICROSERVICES = "44444444-4444-4444-4444-444444444402"
BOOK_MASTER = "44444444-4444-4444-4444-444444444403"
BOOK_1984 = "44444444-4444-4444-4444-444444444404"
BOOK_ATOMIC = "44444444-4444-4444-4444-444444444405"
BOOK_THUNMANHANDIYA = "44444444-4444-4444-4444-444444444406"
BOOK_GAMPERALIYA = "44444444-4444-4444-4444-444444444407"
BOOK_NECTAR = "44444444-4444-4444-4444-444444444408"
BOOK_DEAR_VICTORIA = "44444444-4444-4444-4444-444444444409"
BOOK_MANIKKAVATHA = "44444444-4444-4444-4444-444444444410"
BOOK_BOOK_THIEF = "44444444-4444-4444-4444-444444444411"
BOOK_FAUST = "44444444-4444-4444-4444-444444444412"
BOOK_GROKKING = "44444444-4444-4444-4444-444444444413"
BOOK_CLEAN_ARCH = "44444444-4444-4444-4444-444444444414"

SAMPLE_TEXTS: Dict[str, str] = {
    BOOK_CLEAN_CODE: (
        "Глава 1. Чистый код.\n"
        "Даже плохой код может работать. Но если код не является чистым, "
        "он может похоронить всю компанию-разработчика..."
    ),
    BOOK_THUNMANHANDIYA: (
        "«Тунманхандия» Махагамы Секары — проникновенный роман о сельской Шри-Ланке, "
        "раскрывающий сложность человеческих отношений, любви и утраты..."
    ),
    BOOK_FAUST: (
        "Посвящение.\n"
        "Вы снова здесь, изменчивые тени, которые когда-то на заре являлись мне... "
        "Сквозь дымку сновидений я вновь ловлю ваш бег в вечерней мгле..."
    ),
    BOOK_GROKKING: (
        "Глава 1. Знакомство с алгоритмами.\n"
        "Бинарный поиск — это алгоритм, на вход которого подается отсортированный список элементов. "
        "Если искомый элемент присутствует, бинарный поиск возвращает его позицию за O(log n)..."
    ),
}


def seed_database(db: Session) -> None:
    """Populate initial domain data if books/users are not yet seeded."""
    if db.query(Book).first() is not None:
        return

    categories: List[Category] = [
        Category(
            id=CAT_IT,
            name="Программирование и IT",
            slug="it-and-programming",
            description="Литература по разработке ПО, архитектуре, базам данных и алгоритмам",
        ),
        Category(
            id=CAT_FICTION,
            name="Романы и классика",
            slug="fiction",
            description="Мировая и отечественная классика, современная художественная проза",
        ),
        Category(
            id=CAT_SCIFI,
            name="Научная фантастика",
            slug="science-fiction",
            description="Космическая фантастика, антиутопии и научные романы",
        ),
        Category(
            id=CAT_PSYCH,
            name="Психология и продуктивность",
            slug="psychology",
            description="Книги по психологии личности, тайм-менеджменту и переговорам",
        ),
        Category(
            id=CAT_TRANSLATIONS,
            name="Переводы",
            slug="translations",
            description="Переводные романы мировой и южноазиатской литературы",
        ),
        Category(
            id=CAT_CHILDREN,
            name="Детские книги",
            slug="children",
            description="Книги для детей, юношества и семейного чтения",
        ),
    ]
    db.add_all(categories)

    users: List[User] = [
        User(
            id=USER_ADMIN,
            email="admin@litera.by",
            password_hash=hash_password("AdminPassword123!"),
            full_name="Кирилл Зайдаль (Администратор)",
            phone="+375291234567",
            role=UserRole.ADMIN,
            bonus_balance=1000,
        ),
        User(
            id=USER_WAREHOUSE,
            email="warehouse@litera.by",
            password_hash=hash_password("WarehousePassword123!"),
            full_name="Алексей Смирнов (Склад)",
            phone="+375297654321",
            role=UserRole.WAREHOUSE_MANAGER,
            bonus_balance=200,
        ),
        User(
            id=USER_CUSTOMER,
            email="customer@litera.by",
            password_hash=hash_password("SecretPassword123!"),
            full_name="Анна-Мария Савицкая (Покупатель)",
            phone="+375449876543",
            role=UserRole.CUSTOMER,
            bonus_balance=350,
        ),
        User(
            id=USER_KIRILL,
            email="zaidal.kirill@litera.by",
            password_hash=hash_password("LiteraUser2026!"),
            full_name="Кирилл Зайдаль",
            phone="+375291112233",
            role=UserRole.CUSTOMER,
            bonus_balance=450,
        ),
    ]
    db.add_all(users)

    branches: List[Branch] = [
        Branch(
            id=BRANCH_PLATONOVA,
            name="Центральный хаб «Платонова»",
            address="ул. Платонова, 39",
            city="Минск",
            phone="+375172001122",
            work_hours="08:00 - 20:00",
            latitude=Decimal("53.911470"),
            longitude=Decimal("27.595430"),
            is_warehouse=True,
        ),
        Branch(
            id=BRANCH_GALLERIA,
            name="Филиал «ТЦ Галерея»",
            address="пр-т Победителей, 9",
            city="Минск",
            phone="+375173002233",
            work_hours="10:00 - 22:00",
            latitude=Decimal("53.908520"),
            longitude=Decimal("27.548860"),
            is_warehouse=False,
        ),
        Branch(
            id=BRANCH_DANA,
            name="Филиал «ТЦ Dana Mall»",
            address="ул. Петра Мстиславца, 11",
            city="Минск",
            phone="+375174003344",
            work_hours="10:00 - 22:00",
            latitude=Decimal("53.933320"),
            longitude=Decimal("27.652150"),
            is_warehouse=False,
        ),
        Branch(
            id=BRANCH_COLOMBO,
            name="Филиал «Коломбо Центр»",
            address="Главная улица, центр города",
            city="Коломбо",
            phone="+94112345678",
            work_hours="пн–сб 09:00 - 19:00; вс 10:00 - 17:00",
            latitude=Decimal("6.927079"),
            longitude=Decimal("79.861244"),
            is_warehouse=False,
        ),
    ]
    db.add_all(branches)

    books: List[Book] = [
        Book(
            id=BOOK_CLEAN_CODE,
            isbn="978-5-4461-0923-4",
            title="Чистый код: создание, анализ и рефакторинг",
            author="Роберт Мартин",
            category_id=CAT_IT,
            price=Decimal("65.50"),
            discount_price=Decimal("58.90"),
            cover_url="https://cdn.litera.by/covers/clean-code.jpg",
            preview_pdf_url="https://cdn.litera.by/previews/clean-code-preview.pdf",
            description=(
                "Классическое руководство по написанию чистого, расширяемого "
                "и поддерживаемого программного кода."
            ),
            publication_year=2023,
            pages=464,
            format=BookFormat.HARDCOVER,
            rating=Decimal("4.90"),
            reviews_count=42,
        ),
        Book(
            id=BOOK_MICROSERVICES,
            isbn="978-5-4461-1287-6",
            title="Паттерны микросервисной архитектуры",
            author="Крис Ричардсон",
            category_id=CAT_IT,
            price=Decimal("82.00"),
            discount_price=None,
            cover_url="https://cdn.litera.by/covers/microservices-patterns.jpg",
            preview_pdf_url="https://cdn.litera.by/previews/microservices-preview.pdf",
            description=(
                "Исчерпывающее руководство по декомпозиции монолитов, паттернам Saga, "
                "CQRS и распределенным транзакциям."
            ),
            publication_year=2022,
            pages=544,
            format=BookFormat.HARDCOVER,
            rating=Decimal("4.85"),
            reviews_count=28,
        ),
        Book(
            id=BOOK_MASTER,
            isbn="978-5-17-090835-6",
            title="Мастер и Маргарита",
            author="Михаил Булгаков",
            category_id=CAT_FICTION,
            price=Decimal("32.40"),
            discount_price=Decimal("29.00"),
            cover_url="https://cdn.litera.by/covers/master-margarita.jpg",
            preview_pdf_url="https://cdn.litera.by/previews/master-margarita-preview.pdf",
            description=(
                "Культовый роман мировой классики с мистическим сюжетом "
                "и глубоким философским подтекстом."
            ),
            publication_year=2021,
            pages=512,
            format=BookFormat.HARDCOVER,
            rating=Decimal("4.95"),
            reviews_count=115,
        ),
        Book(
            id=BOOK_1984,
            isbn="978-5-17-080115-2",
            title="1984",
            author="Джордж Оруэлл",
            category_id=CAT_SCIFI,
            price=Decimal("24.50"),
            discount_price=None,
            cover_url="https://cdn.litera.by/covers/1984.jpg",
            preview_pdf_url="https://cdn.litera.by/previews/1984-preview.pdf",
            description="Бессмертный роман-антиутопия о тотальном контроле, свободе мысли и природе власти.",
            publication_year=2022,
            pages=320,
            format=BookFormat.PAPERBACK,
            rating=Decimal("4.90"),
            reviews_count=89,
        ),
        Book(
            id=BOOK_ATOMIC,
            isbn="978-5-04-099344-4",
            title="Атомные привычки",
            author="Джеймс Клир",
            category_id=CAT_PSYCH,
            price=Decimal("38.00"),
            discount_price=Decimal("34.20"),
            cover_url="https://cdn.litera.by/covers/atomic-habits.jpg",
            preview_pdf_url="https://cdn.litera.by/previews/atomic-habits-preview.pdf",
            description=(
                "Простая и доказанная методика формирования полезных привычек "
                "и избавления от деструктивных."
            ),
            publication_year=2023,
            pages=304,
            format=BookFormat.HARDCOVER,
            rating=Decimal("4.80"),
            reviews_count=76,
        ),
        Book(
            id=BOOK_THUNMANHANDIYA,
            isbn="978-955-55-0001-1",
            title="Тунманхандия",
            author="Махагама Секара",
            category_id=CAT_FICTION,
            price=Decimal("25.00"),
            discount_price=Decimal("22.50"),
            cover_url="https://cdn.litera.by/covers/thunmanhandiya.jpg",
            preview_pdf_url="https://cdn.litera.by/previews/thunmanhandiya-preview.pdf",
            description="Проникновенный роман о сельской Шри-Ланке, любви, утрате и творчестве.",
            publication_year=2024,
            pages=248,
            format=BookFormat.PAPERBACK,
            rating=Decimal("4.92"),
            reviews_count=64,
        ),
        Book(
            id=BOOK_GAMPERALIYA,
            isbn="978-955-55-0002-8",
            title="Гампералия",
            author="Мартин Викрамасингхе",
            category_id=CAT_TRANSLATIONS,
            price=Decimal("28.00"),
            discount_price=Decimal("24.90"),
            cover_url="https://cdn.litera.by/covers/gamperaliya.jpg",
            preview_pdf_url="https://cdn.litera.by/previews/gamperaliya-preview.pdf",
            description="Классический роман о трансформации традиционного общества и семейных ценностях.",
            publication_year=2023,
            pages=296,
            format=BookFormat.HARDCOVER,
            rating=Decimal("4.86"),
            reviews_count=51,
        ),
        Book(
            id=BOOK_NECTAR,
            isbn="978-955-55-0003-5",
            title="Нектар в решете",
            author="Камала Маркандая",
            category_id=CAT_TRANSLATIONS,
            price=Decimal("30.00"),
            discount_price=Decimal("26.50"),
            cover_url="https://cdn.litera.by/covers/nectar-in-a-sieve.jpg",
            preview_pdf_url="https://cdn.litera.by/previews/nectar-preview.pdf",
            description="Лирическая история стойкости человеческого духа перед лицом жизненных перемен.",
            publication_year=2022,
            pages=272,
            format=BookFormat.PAPERBACK,
            rating=Decimal("4.78"),
            reviews_count=39,
        ),
        Book(
            id=BOOK_DEAR_VICTORIA,
            isbn="978-955-55-0004-2",
            title="Дорогая Виктория",
            author="Мохан Радж Мадавала",
            category_id=CAT_FICTION,
            price=Decimal("27.00"),
            discount_price=Decimal("23.90"),
            cover_url="https://cdn.litera.by/covers/dear-victoria.jpg",
            preview_pdf_url="https://cdn.litera.by/previews/dear-victoria-preview.pdf",
            description="Эпистолярный роман о памяти, судьбах поколений и культурном наследии.",
            publication_year=2024,
            pages=260,
            format=BookFormat.PAPERBACK,
            rating=Decimal("4.75"),
            reviews_count=33,
        ),
        Book(
            id=BOOK_MANIKKAVATHA,
            isbn="978-955-55-0005-9",
            title="Маниккаватха",
            author="Махинда Прасад Масимбула",
            category_id=CAT_FICTION,
            price=Decimal("32.00"),
            discount_price=None,
            cover_url="https://cdn.litera.by/covers/manikkavatha.jpg",
            preview_pdf_url="https://cdn.litera.by/previews/manikkavatha-preview.pdf",
            description=(
                "Поэтический роман, удостоенный престижных литературных премий, "
                "о силе природы и любви."
            ),
            publication_year=2023,
            pages=310,
            format=BookFormat.HARDCOVER,
            rating=Decimal("4.89"),
            reviews_count=47,
        ),
        Book(
            id=BOOK_BOOK_THIEF,
            isbn="978-5-04-112233-1",
            title="Книжный вор",
            author="Маркус Зусак",
            category_id=CAT_CHILDREN,
            price=Decimal("42.00"),
            discount_price=None,
            cover_url="https://cdn.litera.by/covers/book-thief.jpg",
            preview_pdf_url="https://cdn.litera.by/previews/book-thief-preview.pdf",
            description="Всемирный бестселлер о девочке Лизель, нашедшей спасение в силе книг и слов.",
            publication_year=2023,
            pages=560,
            format=BookFormat.HARDCOVER,
            rating=Decimal("4.96"),
            reviews_count=210,
        ),
        Book(
            id=BOOK_FAUST,
            isbn="978-5-17-135890-1",
            title="Фауст (В 2 томах с илл.)",
            author="Иоганн Вольфганг Гете",
            category_id=CAT_FICTION,
            price=Decimal("48.00"),
            discount_price=Decimal("38.50"),
            cover_url="https://cdn.litera.by/covers/faust.jpg",
            preview_pdf_url="https://cdn.litera.by/previews/faust-preview.pdf",
            description=(
                "Бессмертная философская трагедия Гете в каноническом переводе "
                "Б. Пастернака с гравюрами."
            ),
            publication_year=2024,
            pages=640,
            format=BookFormat.HARDCOVER,
            rating=Decimal("4.93"),
            reviews_count=128,
        ),
        Book(
            id=BOOK_GROKKING,
            isbn="978-5-4461-2339-1",
            title="Грокаем алгоритмы. 2-е иллюстрированное издание",
            author="Адитья Бхаргава",
            category_id=CAT_IT,
            price=Decimal("72.00"),
            discount_price=Decimal("59.90"),
            cover_url="https://cdn.litera.by/covers/grokking-algorithms-2.jpg",
            preview_pdf_url="https://cdn.litera.by/previews/grokking-algorithms-preview.pdf",
            description="Долгожданное второе издание мирового бестселлера по алгоритмам и структурам данных.",
            publication_year=2025,
            pages=348,
            format=BookFormat.PAPERBACK,
            rating=Decimal("4.95"),
            reviews_count=412,
        ),
        Book(
            id=BOOK_CLEAN_ARCH,
            isbn="978-5-4461-0772-8",
            title="Чистая архитектура. Руководство для разработчика",
            author="Роберт Мартин",
            category_id=CAT_IT,
            price=Decimal("65.00"),
            discount_price=Decimal("54.00"),
            cover_url="https://cdn.litera.by/covers/clean-architecture.jpg",
            preview_pdf_url="https://cdn.litera.by/previews/clean-architecture-preview.pdf",
            description="Фундаментальный труд Роберта Мартина об универсальных правилах архитектуры ПО.",
            publication_year=2023,
            pages=352,
            format=BookFormat.HARDCOVER,
            rating=Decimal("4.84"),
            reviews_count=94,
        ),
    ]
    db.add_all(books)

    stock_items: List[StockItem] = [
        StockItem(
            id="55555555-5555-5555-5555-555555555501",
            book_id=BOOK_CLEAN_CODE,
            branch_id=BRANCH_PLATONOVA,
            quantity=35,
            reserved=2,
            shelf_location="A-12-04",
        ),
        StockItem(
            id="55555555-5555-5555-5555-555555555502",
            book_id=BOOK_CLEAN_CODE,
            branch_id=BRANCH_GALLERIA,
            quantity=5,
            reserved=0,
            shelf_location="S-02-11",
        ),
        StockItem(
            id="55555555-5555-5555-5555-555555555503",
            book_id=BOOK_MICROSERVICES,
            branch_id=BRANCH_PLATONOVA,
            quantity=20,
            reserved=1,
            shelf_location="A-14-02",
        ),
        StockItem(
            id="55555555-5555-5555-5555-555555555504",
            book_id=BOOK_MASTER,
            branch_id=BRANCH_GALLERIA,
            quantity=12,
            reserved=1,
            shelf_location="B-01-05",
        ),
        StockItem(
            id="55555555-5555-5555-5555-555555555505",
            book_id=BOOK_1984,
            branch_id=BRANCH_DANA,
            quantity=18,
            reserved=0,
            shelf_location="C-05-09",
        ),
        StockItem(
            id="55555555-5555-5555-5555-555555555506",
            book_id=BOOK_ATOMIC,
            branch_id=BRANCH_PLATONOVA,
            quantity=40,
            reserved=3,
            shelf_location="D-08-01",
        ),
        StockItem(
            id="55555555-5555-5555-5555-555555555507",
            book_id=BOOK_THUNMANHANDIYA,
            branch_id=BRANCH_GALLERIA,
            quantity=16,
            reserved=0,
            shelf_location="F-01-02",
        ),
        StockItem(
            id="55555555-5555-5555-5555-555555555508",
            book_id=BOOK_THUNMANHANDIYA,
            branch_id=BRANCH_COLOMBO,
            quantity=25,
            reserved=0,
            shelf_location="SL-01-01",
        ),
        StockItem(
            id="55555555-5555-5555-5555-555555555509",
            book_id=BOOK_GAMPERALIYA,
            branch_id=BRANCH_GALLERIA,
            quantity=10,
            reserved=0,
            shelf_location="F-01-04",
        ),
        StockItem(
            id="55555555-5555-5555-5555-555555555510",
            book_id=BOOK_NECTAR,
            branch_id=BRANCH_DANA,
            quantity=14,
            reserved=0,
            shelf_location="F-02-01",
        ),
        StockItem(
            id="55555555-5555-5555-5555-555555555511",
            book_id=BOOK_DEAR_VICTORIA,
            branch_id=BRANCH_COLOMBO,
            quantity=11,
            reserved=0,
            shelf_location="SL-02-03",
        ),
        StockItem(
            id="55555555-5555-5555-5555-555555555512",
            book_id=BOOK_MANIKKAVATHA,
            branch_id=BRANCH_GALLERIA,
            quantity=9,
            reserved=0,
            shelf_location="F-03-01",
        ),
        StockItem(
            id="55555555-5555-5555-5555-555555555513",
            book_id=BOOK_BOOK_THIEF,
            branch_id=BRANCH_COLOMBO,
            quantity=15,
            reserved=0,
            shelf_location="SL-04-02",
        ),
        StockItem(
            id="55555555-5555-5555-5555-555555555514",
            book_id=BOOK_BOOK_THIEF,
            branch_id=BRANCH_PLATONOVA,
            quantity=22,
            reserved=0,
            shelf_location="E-02-07",
        ),
        StockItem(
            id="55555555-5555-5555-5555-555555555515",
            book_id=BOOK_FAUST,
            branch_id=BRANCH_GALLERIA,
            quantity=8,
            reserved=0,
            shelf_location="B-04-01",
        ),
        StockItem(
            id="55555555-5555-5555-5555-555555555516",
            book_id=BOOK_GROKKING,
            branch_id=BRANCH_PLATONOVA,
            quantity=12,
            reserved=0,
            shelf_location="A-09-03",
        ),
        StockItem(
            id="55555555-5555-5555-5555-555555555517",
            book_id=BOOK_CLEAN_ARCH,
            branch_id=BRANCH_GALLERIA,
            quantity=14,
            reserved=0,
            shelf_location="A-12-08",
        ),
    ]
    db.add_all(stock_items)

    dt1 = datetime(2026, 10, 13, 10, 15, 0, tzinfo=timezone.utc)
    dt2 = datetime(2026, 10, 12, 14, 20, 0, tzinfo=timezone.utc)
    dt3 = datetime(2026, 10, 14, 9, 30, 0, tzinfo=timezone.utc)

    orders: List[Order] = [
        Order(
            id="66666666-6666-6666-6666-666666666601",
            order_number="LIT-20261013-10001",
            user_id=USER_CUSTOMER,
            branch_id=BRANCH_GALLERIA,
            status=OrderStatus.PROCESSING,
            payment_method=PaymentMethod.CARD_ONLINE,
            payment_status=PaymentStatus.CAPTURED,
            items_total=Decimal("58.90"),
            delivery_cost=Decimal("0.00"),
            total_price=Decimal("58.90"),
            delivery_type=DeliveryType.PICKUP_BRANCH,
            delivery_address="Самовывоз из ТЦ Галерея",
            contact_phone="+375449876543",
            contact_name="Анна-Мария Савицкая",
            created_at=dt1,
            updated_at=dt1,
        ),
        Order(
            id="66666666-6666-6666-6666-666666666602",
            order_number="LIT-20261012-10002",
            user_id=USER_CUSTOMER,
            branch_id=None,
            status=OrderStatus.DELIVERED,
            payment_method=PaymentMethod.SBP,
            payment_status=PaymentStatus.CAPTURED,
            items_total=Decimal("114.40"),
            delivery_cost=Decimal("5.00"),
            total_price=Decimal("119.40"),
            delivery_type=DeliveryType.COURIER,
            delivery_address="г. Минск, пр-т Независимости, 4, кв. 12",
            contact_phone="+375449876543",
            contact_name="Анна-Мария Савицкая",
            created_at=dt2,
            updated_at=dt2,
        ),
        Order(
            id="66666666-6666-6666-6666-666666666603",
            order_number="LIT-20261014-08819",
            user_id=USER_KIRILL,
            branch_id=BRANCH_GALLERIA,
            status=OrderStatus.PROCESSING,
            payment_method=PaymentMethod.CARD_ONLINE,
            payment_status=PaymentStatus.CAPTURED,
            items_total=Decimal("92.50"),
            delivery_cost=Decimal("0.00"),
            total_price=Decimal("92.50"),
            delivery_type=DeliveryType.PICKUP_BRANCH,
            delivery_address="Самовывоз из ТЦ Галерея",
            contact_phone="+375291112233",
            contact_name="Кирилл Зайдаль",
            created_at=dt3,
            updated_at=dt3,
        ),
    ]
    db.add_all(orders)

    order_items: List[OrderItem] = [
        OrderItem(
            id="77777777-7777-7777-7777-777777777701",
            order_id="66666666-6666-6666-6666-666666666601",
            book_id=BOOK_CLEAN_CODE,
            quantity=1,
            unit_price=Decimal("58.90"),
            total_price=Decimal("58.90"),
        ),
        OrderItem(
            id="77777777-7777-7777-7777-777777777702",
            order_id="66666666-6666-6666-6666-666666666602",
            book_id=BOOK_MICROSERVICES,
            quantity=1,
            unit_price=Decimal("82.00"),
            total_price=Decimal("82.00"),
        ),
        OrderItem(
            id="77777777-7777-7777-7777-777777777703",
            order_id="66666666-6666-6666-6666-666666666602",
            book_id=BOOK_MASTER,
            quantity=1,
            unit_price=Decimal("32.40"),
            total_price=Decimal("32.40"),
        ),
        OrderItem(
            id="77777777-7777-7777-7777-777777777704",
            order_id="66666666-6666-6666-6666-666666666603",
            book_id=BOOK_CLEAN_ARCH,
            quantity=1,
            unit_price=Decimal("54.00"),
            total_price=Decimal("54.00"),
        ),
        OrderItem(
            id="77777777-7777-7777-7777-777777777705",
            order_id="66666666-6666-6666-6666-666666666603",
            book_id=BOOK_FAUST,
            quantity=1,
            unit_price=Decimal("38.50"),
            total_price=Decimal("38.50"),
        ),
    ]
    db.add_all(order_items)
    db.commit()
