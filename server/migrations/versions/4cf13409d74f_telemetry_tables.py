from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "4cf13409d74f"
down_revision: str | None = "34a3e65dfc36"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "practice_aggregates",
        sa.Column("race_id", sa.Integer(), nullable=False),
        sa.Column("session_type", sa.String(), nullable=False),
        sa.Column("driver_id", sa.String(), nullable=False),
        sa.Column("best_lap_ms", sa.Integer(), nullable=True),
        sa.Column("s1_ms", sa.Integer(), nullable=True),
        sa.Column("s2_ms", sa.Integer(), nullable=True),
        sa.Column("s3_ms", sa.Integer(), nullable=True),
        sa.Column("speed_trap_kph", sa.Double(), nullable=True),
        sa.Column("long_run_pace_ms", sa.Double(), nullable=True),
        sa.Column("long_run_deg_ms", sa.Double(), nullable=True),
        sa.Column("stints", sa.JSON(), nullable=False),
        sa.ForeignKeyConstraint(
            ["driver_id"], ["drivers.id"], name=op.f("fk_practice_aggregates_driver_id_drivers")
        ),
        sa.ForeignKeyConstraint(
            ["race_id"],
            ["races.id"],
            name=op.f("fk_practice_aggregates_race_id_races"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint(
            "race_id", "session_type", "driver_id", name=op.f("pk_practice_aggregates")
        ),
    )
    op.create_table(
        "session_weather",
        sa.Column("race_id", sa.Integer(), nullable=False),
        sa.Column("session_type", sa.String(), nullable=False),
        sa.Column("rainfall_share", sa.Double(), nullable=True),
        sa.Column("track_temp_c", sa.Double(), nullable=True),
        sa.Column("air_temp_c", sa.Double(), nullable=True),
        sa.Column("wet", sa.Boolean(), nullable=False),
        sa.ForeignKeyConstraint(
            ["race_id"],
            ["races.id"],
            name=op.f("fk_session_weather_race_id_races"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("race_id", "session_type", name=op.f("pk_session_weather")),
    )


def downgrade() -> None:
    op.drop_table("session_weather")
    op.drop_table("practice_aggregates")
