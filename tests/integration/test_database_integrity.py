from datetime import date, datetime, UTC
from decimal import Decimal
from hashlib import sha256
from uuid import uuid4
import os
import pytest

from sqlalchemy import (
    create_engine,
    insert,
    select,
    text,
    update
)

from contextlib import contextmanager
from sqlalchemy.exc import DBAPIError
from sqlalchemy.pool import NullPool

from backend.migration_config import get_migration_url

from backend.app.models import (
    Department,
    Employee,
    Attendance,
    LeaveType,
    LeaveBalance,
    LeaveRequest,
    SalaryStructure,
    Payroll,
    Permission,
    HRDocument,
    DocumentEmbedding,
    Role,
    User,
    ApprovalRequest
)


@contextmanager
def expect_sqlstate(expected_code):

    with pytest.raises(DBAPIError) as exc_info:
        yield

    details = exc_info.value.orig.args[0]

    assert isinstance(details, dict)

    assert details.get("C") == expected_code, (
        f"Expected SQLSTATE {expected_code}, "
        f"received {details.get('C')}"
    )

# ==========================================================
# Transactional database fixture
# ==========================================================

@pytest.fixture
def connection():

    url = get_migration_url()

    test_db_mode = os.getenv(
        "WORKFORCEIQ_TEST_DB_MODE",
        "windows",
    )

    expected_ports = {
        "windows": 5433,
        "docker": 5432,
    }

    expected_port = expected_ports.get(test_db_mode)

    if (
        expected_port is None
        or url.host not in ("127.0.0.1", "localhost")
        or url.database != "workforceiq"
        or url.port != expected_port
    ):
        pytest.fail(
            "Integrity tests must run against the "
            "configured local development database."
        )

    test_engine = create_engine(
        url,
        poolclass=NullPool
    )

    try:
        with test_engine.connect() as conn:

            transaction = conn.begin()

            try:
                yield conn
            finally:
                if transaction.is_active:
                    transaction.rollback()

    finally:
        test_engine.dispose()


def insert_id(connection, model, **values):

    table = model.__table__

    return connection.execute(
        insert(table)
        .values(**values)
        .returning(table.c.id)
    ).scalar_one()


# ==========================================================
# Synthetic test employee fixture
# ==========================================================

def create_test_employee(connection, department_id):

    token = uuid4().hex[:12]

    return insert_id(
        connection,
        Employee,
        employee_code=f"T{token}",
        first_name="Test",
        last_name="Employee",
        work_email=f"{token}@example.invalid",
        job_title="Software Engineer",
        department_id=department_id,
        hire_date=date(2025, 1, 1),
        employment_type="full_time",
        status="active"
    )


@pytest.fixture
def employee_record(connection):

    token = uuid4().hex[:12]

    department_id = insert_id(
        connection,
        Department,
        code=f"T{token}",
        name=f"Test Department {token}"
    )

    employee_id = create_test_employee(
        connection,
        department_id
    )

    return {
        "employee_id": employee_id,
        "department_id": department_id
    }


# ==========================================================
# Synthetic leave balance fixture
# ==========================================================

@pytest.fixture
def leave_record(connection, employee_record):

    token = uuid4().hex[:12]

    leave_type_id = insert_id(
        connection,
        LeaveType,
        code=f"T{token}",
        name=f"Test Leave {token}",
        annual_entitlement=Decimal("24.00")
    )

    balance_id = insert_id(
        connection,
        LeaveBalance,
        employee_id=employee_record["employee_id"],
        leave_type_id=leave_type_id,
        leave_year=2026,
        allocated_days=Decimal("24.00"),
        used_days=Decimal("8.00"),
        reserved_days=Decimal("3.00")
    )

    return {
        **employee_record,
        "leave_type_id": leave_type_id,
        "balance_id": balance_id
    }


# ==========================================================
# TEST 1: Duplicate attendance prevention
# ==========================================================

