from datetime import date


RANDOM_SEED = 42

SEED_REFERENCE_DATE = date(2026, 12, 21)

COMPANY_EMAIL_DOMAIN = "vertex.example"


DEPARTMENTS = {
    "IT": {
        "name": "IT & Engineering",
        "count": 280,
        "jobs": [
            "Software Engineer",
            "Data Analyst",
            "DevOps Engineer",
            "QA Engineer"
        ]
    },

    "OPS": {
        "name": "Operations",
        "count": 220,
        "jobs": [
            "Operations Executive",
            "Operations Analyst",
            "Process Coordinator"
        ]
    },

    "SALES": {
        "name": "Sales",
        "count": 150,
        "jobs": [
            "Sales Executive",
            "Account Executive",
            "Business Development Executive"
        ]
    },

    "CS": {
        "name": "Customer Support",
        "count": 120,
        "jobs": [
            "Support Executive",
            "Customer Success Associate",
            "Technical Support Engineer"
        ]
    },

    "FIN": {
        "name": "Finance",
        "count": 80,
        "jobs": [
            "Accountant",
            "Financial Analyst",
            "Accounts Executive"
        ]
    },

    "MKT": {
        "name": "Marketing",
        "count": 70,
        "jobs": [
            "Marketing Executive",
            "Content Specialist",
            "Digital Marketing Analyst"
        ]
    },

    "HR": {
        "name": "Human Resources",
        "count": 50,
        "jobs": [
            "HR Executive",
            "Recruiter",
            "HR Business Partner"
        ]
    },

    "ADMIN": {
        "name": "Administration",
        "count": 30,
        "jobs": [
            "Administrative Executive",
            "Office Coordinator",
            "Facilities Executive"
        ]
    }
}


ROLES = {
    "employee": "Standard employee access",
    "hr_manager": "Authorized HR workforce management access",
    "admin": "Technical and administrative access"
}


PERMISSIONS = {
    "employee:read:self": "View own employee profile",
    "employee:read:all": "View all employee profiles",

    "attendance:read:self": "View own attendance",
    "attendance:read:all": "View workforce attendance",

    "payroll:read:self": "View own payroll",
    "payroll:read:all": "View authorized workforce payroll",

    "leave:read:self": "View own leave records",
    "leave:read:all": "View workforce leave records",

    "leave:submit:self": "Submit own leave request",
    "leave:approve": "Approve employee leave requests",

    "report:generate": "Generate workforce reports",

    "policy:read:general": "View general HR policies",
    "policy:read:restricted": "View restricted HR policies",

    "user:manage": "Manage application users",
    "role:manage": "Manage application roles",
    "audit:read": "View authorized audit logs"
}


EMPLOYEE_PERMISSIONS = {
    "employee:read:self",
    "attendance:read:self",
    "payroll:read:self",
    "leave:read:self",
    "leave:submit:self",
    "policy:read:general"
}


ROLE_PERMISSIONS = {
    "employee": EMPLOYEE_PERMISSIONS,

    "hr_manager": EMPLOYEE_PERMISSIONS | {
        "employee:read:all",
        "attendance:read:all",
        "payroll:read:all",
        "leave:read:all",
        "leave:approve",
        "report:generate",
        "policy:read:restricted"
    },

    "admin": EMPLOYEE_PERMISSIONS | {
        "employee:read:all",
        "user:manage",
        "role:manage",
        "audit:read"
    }
}