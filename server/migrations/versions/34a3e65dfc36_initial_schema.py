from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "34a3e65dfc36"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "circuits",
        sa.Column("id", sa.String(), nullable=False),
        sa.Column("name", sa.String(), nullable=False),
        sa.Column("locality", sa.String(), nullable=True),
        sa.Column("country", sa.String(), nullable=True),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_circuits")),
    )
    op.create_table(
        "constructors",
        sa.Column("id", sa.String(), nullable=False),
        sa.Column("name", sa.String(), nullable=False),
        sa.Column("nationality", sa.String(), nullable=True),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_constructors")),
    )
    op.create_table(
        "drivers",
        sa.Column("id", sa.String(), nullable=False),
        sa.Column("code", sa.String(), nullable=True),
        sa.Column("permanent_number", sa.Integer(), nullable=True),
        sa.Column("given_name", sa.String(), nullable=False),
        sa.Column("family_name", sa.String(), nullable=False),
        sa.Column("nationality", sa.String(), nullable=True),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_drivers")),
    )
    op.create_table(
        "seasons",
        sa.Column("year", sa.Integer(), autoincrement=False, nullable=False),
        sa.PrimaryKeyConstraint("year", name=op.f("pk_seasons")),
    )
    op.create_table(
        "sync_runs",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("started_at", sa.DateTime(), nullable=False),
        sa.Column("finished_at", sa.DateTime(), nullable=True),
        sa.Column("status", sa.String(), nullable=False),
        sa.Column("tasks_run", sa.Integer(), nullable=False),
        sa.Column("tasks_failed", sa.Integer(), nullable=False),
        sa.Column("error_summary", sa.String(length=500), nullable=True),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_sync_runs")),
    )
    op.create_table(
        "sync_task_state",
        sa.Column("key", sa.String(), nullable=False),
        sa.Column("last_attempt_at", sa.DateTime(), nullable=True),
        sa.Column("last_success_at", sa.DateTime(), nullable=True),
        sa.Column("last_status", sa.String(), nullable=True),
        sa.Column("consecutive_failures", sa.Integer(), nullable=False),
        sa.PrimaryKeyConstraint("key", name=op.f("pk_sync_task_state")),
    )
    op.create_table(
        "constructor_standings",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("season", sa.Integer(), nullable=False),
        sa.Column("round", sa.Integer(), nullable=False),
        sa.Column("constructor_id", sa.String(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=True),
        sa.Column("points", sa.Double(), nullable=False),
        sa.Column("wins", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(
            ["constructor_id"],
            ["constructors.id"],
            name=op.f("fk_constructor_standings_constructor_id_constructors"),
        ),
        sa.ForeignKeyConstraint(
            ["season"], ["seasons.year"], name=op.f("fk_constructor_standings_season_seasons")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_constructor_standings")),
        sa.UniqueConstraint(
            "season",
            "round",
            "constructor_id",
            name=op.f("uq_constructor_standings_season_round_constructor_id"),
        ),
    )
    op.create_table(
        "driver_standings",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("season", sa.Integer(), nullable=False),
        sa.Column("round", sa.Integer(), nullable=False),
        sa.Column("driver_id", sa.String(), nullable=False),
        sa.Column("constructor_id", sa.String(), nullable=True),
        sa.Column("position", sa.Integer(), nullable=True),
        sa.Column("points", sa.Double(), nullable=False),
        sa.Column("wins", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(
            ["constructor_id"],
            ["constructors.id"],
            name=op.f("fk_driver_standings_constructor_id_constructors"),
        ),
        sa.ForeignKeyConstraint(
            ["driver_id"], ["drivers.id"], name=op.f("fk_driver_standings_driver_id_drivers")
        ),
        sa.ForeignKeyConstraint(
            ["season"], ["seasons.year"], name=op.f("fk_driver_standings_season_seasons")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_driver_standings")),
        sa.UniqueConstraint(
            "season", "round", "driver_id", name=op.f("uq_driver_standings_season_round_driver_id")
        ),
    )
    op.create_table(
        "races",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("season", sa.Integer(), nullable=False),
        sa.Column("round", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(), nullable=False),
        sa.Column("date", sa.Date(), nullable=False),
        sa.Column("circuit_id", sa.String(), nullable=False),
        sa.Column("starts_at", sa.DateTime(), nullable=True),
        sa.Column("cancelled", sa.Boolean(), nullable=False),
        sa.ForeignKeyConstraint(
            ["circuit_id"], ["circuits.id"], name=op.f("fk_races_circuit_id_circuits")
        ),
        sa.ForeignKeyConstraint(["season"], ["seasons.year"], name=op.f("fk_races_season_seasons")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_races")),
        sa.UniqueConstraint("season", "round", name=op.f("uq_races_season_round")),
    )
    op.create_table(
        "sessions",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("race_id", sa.Integer(), nullable=False),
        sa.Column(
            "kind",
            sa.Enum(
                "qualifying",
                "sprint_qualifying",
                "sprint",
                "race",
                name="sessionkind",
                native_enum=False,
                length=32,
            ),
            nullable=False,
        ),
        sa.Column("starts_at", sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(
            ["race_id"], ["races.id"], name=op.f("fk_sessions_race_id_races"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_sessions")),
        sa.UniqueConstraint("race_id", "kind", name=op.f("uq_sessions_race_id_kind")),
    )
    op.create_table(
        "session_results",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("session_id", sa.Integer(), nullable=False),
        sa.Column("driver_id", sa.String(), nullable=False),
        sa.Column("constructor_id", sa.String(), nullable=False),
        sa.Column("car_number", sa.Integer(), nullable=True),
        sa.Column("position", sa.Integer(), nullable=True),
        sa.Column("position_text", sa.String(), nullable=False),
        sa.Column("grid", sa.Integer(), nullable=True),
        sa.Column("points", sa.Double(), nullable=False),
        sa.Column("status", sa.String(), nullable=True),
        sa.Column("laps", sa.Integer(), nullable=True),
        sa.Column("q1", sa.String(), nullable=True),
        sa.Column("q2", sa.String(), nullable=True),
        sa.Column("q3", sa.String(), nullable=True),
        sa.Column(
            "source",
            sa.Enum("jolpica", "openf1", name="datasource", native_enum=False, length=32),
            nullable=False,
        ),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(
            ["constructor_id"],
            ["constructors.id"],
            name=op.f("fk_session_results_constructor_id_constructors"),
        ),
        sa.ForeignKeyConstraint(
            ["driver_id"], ["drivers.id"], name=op.f("fk_session_results_driver_id_drivers")
        ),
        sa.ForeignKeyConstraint(
            ["session_id"],
            ["sessions.id"],
            name=op.f("fk_session_results_session_id_sessions"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_session_results")),
        sa.UniqueConstraint(
            "session_id", "driver_id", name=op.f("uq_session_results_session_id_driver_id")
        ),
    )


def downgrade() -> None:
    op.drop_table("session_results")
    op.drop_table("sessions")
    op.drop_table("races")
    op.drop_table("driver_standings")
    op.drop_table("constructor_standings")
    op.drop_table("sync_task_state")
    op.drop_table("sync_runs")
    op.drop_table("seasons")
    op.drop_table("drivers")
    op.drop_table("constructors")
    op.drop_table("circuits")
