"""4M category of each loss reason"""

import sqlalchemy as sa
from alembic import op

revision = '0006'
down_revision = '0005'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column('reason_codes', sa.Column('category', sa.String(length=10), nullable=True))
    op.create_check_constraint(op.f('ck_reason_codes_category'), 'reason_codes',
                               "category IN ('machine', 'material', 'method', 'manpower')")


def downgrade() -> None:
    op.drop_constraint(op.f('ck_reason_codes_category'), 'reason_codes')
    op.drop_column('reason_codes', 'category')
