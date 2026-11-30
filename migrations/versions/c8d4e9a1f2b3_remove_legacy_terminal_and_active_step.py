"""Remove legacy terminal_commands table, terminal_enabled and active_step columns

Revision ID: c8d4e9a1f2b3
Revises: 99775a24ef76
Create Date: 2026-11-30 17:50:00.000000

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = "c8d4e9a1f2b3"
down_revision = "99775a24ef76"
branch_labels = None
depends_on = None


def upgrade():
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    existing_tables = set(inspector.get_table_names())

    if "terminal_commands" in existing_tables:
        op.drop_table("terminal_commands")

    if "celebration_spaces" in existing_tables:
        space_cols = {col["name"] for col in inspector.get_columns("celebration_spaces")}
        if "terminal_enabled" in space_cols:
            with op.batch_alter_table("celebration_spaces", schema=None) as batch_op:
                batch_op.drop_column("terminal_enabled")

    if "users" in existing_tables:
        user_cols = {col["name"] for col in inspector.get_columns("users")}
        if "active_step" in user_cols:
            with op.batch_alter_table("users", schema=None) as batch_op:
                batch_op.drop_column("active_step")

    if "app_settings" in existing_tables:
        op.execute("DELETE FROM app_settings WHERE key = 'global_terminal_enabled'")


def downgrade():
    with op.batch_alter_table("users", schema=None) as batch_op:
        batch_op.add_column(
            sa.Column("active_step", sa.Integer(), nullable=False, server_default="1")
        )

    with op.batch_alter_table("celebration_spaces", schema=None) as batch_op:
        batch_op.add_column(
            sa.Column("terminal_enabled", sa.Boolean(), nullable=False, server_default=sa.true())
        )

    op.create_table(
        "terminal_commands",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("space_id", sa.Integer(), nullable=False),
        sa.Column("command", sa.String(length=60), nullable=False),
        sa.Column("response", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=True),
        sa.Column("deleted_at", sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(
            ["space_id"],
            ["celebration_spaces.id"],
            name=op.f("fk_terminal_commands_space_id_celebration_spaces"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_terminal_commands")),
        sa.UniqueConstraint("space_id", "command", name="uq_terminal_commands_space_command"),
    )
    with op.batch_alter_table("terminal_commands", schema=None) as batch_op:
        batch_op.create_index(
            batch_op.f("ix_terminal_commands_space_id"), ["space_id"], unique=False
        )
