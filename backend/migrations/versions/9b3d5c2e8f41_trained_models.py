"""models trained from uploaded files"""
from alembic import op
import sqlalchemy as sa

revision = '9b3d5c2e8f41'
down_revision = '6c0f1a745199'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        'trained_models',
        sa.Column('id', sa.String(length=80), nullable=False),
        sa.Column('process', sa.String(length=60), nullable=False),
        sa.Column('process_name', sa.String(length=120), nullable=False),
        sa.Column('source_name', sa.String(length=200), nullable=False),
        sa.Column('card', sa.JSON(), nullable=False),
        sa.Column('bundle', sa.LargeBinary(), nullable=False),
        sa.Column('table', sa.LargeBinary(), nullable=True),
        sa.Column('created_by', sa.Integer(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(['created_by'], ['users.id'], ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id'),
    )
    with op.batch_alter_table('trained_models', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_trained_models_process'), ['process'], unique=False)


def downgrade() -> None:
    with op.batch_alter_table('trained_models', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_trained_models_process'))
    op.drop_table('trained_models')
