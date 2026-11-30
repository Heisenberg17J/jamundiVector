import uuid
from datetime import datetime

from geoalchemy2 import Geometry
from sqlalchemy import CheckConstraint, ForeignKey, Index, Integer, Text, text
from sqlalchemy.dialects.postgresql import TIMESTAMP, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.schemas.enums import (
    CATEGORIES,
    CLASSIFICATION_STATUSES,
    PRIORITIES,
    SOURCE_TYPES,
    STATUSES,
)


def _in(col: str, values) -> str:
    return f"{col} IN ({', '.join(repr(v) for v in values)})"


class Report(Base):
    __tablename__ = "reports"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4,
        server_default=text("gen_random_uuid()"),
    )
    description: Mapped[str] = mapped_column(Text, nullable=False)
    category: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(Text, nullable=False, server_default="nuevo")
    classification_status: Mapped[str] = mapped_column(Text, nullable=False, server_default="pendiente")
    priority_score: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("50"))
    priority_level: Mapped[str] = mapped_column(Text, nullable=False, server_default="media")
    source_type: Mapped[str] = mapped_column(Text, nullable=False)
    reported_at: Mapped[datetime] = mapped_column(TIMESTAMP(timezone=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        TIMESTAMP(timezone=True), nullable=False, server_default=text("now()"))
    updated_at: Mapped[datetime] = mapped_column(
        TIMESTAMP(timezone=True), nullable=False, server_default=text("now()"),
        onupdate=text("now()"))
    geom = mapped_column(Geometry("POINT", srid=4326, spatial_index=False), nullable=False)
    neighborhood_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("neighborhoods.id", ondelete="SET NULL"), nullable=True)

    __table_args__ = (
        CheckConstraint("char_length(description) BETWEEN 10 AND 1000", name="ck_reports_description_len"),
        CheckConstraint(f"category IS NULL OR {_in('category', CATEGORIES)}", name="ck_reports_category"),
        CheckConstraint(_in("status", STATUSES), name="ck_reports_status"),
        CheckConstraint(_in("classification_status", CLASSIFICATION_STATUSES),
                        name="ck_reports_classification_status"),
        CheckConstraint("priority_score BETWEEN 0 AND 100", name="ck_reports_priority_score"),
        CheckConstraint(_in("priority_level", PRIORITIES), name="ck_reports_priority_level"),
        CheckConstraint(_in("source_type", SOURCE_TYPES), name="ck_reports_source_type"),
        Index("ix_reports_geom", "geom", postgresql_using="gist"),
        Index("ix_reports_status", "status"),
        Index("ix_reports_created_at", text("created_at DESC")),
    )
