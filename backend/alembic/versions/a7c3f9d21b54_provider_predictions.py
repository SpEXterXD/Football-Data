"""provider_predictions: raw API-Football /predictions payloads (external signal).

Revision ID: a7c3f9d21b54
Revises: f155b44deb1d
Create Date: 2026-10-01 10:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
import sqlalchemy.dialects.postgresql as postgresql


revision: str = 'a7c3f9d21b54'
down_revision: Union[str, None] = 'f155b44deb1d'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table('provider_predictions',
    sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
    sa.Column('fixture_id', sa.Integer(), nullable=False),
    sa.Column('payload', postgresql.JSONB().with_variant(sa.JSON(), 'sqlite'), nullable=False),
    sa.Column('fetched_at', sa.DateTime(timezone=True), nullable=False),
    sa.ForeignKeyConstraint(['fixture_id'], ['fixtures.id'], name=op.f('fk_provider_predictions_fixture_id_fixtures'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_provider_predictions')),
    sa.UniqueConstraint('fixture_id', name=op.f('uq_provider_predictions_fixture_id'))
    )
    with op.batch_alter_table('provider_predictions', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_provider_predictions_fixture_id'), ['fixture_id'], unique=False)


def downgrade() -> None:
    with op.batch_alter_table('provider_predictions', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_provider_predictions_fixture_id'))
    op.drop_table('provider_predictions')
