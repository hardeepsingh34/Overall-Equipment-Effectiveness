"""initial tables"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql
revision = '0001'
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table('plcs',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('name', sa.String(length=80), nullable=False),
    sa.Column('ip_address', postgresql.INET(), nullable=False),
    sa.Column('port', sa.Integer(), server_default='102', nullable=False),
    sa.Column('rack', sa.Integer(), server_default='0', nullable=False),
    sa.Column('slot', sa.Integer(), server_default='1', nullable=False),
    sa.Column('enabled', sa.Boolean(), server_default='true', nullable=False),
    sa.Column('display_order', sa.Integer(), server_default='0', nullable=False),
    sa.Column('ideal_cycle_sec', sa.Double(), nullable=True),
    sa.Column('breakdown_reason_source', sa.String(length=10), server_default='plc', nullable=False),
    sa.Column('reject_reason_source', sa.String(length=10), server_default='plc', nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint("breakdown_reason_source IN ('plc', 'operator')", name=op.f('ck_plcs_breakdown_source')),
    sa.CheckConstraint("reject_reason_source IN ('plc', 'operator')", name=op.f('ck_plcs_reject_source')),
    sa.CheckConstraint('ideal_cycle_sec > 0', name=op.f('ck_plcs_ideal_cycle_positive')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_plcs')),
    sa.UniqueConstraint('ip_address', 'port', name=op.f('uq_plcs_ip_address_port')),
    sa.UniqueConstraint('name', name=op.f('uq_plcs_name'))
    )
    op.create_table('shift_schedules',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('effective_from', sa.Date(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_shift_schedules')),
    sa.UniqueConstraint('effective_from', name=op.f('uq_shift_schedules_effective_from'))
    )
    op.create_table('users',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('username', sa.String(length=50), nullable=False),
    sa.Column('password_hash', sa.String(length=255), nullable=False),
    sa.Column('role', sa.String(length=20), nullable=False),
    sa.Column('is_active', sa.Boolean(), server_default='true', nullable=False),
    sa.Column('token_version', sa.Integer(), server_default='0', nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint("role IN ('admin', 'operator')", name=op.f('ck_users_role')),
    sa.CheckConstraint('username = lower(username)', name=op.f('ck_users_username_lower')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_users')),
    sa.UniqueConstraint('username', name=op.f('uq_users_username'))
    )
    op.create_table('dashboards',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('slug', sa.String(length=40), nullable=False),
    sa.Column('name', sa.String(length=80), nullable=False),
    sa.Column('plc_id', sa.Integer(), nullable=True),
    sa.ForeignKeyConstraint(['plc_id'], ['plcs.id'], name=op.f('fk_dashboards_plc_id'), ondelete='SET NULL'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_dashboards')),
    sa.UniqueConstraint('slug', name=op.f('uq_dashboards_slug'))
    )
    op.create_table('production_counts',
    sa.Column('plc_id', sa.Integer(), nullable=False),
    sa.Column('minute', sa.DateTime(timezone=True), nullable=False),
    sa.Column('total', sa.Integer(), nullable=False),
    sa.Column('rejected', sa.Integer(), nullable=False),
    sa.CheckConstraint('total >= 0 AND rejected >= 0', name=op.f('ck_production_counts_not_negative')),
    sa.ForeignKeyConstraint(['plc_id'], ['plcs.id'], name=op.f('fk_production_counts_plc_id')),
    sa.PrimaryKeyConstraint('plc_id', 'minute', name=op.f('pk_production_counts'))
    )
    op.create_table('reason_codes',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('plc_id', sa.Integer(), nullable=True),
    sa.Column('kind', sa.String(length=10), nullable=False),
    sa.Column('code', sa.Integer(), nullable=False),
    sa.Column('text', sa.String(length=120), nullable=False),
    sa.Column('is_active', sa.Boolean(), server_default='true', nullable=False),
    sa.CheckConstraint("kind IN ('breakdown', 'reject')", name=op.f('ck_reason_codes_kind')),
    sa.CheckConstraint('code > 0', name=op.f('ck_reason_codes_code_positive')),
    sa.ForeignKeyConstraint(['plc_id'], ['plcs.id'], name=op.f('fk_reason_codes_plc_id'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_reason_codes'))
    )
    op.create_index('uq_reason_codes_machine', 'reason_codes', ['plc_id', 'kind', 'code'], unique=True, postgresql_where=sa.text('plc_id IS NOT NULL'))
    op.create_index('uq_reason_codes_shared', 'reason_codes', ['kind', 'code'], unique=True, postgresql_where=sa.text('plc_id IS NULL'))
    op.create_table('shifts',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('schedule_id', sa.Integer(), nullable=False),
    sa.Column('name', sa.String(length=50), nullable=False),
    sa.Column('start_time', sa.Time(), nullable=False),
    sa.Column('end_time', sa.Time(), nullable=False),
    sa.Column('working_days', sa.Integer(), server_default='63', nullable=False),
    sa.CheckConstraint('start_time <> end_time', name=op.f('ck_shifts_has_length')),
    sa.CheckConstraint('working_days BETWEEN 0 AND 127', name=op.f('ck_shifts_working_days')),
    sa.ForeignKeyConstraint(['schedule_id'], ['shift_schedules.id'], name=op.f('fk_shifts_schedule_id'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_shifts'))
    )
    op.create_index(op.f('ix_shifts_schedule_id'), 'shifts', ['schedule_id'], unique=False)
    op.create_table('tag_mappings',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('plc_id', sa.Integer(), nullable=False),
    sa.Column('field', sa.String(length=40), nullable=False),
    sa.Column('db_number', sa.Integer(), nullable=False),
    sa.Column('byte_offset', sa.Integer(), nullable=False),
    sa.Column('bit_offset', sa.Integer(), server_default='0', nullable=False),
    sa.Column('data_type', sa.String(length=10), nullable=False),
    sa.Column('scale', sa.Double(), server_default='1', nullable=False),
    sa.CheckConstraint("data_type IN ('BOOL', 'BYTE', 'INT', 'WORD', 'DINT', 'DWORD', 'REAL')", name=op.f('ck_tag_mappings_data_type')),
    sa.CheckConstraint('bit_offset BETWEEN 0 AND 7', name=op.f('ck_tag_mappings_bit_offset')),
    sa.CheckConstraint('db_number > 0 AND byte_offset >= 0', name=op.f('ck_tag_mappings_address')),
    sa.ForeignKeyConstraint(['plc_id'], ['plcs.id'], name=op.f('fk_tag_mappings_plc_id'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_tag_mappings')),
    sa.UniqueConstraint('plc_id', 'field', name=op.f('uq_tag_mappings_plc_id_field'))
    )
    op.create_table('dashboard_versions',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('dashboard_id', sa.Integer(), nullable=False),
    sa.Column('version', sa.Integer(), nullable=False),
    sa.Column('status', sa.String(length=10), nullable=False),
    sa.Column('layout', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
    sa.Column('created_by', sa.Integer(), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint("status IN ('draft', 'published', 'archived')", name=op.f('ck_dashboard_versions_status')),
    sa.ForeignKeyConstraint(['created_by'], ['users.id'], name=op.f('fk_dashboard_versions_created_by')),
    sa.ForeignKeyConstraint(['dashboard_id'], ['dashboards.id'], name=op.f('fk_dashboard_versions_dashboard_id'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_dashboard_versions')),
    sa.UniqueConstraint('dashboard_id', 'version', name=op.f('uq_dashboard_versions_dashboard_id_version'))
    )
    op.create_index('uq_dashboard_versions_draft', 'dashboard_versions', ['dashboard_id'], unique=True, postgresql_where=sa.text("status = 'draft'"))
    op.create_index('uq_dashboard_versions_published', 'dashboard_versions', ['dashboard_id'], unique=True, postgresql_where=sa.text("status = 'published'"))
    op.create_table('machine_state_logs',
    sa.Column('id', sa.BigInteger(), nullable=False),
    sa.Column('plc_id', sa.Integer(), nullable=False),
    sa.Column('state', sa.String(length=10), nullable=False),
    sa.Column('reason_code_id', sa.Integer(), nullable=True),
    sa.Column('started_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('ended_at', sa.DateTime(timezone=True), nullable=True),
    sa.CheckConstraint("state IN ('running', 'idle', 'breakdown', 'shutdown', 'no_data')", name=op.f('ck_machine_state_logs_state')),
    sa.CheckConstraint('ended_at >= started_at', name=op.f('ck_machine_state_logs_time_order')),
    sa.ForeignKeyConstraint(['plc_id'], ['plcs.id'], name=op.f('fk_machine_state_logs_plc_id')),
    sa.ForeignKeyConstraint(['reason_code_id'], ['reason_codes.id'], name=op.f('fk_machine_state_logs_reason_code_id')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_machine_state_logs'))
    )
    op.create_index('ix_machine_state_logs_plc_started', 'machine_state_logs', ['plc_id', 'started_at'], unique=False)
    op.create_index('uq_machine_state_logs_open', 'machine_state_logs', ['plc_id'], unique=True, postgresql_where=sa.text('ended_at IS NULL'))
    op.create_table('reject_logs',
    sa.Column('id', sa.BigInteger(), nullable=False),
    sa.Column('plc_id', sa.Integer(), nullable=False),
    sa.Column('recorded_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('reason_code_id', sa.Integer(), nullable=True),
    sa.Column('quantity', sa.Integer(), nullable=False),
    sa.Column('source', sa.String(length=10), nullable=False),
    sa.Column('user_id', sa.Integer(), nullable=True),
    sa.CheckConstraint("source IN ('plc', 'operator')", name=op.f('ck_reject_logs_source')),
    sa.CheckConstraint('quantity > 0', name=op.f('ck_reject_logs_quantity_positive')),
    sa.ForeignKeyConstraint(['plc_id'], ['plcs.id'], name=op.f('fk_reject_logs_plc_id')),
    sa.ForeignKeyConstraint(['reason_code_id'], ['reason_codes.id'], name=op.f('fk_reject_logs_reason_code_id')),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], name=op.f('fk_reject_logs_user_id')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_reject_logs'))
    )
    op.create_index('ix_reject_logs_plc_recorded', 'reject_logs', ['plc_id', 'recorded_at'], unique=False)
    op.create_table('shift_breaks',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('shift_id', sa.Integer(), nullable=False),
    sa.Column('name', sa.String(length=50), nullable=False),
    sa.Column('start_time', sa.Time(), nullable=False),
    sa.Column('end_time', sa.Time(), nullable=False),
    sa.CheckConstraint('start_time <> end_time', name=op.f('ck_shift_breaks_has_length')),
    sa.ForeignKeyConstraint(['shift_id'], ['shifts.id'], name=op.f('fk_shift_breaks_shift_id'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_shift_breaks'))
    )
    op.create_index(op.f('ix_shift_breaks_shift_id'), 'shift_breaks', ['shift_id'], unique=False)
    op.create_table('shift_summaries',
    sa.Column('id', sa.BigInteger(), nullable=False),
    sa.Column('plc_id', sa.Integer(), nullable=False),
    sa.Column('shift_id', sa.Integer(), nullable=False),
    sa.Column('shift_date', sa.Date(), nullable=False),
    sa.Column('planned_sec', sa.Double(), nullable=False),
    sa.Column('run_sec', sa.Double(), nullable=False),
    sa.Column('breakdown_sec', sa.Double(), nullable=False),
    sa.Column('shutdown_sec', sa.Double(), nullable=False),
    sa.Column('no_data_sec', sa.Double(), nullable=False),
    sa.Column('ideal_sec', sa.Double(), nullable=False),
    sa.Column('total', sa.Integer(), nullable=False),
    sa.Column('rejected', sa.Integer(), nullable=False),
    sa.ForeignKeyConstraint(['plc_id'], ['plcs.id'], name=op.f('fk_shift_summaries_plc_id')),
    sa.ForeignKeyConstraint(['shift_id'], ['shifts.id'], name=op.f('fk_shift_summaries_shift_id')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_shift_summaries')),
    sa.UniqueConstraint('plc_id', 'shift_id', 'shift_date', name=op.f('uq_shift_summaries_plc_id_shift_id_shift_date'))
    )


def downgrade() -> None:
    op.drop_table('shift_summaries')
    op.drop_index(op.f('ix_shift_breaks_shift_id'), table_name='shift_breaks')
    op.drop_table('shift_breaks')
    op.drop_index('ix_reject_logs_plc_recorded', table_name='reject_logs')
    op.drop_table('reject_logs')
    op.drop_index('uq_machine_state_logs_open', table_name='machine_state_logs', postgresql_where=sa.text('ended_at IS NULL'))
    op.drop_index('ix_machine_state_logs_plc_started', table_name='machine_state_logs')
    op.drop_table('machine_state_logs')
    op.drop_index('uq_dashboard_versions_published', table_name='dashboard_versions', postgresql_where=sa.text("status = 'published'"))
    op.drop_index('uq_dashboard_versions_draft', table_name='dashboard_versions', postgresql_where=sa.text("status = 'draft'"))
    op.drop_table('dashboard_versions')
    op.drop_table('tag_mappings')
    op.drop_index(op.f('ix_shifts_schedule_id'), table_name='shifts')
    op.drop_table('shifts')
    op.drop_index('uq_reason_codes_shared', table_name='reason_codes', postgresql_where=sa.text('plc_id IS NULL'))
    op.drop_index('uq_reason_codes_machine', table_name='reason_codes', postgresql_where=sa.text('plc_id IS NOT NULL'))
    op.drop_table('reason_codes')
    op.drop_table('production_counts')
    op.drop_table('dashboards')
    op.drop_table('users')
    op.drop_table('shift_schedules')
    op.drop_table('plcs')
