"""Esquema inicial: PostGIS + 5 tablas.

Revision ID: 0001
Revises:
Create Date: 2026-11-23
"""
import sqlalchemy as sa
from alembic import op
from geoalchemy2 import Geometry
from sqlalchemy.dialects import postgresql

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None

UUID = postgresql.UUID(as_uuid=True)
TSTZ = postgresql.TIMESTAMP(timezone=True)


def _in(col: str, values: list[str]) -> str:
    return f"{col} IN ({', '.join(repr(v) for v in values)})"


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS postgis")

    op.create_table(
        "neighborhoods",
        sa.Column("id", UUID, primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("name", sa.Text, nullable=False),
        sa.Column("source_name", sa.Text, nullable=False),
        sa.Column("source_date", sa.Date, nullable=True),
        sa.Column("is_demo", sa.Boolean, nullable=False, server_default=sa.text("true")),
        sa.Column("geom", Geometry("POLYGON", srid=4326, spatial_index=False), nullable=False),
    )
    op.create_index("ix_neighborhoods_geom", "neighborhoods", ["geom"], postgresql_using="gist")

    op.create_table(
        "reports",
        sa.Column("id", UUID, primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("description", sa.Text, nullable=False),
        sa.Column("category", sa.Text, nullable=True),
        sa.Column("status", sa.Text, nullable=False, server_default="nuevo"),
        sa.Column("classification_status", sa.Text, nullable=False, server_default="pendiente"),
        sa.Column("priority_score", sa.Integer, nullable=False, server_default=sa.text("50")),
        sa.Column("priority_level", sa.Text, nullable=False, server_default="media"),
        sa.Column("source_type", sa.Text, nullable=False),
        sa.Column("reported_at", TSTZ, nullable=False),
        sa.Column("created_at", TSTZ, nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", TSTZ, nullable=False, server_default=sa.text("now()")),
        sa.Column("geom", Geometry("POINT", srid=4326, spatial_index=False), nullable=False),
        sa.Column("neighborhood_id", UUID, sa.ForeignKey("neighborhoods.id", ondelete="SET NULL"),
                  nullable=True),
        sa.CheckConstraint("char_length(description) BETWEEN 10 AND 1000",
                           name="ck_reports_description_len"),
        sa.CheckConstraint(
            "category IS NULL OR " + _in("category", ["recipiente_con_agua", "llantas", "residuos",
                                                      "canal_o_charco", "otro"]),
            name="ck_reports_category"),
        sa.CheckConstraint(
            _in("status", ["nuevo", "en_revision", "asignado", "atendido", "descartado"]),
            name="ck_reports_status"),
        sa.CheckConstraint(
            _in("classification_status", ["pendiente", "clasificado", "fallida"]),
            name="ck_reports_classification_status"),
        sa.CheckConstraint("priority_score BETWEEN 0 AND 100", name="ck_reports_priority_score"),
        sa.CheckConstraint(_in("priority_level", ["baja", "media", "alta"]),
                           name="ck_reports_priority_level"),
        sa.CheckConstraint(_in("source_type", ["synthetic", "citizen_report"]),
                           name="ck_reports_source_type"),
    )
    op.create_index("ix_reports_geom", "reports", ["geom"], postgresql_using="gist")
    op.create_index("ix_reports_status", "reports", ["status"])
    op.create_index("ix_reports_created_at", "reports", [sa.text("created_at DESC")])

    op.create_table(
        "classifications",
        sa.Column("id", UUID, primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("report_id", UUID, sa.ForeignKey("reports.id", ondelete="CASCADE"), nullable=False),
        sa.Column("model_name", sa.Text, nullable=False),
        sa.Column("category", sa.Text, nullable=True),
        sa.Column("factors", postgresql.JSONB, nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column("suggested_priority", sa.Text, nullable=True),
        sa.Column("justification", sa.Text, nullable=True),
        sa.Column("is_valid", sa.Boolean, nullable=False),
        sa.Column("raw_response", sa.Text, nullable=True),
        sa.Column("created_at", TSTZ, nullable=False, server_default=sa.text("now()")),
    )
    op.create_index("ix_classifications_report_created", "classifications",
                    ["report_id", sa.text("created_at DESC")])

    op.create_table(
        "interventions",
        sa.Column("id", UUID, primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("report_id", UUID, sa.ForeignKey("reports.id", ondelete="CASCADE"), nullable=False),
        sa.Column("from_status", sa.Text, nullable=False),
        sa.Column("to_status", sa.Text, nullable=False),
        sa.Column("note", sa.Text, nullable=False, server_default=""),
        sa.Column("operator_name", sa.Text, nullable=False, server_default="operador"),
        sa.Column("created_at", TSTZ, nullable=False, server_default=sa.text("now()")),
    )
    op.create_index("ix_interventions_report_created", "interventions", ["report_id", "created_at"])

    op.create_table(
        "notification_logs",
        sa.Column("id", UUID, primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("report_id", UUID, sa.ForeignKey("reports.id", ondelete="SET NULL"), nullable=True),
        sa.Column("kind", sa.Text, nullable=False),
        sa.Column("mode", sa.Text, nullable=False),
        sa.Column("result", sa.Text, nullable=False),
        sa.Column("error_detail", sa.Text, nullable=True),
        sa.Column("created_at", TSTZ, nullable=False, server_default=sa.text("now()")),
        sa.CheckConstraint("mode IN ('real', 'simulado')", name="ck_notification_logs_mode"),
        sa.CheckConstraint("result IN ('enviada', 'fallida', 'simulada')",
                           name="ck_notification_logs_result"),
    )


def downgrade() -> None:
    # No se elimina la extensión postgis (puede ser compartida).
    op.drop_table("notification_logs")
    op.drop_table("interventions")
    op.drop_index("ix_classifications_report_created", table_name="classifications")
    op.drop_table("classifications")
    op.drop_index("ix_reports_created_at", table_name="reports")
    op.drop_index("ix_reports_status", table_name="reports")
    op.drop_index("ix_reports_geom", table_name="reports")
    op.drop_table("reports")
    op.drop_index("ix_neighborhoods_geom", table_name="neighborhoods")
    op.drop_table("neighborhoods")