def test_duplicate_attendance_rejected(
    connection,
    employee_record
):

    attendance = {
        "employee_id": employee_record["employee_id"],
        "department_id": employee_record["department_id"],
        "work_date": date(2026, 1, 5),
        "scheduled_minutes": 480,
        "worked_minutes": 480,
        "status": "present"
    }

    connection.execute(
        insert(Attendance.__table__).values(**attendance)
    )

    with expect_sqlstate("23505"):

        with connection.begin_nested():

            connection.execute(
                insert(Attendance.__table__).values(
                    **attendance
                )
            )


# ==========================================================
# TEST 2: Generated leave balance and overbooking prevention
# ==========================================================

def test_leave_balance_calculation(
    connection,
    leave_record
):

    balance_id = leave_record["balance_id"]

    available_days = connection.execute(
        select(LeaveBalance.available_days)
        .where(LeaveBalance.id == balance_id)
    ).scalar_one()

    assert available_days == Decimal("13.00")

    # Simulate the restricted application database role
    connection.execute(
        text("SET LOCAL ROLE workforceiq_app")
    )

    with expect_sqlstate("23514"):

        with connection.begin_nested():

            connection.execute(
                update(LeaveBalance.__table__)
                .where(LeaveBalance.id == balance_id)
                .values(reserved_days=Decimal("20.00"))
            )

    remaining = connection.execute(
        select(LeaveBalance.available_days)
        .where(LeaveBalance.id == balance_id)
    ).scalar_one()

    assert remaining == Decimal("13.00")


# ==========================================================
# TEST 3: Leave balance foreign key validation
# ==========================================================

def test_leave_request_requires_valid_balance(
    connection,
    leave_record
):

    values = {
        "employee_id": leave_record["employee_id"],
        "leave_type_id": leave_record["leave_type_id"],
        "leave_year": 2026,
        "start_date": date(2026, 2, 2),
        "end_date": date(2026, 2, 3),
        "requested_days": Decimal("2.00"),
        "status": "pending"
    }

    connection.execute(
        insert(LeaveRequest.__table__).values(**values)
    )

    invalid_values = {
        **values,
        "leave_year": 2027,
        "start_date": date(2027, 2, 2),
        "end_date": date(2027, 2, 3)
    }

    with expect_sqlstate("23503"):

        with connection.begin_nested():

            connection.execute(
                insert(LeaveRequest.__table__)
                .values(**invalid_values)
            )


# ==========================================================
# TEST 4: Payroll calculation and salary ownership
# ==========================================================

def test_payroll_calculation_and_salary_ownership(
    connection,
    employee_record
):

    salary = connection.execute(
        insert(SalaryStructure.__table__)
        .values(
            employee_id=employee_record["employee_id"],
            basic_salary=Decimal("35000.00"),
            hra=Decimal("15000.00"),
            other_allowances=Decimal("10000.00"),
            effective_from=date(2026, 1, 1)
        )
        .returning(
            SalaryStructure.id,
            SalaryStructure.monthly_gross
        )
    ).one()

    assert salary.monthly_gross == Decimal("60000.00")

    payroll_values = {
        "employee_id": employee_record["employee_id"],
        "department_id": employee_record["department_id"],
        "salary_structure_id": salary.id,
        "payroll_month": date(2026, 1, 1),
        "gross_pay": Decimal("60000.00"),
        "deductions": Decimal("5000.00")
    }

    net_pay = connection.execute(
        insert(Payroll.__table__)
        .values(**payroll_values)
        .returning(Payroll.net_pay)
    ).scalar_one()

    assert net_pay == Decimal("55000.00")

    other_employee_id = create_test_employee(
        connection,
        employee_record["department_id"]
    )

    invalid_payroll = {
        **payroll_values,
        "employee_id": other_employee_id
    }

    # Another employee cannot use this salary structure
    with expect_sqlstate("23503"):

        with connection.begin_nested():

            connection.execute(
                insert(Payroll.__table__)
                .values(**invalid_payroll)
            )


