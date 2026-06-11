"""Async database engine, session factory and initialisation helpers."""

from __future__ import annotations

from collections.abc import AsyncGenerator

from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.core.config import get_settings
from app.core.logging import get_logger
from app.core.paths import ensure_data_dirs
from app.db.models import Base, Category

logger = get_logger(__name__)

_settings = get_settings()

engine = create_async_engine(
    _settings.database_url,
    echo=False,
    future=True,
)

SessionLocal = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autoflush=False,
)


DEFAULT_CATEGORIES: list[dict] = [
    {"name": "лид", "keywords": ["ищу", "нужен", "куплю", "интересует", "заявка"], "score_weight": 1.5},
    {"name": "продавец", "keywords": ["продаю", "продам", "в наличии", "опт", "поставка"], "score_weight": 1.2},
    {"name": "клиент", "keywords": ["заказать", "хочу заказать", "сколько стоит", "цена"], "score_weight": 1.2},
    {"name": "услуга", "keywords": ["услуги", "ремонт", "монтаж", "доставка", "выполню"], "score_weight": 1.0},
    {"name": "вакансия", "keywords": ["вакансия", "требуется", "работа", "зарплата", "ищем сотрудника"], "score_weight": 1.0},
    {"name": "недвижимость", "keywords": ["квартира", "аренда", "сдаю", "снять", "продаётся дом", "продается дом"], "score_weight": 1.0},
    {"name": "реклама", "keywords": ["реклама", "промокод", "скидка", "акция", "розыгрыш"], "score_weight": 0.6},
    {"name": "другое", "keywords": [], "score_weight": 0.1},
]


async def init_db() -> None:
    """Create tables and seed default categories on first run."""
    ensure_data_dirs()
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with SessionLocal() as session:
        existing = await session.get(Category, 1)
        if existing is None:
            for item in DEFAULT_CATEGORIES:
                session.add(Category(**item, enabled=True))
            await session.commit()
            logger.info("Seeded %d default categories", len(DEFAULT_CATEGORIES))


async def get_session() -> AsyncGenerator[AsyncSession, None]:
    """FastAPI dependency that yields a database session."""
    async with SessionLocal() as session:
        yield session
