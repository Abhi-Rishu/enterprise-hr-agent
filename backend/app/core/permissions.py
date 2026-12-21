from enum import StrEnum


class PermissionCode(StrEnum):

    EMPLOYEE_READ_SELF = "employee:read:self"
    EMPLOYEE_READ_ALL = "employee:read:all"

    ATTENDANCE_READ_SELF = "attendance:read:self"
    ATTENDANCE_READ_ALL = "attendance:read:all"

    PAYROLL_READ_SELF = "payroll:read:self"
    PAYROLL_READ_ALL = "payroll:read:all"

    LEAVE_READ_SELF = "leave:read:self"
    LEAVE_READ_ALL = "leave:read:all"
    LEAVE_SUBMIT_SELF = "leave:submit:self"
    LEAVE_APPROVE = "leave:approve"

    POLICY_READ_GENERAL = "policy:read:general"
    POLICY_READ_RESTRICTED = "policy:read:restricted"

    REPORT_GENERATE = "report:generate"

    USER_MANAGE = "user:manage"
    ROLE_MANAGE = "role:manage"

    AUDIT_READ = "audit:read"