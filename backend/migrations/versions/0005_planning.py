"""Count-only lines, parts and the production plan"""

import sqlalchemy as sa
from alembic import op

revision = '0005'
down_revision = '0004'
branch_labels = None
depends_on = None

STATES = "state IN ('running', 'idle', 'stopped', 'breakdown', 'shutdown', 'no_data')"
OLD_STATES = "state IN ('running', 'idle', 'breakdown', 'shutdown', 'no_data')"
MOMENT = sa.DateTime(timezone=True)


def upgrade() -> None:
    op.create_table('parts',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('plc_id', sa.Integer(), nullable=True),
        sa.Column('number', sa.String(length=60), nullable=False),
        sa.Column('ideal_cycle_sec', sa.Float(), nullable=False),
        sa.Column('is_active', sa.Boolean(), server_default='true', nullable=False),
        sa.CheckConstraint('ideal_cycle_sec > 0', name=op.f('ck_parts_ideal_cycle_positive')),
        sa.ForeignKeyConstraint(['plc_id'], ['plcs.id'], name=op.f('fk_parts_plc_id'), ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id', name=op.f('pk_parts')))
    op.create_index('uq_parts_machine', 'parts', ['plc_id', 'number'], unique=True,
                    postgresql_where=sa.text('plc_id IS NOT NULL'))
    op.create_index('uq_parts_shared', 'parts', ['number'], unique=True, postgresql_where=sa.text('plc_id IS NULL'))
    op.create_table('part_runs',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('plc_id', sa.Integer(), nullable=False),
        sa.Column('part_id', sa.Integer(), nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=True),
        sa.Column('started_at', MOMENT, nullable=False),
        sa.Column('ended_at', MOMENT, nullable=True),
        sa.CheckConstraint('ended_at >= started_at', name=op.f('ck_part_runs_time_order')),
        sa.ForeignKeyConstraint(['plc_id'], ['plcs.id'], name=op.f('fk_part_runs_plc_id')),
        sa.ForeignKeyConstraint(['part_id'], ['parts.id'], name=op.f('fk_part_runs_part_id')),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], name=op.f('fk_part_runs_user_id'), ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id', name=op.f('pk_part_runs')))
    op.create_index('ix_part_runs_plc_started', 'part_runs', ['plc_id', 'started_at'])
    op.create_index('uq_part_runs_open', 'part_runs', ['plc_id'], unique=True,
                    postgresql_where=sa.text('ended_at IS NULL'))
    op.create_table('production_plans',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('plc_id', sa.Integer(), nullable=False),
        sa.Column('plan_date', sa.Date(), nullable=False),
        sa.Column('shift_start', sa.Time(), nullable=False),
        sa.Column('quantity', sa.Integer(), nullable=False),
        sa.Column('part_id', sa.Integer(), nullable=True),
        sa.CheckConstraint('quantity > 0', name=op.f('ck_production_plans_quantity_positive')),
        sa.ForeignKeyConstraint(['plc_id'], ['plcs.id'], name=op.f('fk_production_plans_plc_id'), ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['part_id'], ['parts.id'], name=op.f('fk_production_plans_part_id')),
        sa.PrimaryKeyConstraint('id', name=op.f('pk_production_plans')),
        sa.UniqueConstraint('plc_id', 'plan_date', 'shift_start', name=op.f('uq_production_plans_plc_id_plan_date_shift_start')))
    op.add_column('plcs', sa.Column('stop_after_sec', sa.Integer(), server_default='60', nullable=False))
    op.create_check_constraint(op.f('ck_plcs_stop_after_positive'), 'plcs', 'stop_after_sec > 0')
    op.add_column('plc_status', sa.Column('last_part_at', MOMENT, nullable=True))
    op.add_column('shift_summaries', sa.Column('stopped_sec', sa.Float(), server_default='0', nullable=False))
    op.drop_constraint(op.f('ck_machine_state_logs_state'), 'machine_state_logs')
    op.create_check_constraint(op.f('ck_machine_state_logs_state'), 'machine_state_logs', STATES)


def downgrade() -> None:
    op.execute("UPDATE machine_state_logs SET state = 'idle' WHERE state = 'stopped'")
    op.drop_constraint(op.f('ck_machine_state_logs_state'), 'machine_state_logs')
    op.create_check_constraint(op.f('ck_machine_state_logs_state'), 'machine_state_logs', OLD_STATES)
    op.drop_column('shift_summaries', 'stopped_sec')
    op.drop_column('plc_status', 'last_part_at')
    op.drop_constraint(op.f('ck_plcs_stop_after_positive'), 'plcs')
    op.drop_column('plcs', 'stop_after_sec')
    op.drop_table('production_plans')
    op.drop_table('part_runs')
    op.drop_table('parts')
