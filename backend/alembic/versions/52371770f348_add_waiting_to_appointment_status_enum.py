"""add waiting to appointment status enum

Revision ID: 52371770f348
Revises: 117f7a4a7a3c
Create Date: 2026-03-29 12:29:09.955002

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '52371770f348'
down_revision: Union[str, Sequence[str], None] = '117f7a4a7a3c'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

def upgrade() -> None:
    op.execute("ALTER TYPE appointmentstatusenum ADD VALUE IF NOT EXISTS 'waiting'")

def downgrade() -> None:
    pass
