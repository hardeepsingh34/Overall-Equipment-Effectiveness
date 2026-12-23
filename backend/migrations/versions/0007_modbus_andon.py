"""Modbus TCP devices and Andon calls"""

import sqlalchemy as sa
from alembic import op

revision = '0007'
down_revision = '0006'
branch_labels = None
depends_on = None

MOMENT = sa.DateTime(timezone=True)


def upgrade() -> None:
    op.add_column('plcs', sa.Column('protocol', sa.String(length=10), server_default='s7', nullable=False))
    op.add_column('plcs', sa.Column('unit_id', sa.Integer(), server_default='1', nullable=False))
    op.add_column('plcs', sa.Column('low_word_first', sa.Boolean(), server_default='false', nullable=False))
    op.create_check_constraint(op.f('ck_plcs_protocol'), 'plcs', "protocol IN ('s7', 'modbus')")
    # Several devices can sit behind one gateway, each with its own unit ID.
    op.drop_constraint(op.f('uq_plcs_ip_address_port'), 'plcs')
    op.create_unique_constraint(op.f('uq_plcs_ip_address_port_unit_id'), 'plcs', ['ip_address', 'port', 'unit_id'])
    op.create_table('andon_calls',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('plc_id', sa.Integer(), nullable=False),
        sa.Column('kind', sa.String(length=12), nullable=False),
        sa.Column('started_at', MOMENT, nullable=False),
        sa.Column('started_by', sa.Integer(), nullable=True),
        sa.Column('answered_at', MOMENT, nullable=True),
        sa.Column('answered_by', sa.Integer(), nullable=True),
        sa.Column('closed_at', MOMENT, nullable=True),
        sa.Column('closed_by', sa.Integer(), nullable=True),
        sa.CheckConstraint("kind IN ('maintenance', 'material', 'quality', 'supervisor')",
                           name=op.f('ck_andon_calls_kind')),
        sa.ForeignKeyConstraint(['plc_id'], ['plcs.id'], name=op.f('fk_andon_calls_plc_id'), ondelete='CASCADE'),
        *(sa.ForeignKeyConstraint([c], ['users.id'], name=op.f(f'fk_andon_calls_{c}'), ondelete='SET NULL')
          for c in ('started_by', 'answered_by', 'closed_by')),
        sa.PrimaryKeyConstraint('id', name=op.f('pk_andon_calls')))
    op.create_index('ix_andon_calls_started', 'andon_calls', ['started_at'])
    op.create_index('uq_andon_calls_open', 'andon_calls', ['plc_id', 'kind'], unique=True,
                    postgresql_where=sa.text('closed_at IS NULL'))


def downgrade() -> None:
    op.drop_table('andon_calls')
    op.drop_constraint(op.f('uq_plcs_ip_address_port_unit_id'), 'plcs')
    op.create_unique_constraint(op.f('uq_plcs_ip_address_port'), 'plcs', ['ip_address', 'port'])
    op.drop_constraint(op.f('ck_plcs_protocol'), 'plcs')
    for column in ('low_word_first', 'unit_id', 'protocol'):
        op.drop_column('plcs', column)