# ==========================================================
# TEST 5: Actual vector storage and similarity retrieval
# ==========================================================

def test_live_vector_similarity(connection):

    token = uuid4().hex[:12]

    permission_id = insert_id(
        connection,
        Permission,
        code=f"policy:test:{token}"
    )

    document_id = insert_id(
        connection,
        HRDocument,
        policy_code=f"TEST-{token}",
        title="Synthetic HR Policy",
        source_name="test_policy.md",
        content_sha256=sha256(
            b"Synthetic HR Policy"
        ).hexdigest(),
        required_permission_id=permission_id,
        effective_date=date(2026, 1, 1),
        published_at=datetime.now(UTC),
        status="published"
    )

    vector_a = [1.0] + [0.0] * 767
    vector_b = [0.0, 1.0] + [0.0] * 766

    connection.execute(
        insert(DocumentEmbedding.__table__),
        [
            {
                "document_id": document_id,
                "chunk_index": 0,
                "content": "Annual leave policy",
                "embedding_model": "synthetic-test",
                "embedding": vector_a
            },
            {
                "document_id": document_id,
                "chunk_index": 1,
                "content": "Attendance policy",
                "embedding_model": "synthetic-test",
                "embedding": vector_b
            }
        ]
    )

    # Query using the application's database privileges
    connection.execute(
        text("SET LOCAL ROLE workforceiq_app")
    )

    result = connection.execute(
        select(
            DocumentEmbedding.content,
            DocumentEmbedding.embedding
        )
        .where(
            DocumentEmbedding.document_id == document_id
        )
        .order_by(
            DocumentEmbedding.embedding.cosine_distance(
                vector_a
            )
        )
        .limit(1)
    ).one()

    assert result.content == "Annual leave policy"

    assert len(result.embedding) == 768


# ==========================================================
# TEST 6: Self-approval prevention
# ==========================================================

def test_self_approval_rejected(
    connection,
    leave_record
):

    token = uuid4().hex[:12]

    role_id = insert_id(
        connection,
        Role,
        name=f"test_role_{token}"
    )

    user_id = insert_id(
        connection,
        User,
        email=f"{token}@example.invalid",
        password_hash="TEST_ONLY_NOT_A_PASSWORD_HASH",
        role_id=role_id,
        employee_id=leave_record["employee_id"]
    )

    leave_request_id = insert_id(
        connection,
        LeaveRequest,
        employee_id=leave_record["employee_id"],
        leave_type_id=leave_record["leave_type_id"],
        leave_year=2026,
        start_date=date(2026, 2, 2),
        end_date=date(2026, 2, 2),
        requested_days=Decimal("1.00"),
        status="pending"
    )

    with expect_sqlstate("23514"):

        with connection.begin_nested():

            connection.execute(
                insert(ApprovalRequest.__table__)
                .values(
                    leave_request_id=leave_request_id,
                    requested_by_id=user_id,
                    reviewer_id=user_id,
                    idempotency_key=uuid4(),
                    status="approved",
                    decided_at=datetime.now(UTC)
                )
            )

    # A normal pending approval should succeed
    insert_id(
        connection,
        ApprovalRequest,
        leave_request_id=leave_request_id,
        requested_by_id=user_id,
        idempotency_key=uuid4(),
        status="pending"
    )


# ==========================================================
# TEST 7: Audit log append-only enforcement
# ==========================================================

def test_audit_log_insert_only(connection):

    connection.execute(
        text("SET LOCAL ROLE workforceiq_app")
    )

    connection.execute(
        text(
            """
            INSERT INTO public.audit_logs (action, outcome)
            VALUES ('test.audit', 'success')
            """
        )
    )

    with expect_sqlstate("42501"):

        with connection.begin_nested():

            connection.execute(
                text("SELECT * FROM public.audit_logs LIMIT 1")
            )