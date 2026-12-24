# Импорты
from datetime import datetime
from decimal import Decimal
from uuid import UUID, uuid4

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    Uuid,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base

# ==============================
# Раздел III — Таблица заявок
# ==============================


class PurchaseRequest(Base):
    __tablename__ = "purchase_requests"

    id: Mapped[UUID] = mapped_column(
        Uuid, primary_key=True, default=uuid4
    )

    number: Mapped[str] = mapped_column(
        String(32), unique=True, nullable=False
    )

    product_name: Mapped[str] = mapped_column(
        String(255), nullable=False
    )

    quantity: Mapped[int] = mapped_column(
        Integer, nullable=False
    )

    unit_price: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), nullable=False
    )

    budget: Mapped[Decimal] = mapped_column(
        Numeric(22, 2), nullable=False
    )

    total_amount: Mapped[Decimal] = mapped_column(
        Numeric(22, 2),
        nullable=False,
        server_default="0",
    )

    status: Mapped[str] = mapped_column(
        String(16),
        nullable=False,
        index=True,
        server_default="DRAFT",
    )

    finance_result: Mapped[str] = mapped_column(
        String(10),
        nullable=False,
        server_default="PENDING",
    )

    purchase_result: Mapped[str] = mapped_column(
        String(10),
        nullable=False,
        server_default="PENDING",
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.clock_timestamp(),
        nullable=False,
    )

    __table_args__ = (
        CheckConstraint(
            "status IN ('DRAFT', 'ON_REVIEW', 'CHECKING', "
            "'APPROVED', 'COMPLETED', 'REJECTED', 'EXPIRED')",
            name="ck_purchase_status",
        ),
        CheckConstraint(
            "finance_result IN ('PENDING', 'PASS', 'FAIL')",
            name="ck_finance_result",
        ),
        CheckConstraint(
            "purchase_result IN ('PENDING', 'PASS', 'FAIL')",
            name="ck_purchase_result",
        ),
        CheckConstraint(
            "quantity > 0",
            name="ck_quantity_positive",
        ),
        CheckConstraint(
            "unit_price > 0",
            name="ck_unit_price_positive",
        ),
        CheckConstraint(
            "budget >= 0",
            name="ck_budget_nonnegative",
        ),
        CheckConstraint(
            "total_amount = quantity * unit_price",
            name="ck_total_amount",
        ),
    )


# ==============================
# Раздел III — Таблица истории
# ==============================


class PurchaseHistory(Base):
    __tablename__ = "purchase_history"

    id: Mapped[int] = mapped_column(
        BigInteger, primary_key=True, autoincrement=True
    )

    purchase_request_id: Mapped[UUID] = mapped_column(
        ForeignKey("purchase_requests.id"),
        nullable=False,
        index=True,
    )

    action: Mapped[str] = mapped_column(
        String(32), nullable=False
    )

    from_status: Mapped[str | None] = mapped_column(
        String(16), nullable=True
    )

    to_status: Mapped[str] = mapped_column(
        String(16), nullable=False
    )

    actor_role: Mapped[str] = mapped_column(
        String(32), nullable=False
    )

    actor: Mapped[str] = mapped_column(
        String(255), nullable=False
    )

    comment: Mapped[str | None] = mapped_column(
        Text, nullable=True
    )

    occurred_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

