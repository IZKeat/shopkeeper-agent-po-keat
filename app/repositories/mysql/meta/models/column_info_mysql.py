from typing import Any
from sqlalchemy import JSON
from sqlalchemy.orm import Mapped, mapped_column
from app.repositories.mysql.meta.models.base import Base

class ColumnInfoMySQL(Base):
    __tablename__ = "column_info"

    id: Mapped[str] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column()
    type: Mapped[str] = mapped_column()
    role: Mapped[str] = mapped_column()
    description: Mapped[str] = mapped_column()
    table_id: Mapped[str] = mapped_column()
    examples: Mapped[list[Any]] = mapped_column(JSON)
    alias: Mapped[list[str]] = mapped_column(JSON)


