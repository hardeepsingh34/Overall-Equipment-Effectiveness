"""screens"""

import sqlalchemy as sa
from alembic import op

revision = '0003'
down_revision = '0002'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column('dashboards', sa.Column('kind', sa.String(length=10), server_default='machine', nullable=False))
    op.create_check_constraint(op.f('ck_dashboards_kind'), 'dashboards', "kind IN ('machine', 'overview')")
    op.add_column('machine_state_logs', sa.Column('reason_user_id', sa.Integer(), nullable=True))
    op.create_foreign_key(op.f('fk_machine_state_logs_reason_user_id_users'), 'machine_state_logs', 'users',
                          ['reason_user_id'], ['id'], ondelete='SET NULL')
    add_screens()


def add_screens() -> None:
    """Four machine screens and one overview. PLCs that already exist each get a screen."""
    connection = op.get_bind()
    if connection.scalar(sa.text("SELECT count(*) FROM dashboards")):
        return
    plc_ids = list(connection.scalars(sa.text("SELECT id FROM plcs ORDER BY display_order, id LIMIT 4")))
    for number in range(1, 5):
        connection.execute(
            sa.text("INSERT INTO dashboards (slug, name, kind, plc_id) VALUES (:slug, :name, 'machine', :plc)"),
            {"slug": str(number), "name": f"LED {number}",
             "plc": plc_ids[number - 1] if number <= len(plc_ids) else None})
    connection.execute(sa.text("INSERT INTO dashboards (slug, name, kind) VALUES ('all', 'LED 5', 'overview')"))


def downgrade() -> None:
    op.drop_column('machine_state_logs', 'reason_user_id')
    op.drop_constraint(op.f('ck_dashboards_kind'), 'dashboards', type_='check')
    op.drop_column('dashboards', 'kind')
