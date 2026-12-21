"""grant restricted application permissions

Revision ID: 444d026f48eb
Revises: 0e5f54bea785
Create Date: 2026-12-21 16:38:37.119532

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '444d026f48eb'
down_revision: Union[str, Sequence[str], None] = '0e5f54bea785'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


READ_TABLES = """
    public.roles,
    public.permissions,
    public.role_permissions,
    public.departments,
    public.employees,
    public.users,
    public.attendance,
    public.leave_types,
    public.leave_balances,
    public.leave_requests,
    public.salary_structures,
    public.payroll,
    public.hr_documents,
    public.document_embeddings,
    public.conversation_threads,
    public.approval_requests
"""


WRITE_TABLES = """
    public.leave_requests,
    public.conversation_threads,
    public.approval_requests
"""


def upgrade():

    op.execute(
        f"""
        GRANT SELECT ON TABLE {READ_TABLES}
        TO workforceiq_app
        """
    )

    op.execute(
        f"""
        GRANT INSERT, UPDATE ON TABLE {WRITE_TABLES}
        TO workforceiq_app
        """
    )

    op.execute(
        """
        GRANT UPDATE (
            used_days,
            reserved_days,
            updated_at
        )
        ON TABLE public.leave_balances
        TO workforceiq_app
        """
    )

    op.execute(
        """
        GRANT INSERT ON TABLE public.audit_logs
        TO workforceiq_app
        """
    )

    op.execute(
        """
        GRANT USAGE ON SEQUENCE
            public.leave_requests_id_seq,
            public.audit_logs_id_seq
        TO workforceiq_app
        """
    )


def downgrade():

    op.execute(
        """
        REVOKE USAGE ON SEQUENCE
            public.leave_requests_id_seq,
            public.audit_logs_id_seq
        FROM workforceiq_app
        """
    )

    op.execute(
        """
        REVOKE INSERT ON TABLE public.audit_logs
        FROM workforceiq_app
        """
    )

    op.execute(
        """
        REVOKE UPDATE (
            used_days,
            reserved_days,
            updated_at
        )
        ON TABLE public.leave_balances
        FROM workforceiq_app
        """
    )

    op.execute(
        f"""
        REVOKE INSERT, UPDATE ON TABLE {WRITE_TABLES}
        FROM workforceiq_app
        """
    )

    op.execute(
        f"""
        REVOKE SELECT ON TABLE {READ_TABLES}
        FROM workforceiq_app
        """
    )