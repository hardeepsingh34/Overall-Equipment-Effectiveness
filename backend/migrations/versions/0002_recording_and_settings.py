"""recording and settings"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql
revision = '0002'
down_revision = '0001'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table('app_settings',
    sa.Column('key', sa.String(length=50), nullable=False),
    sa.Column('value', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
    sa.PrimaryKeyConstraint('key', name=op.f('pk_app_settings'))
    )
    op.create_table('plc_status',
    sa.Column('plc_id', sa.Integer(), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('last_seen_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('error', sa.String(length=300), nullable=True),
    sa.Column('source_key', sa.String(length=64), nullable=True),
    sa.Column('counters', postgresql.JSONB(astext_type=sa.Text()), nullable=True),
    sa.Column('ideal_cycle_sec', sa.Double(), nullable=True),
    sa.ForeignKeyConstraint(['plc_id'], ['plcs.id'], name=op.f('fk_plc_status_plc_id'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('plc_id', name=op.f('pk_plc_status'))
    )
    op.add_column('production_counts', sa.Column('ideal_sec', sa.Double(), nullable=True))
    op.alter_column('shift_summaries', 'ideal_sec',
               existing_type=sa.DOUBLE_PRECISION(precision=53),
               nullable=True)
    add_default_shifts()


def add_default_shifts() -> None:
    """Three 8 hour shifts, Monday to Saturday, so OEE works until the admin sets their own."""
    schedule = op.get_bind().scalar(sa.text(
        "INSERT INTO shift_schedules (effective_from) SELECT DATE '2000-01-01' "
        "WHERE NOT EXISTS (SELECT 1 FROM shift_schedules) RETURNING id"))
    if schedule is None:
        return
    for name, start, end, pause_start, pause_end in (
            ("Morning", "06:00", "14:00", "10:00", "10:30"),
            ("Evening", "14:00", "22:00", "18:00", "18:30"),
            ("Night", "22:00", "06:00", "02:00", "02:30")):
        shift = op.get_bind().scalar(sa.text(
            "INSERT INTO shifts (schedule_id, name, start_time, end_time) "
            "VALUES (:schedule, :name, CAST(:start AS time), CAST(:end AS time)) RETURNING id"),
            {"schedule": schedule, "name": name, "start": start, "end": end})
        op.get_bind().execute(sa.text(
            "INSERT INTO shift_breaks (shift_id, name, start_time, end_time) "
            "VALUES (:shift, 'Break', CAST(:start AS time), CAST(:end AS time))"),
            {"shift": shift, "start": pause_start, "end": pause_end})


def downgrade() -> None:
    op.alter_column('shift_summaries', 'ideal_sec',
               existing_type=sa.DOUBLE_PRECISION(precision=53),
               nullable=False)
    op.drop_column('production_counts', 'ideal_sec')
    op.drop_table('plc_status')
    op.drop_table('app_settings')
