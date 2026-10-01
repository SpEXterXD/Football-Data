"""model_metrics scope: league/season columns + natural-key uniqueness for idempotent upserts.

Revision ID: b5e8f2c47a19
Revises: a7c3f9d21b54
Create Date: 2026-10-01 20:30:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'b5e8f2c47a19'
down_revision: Union[str, None] = 'a7c3f9d21b54'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table('model_metrics', schema=None) as batch_op:
        batch_op.add_column(sa.Column('league_id', sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column('season', sa.Integer(), nullable=True))
        batch_op.create_foreign_key(
            op.f('fk_model_metrics_league_id_leagues'), 'leagues', ['league_id'], ['id']
        )
        batch_op.create_index(batch_op.f('ix_model_metrics_league_id'), ['league_id'], unique=False)
        batch_op.create_unique_constraint(
            'uq_model_metrics_version_scope_metric',
            ['model_version', 'league_id', 'season', 'metric'],
        )


def downgrade() -> None:
    with op.batch_alter_table('model_metrics', schema=None) as batch_op:
        batch_op.drop_constraint('uq_model_metrics_version_scope_metric', type_='unique')
        batch_op.drop_index(batch_op.f('ix_model_metrics_league_id'))
        batch_op.drop_foreign_key(op.f('fk_model_metrics_league_id_leagues'))
        batch_op.drop_column('season')
        batch_op.drop_column('league_id')
