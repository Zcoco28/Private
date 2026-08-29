from typing import Literal, TypeAlias

from sqlalchemy import Boolean, CheckConstraint, String
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base

UserRole: TypeAlias = Literal["admin", "agent"]
ALLOWED_ROLES: frozenset[UserRole] = frozenset({"admin", "agent"})


class User(Base):
    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint("role IN ('admin', 'agent')", name="ck_users_role"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(String(100), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    role: Mapped[UserRole] = mapped_column(String(32), default="agent")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
