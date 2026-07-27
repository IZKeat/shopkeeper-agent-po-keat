from sqlalchemy.orm import Mapped, mapped_column
from app.repositories.mysql.meta.models.base import Base

class TableInfoMySQL(Base):
    __tablename__ = "table_info"

    id: Mapped[str] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column()
    role: Mapped[str] = mapped_column()
    description: Mapped[str] = mapped_column()

    