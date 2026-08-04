from sqlalchemy import JSON
from sqlalchemy.orm import Mapped, mapped_column
from app.repositories.mysql.meta.models.base import Base


class MetricInfoMySQL(Base):
    __tablename__ = "metric_info"         

    id: Mapped[str] = mapped_column(primary_key=True)           
    name: Mapped[str] = mapped_column()
    description: Mapped[str] = mapped_column()
    relevant_columns: Mapped[list[str]] = mapped_column(JSON)   
    alias: Mapped[list[str]] = mapped_column(JSON)              