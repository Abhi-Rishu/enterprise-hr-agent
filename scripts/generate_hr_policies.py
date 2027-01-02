import hashlib
import json

from dataclasses import dataclass
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]

POLICY_DIRECTORY = (
    PROJECT_ROOT / "data" / "hr_policies"
)

GENERAL_PERMISSION = "policy:read:general"
RESTRICTED_PERMISSION = "policy:read:restricted"

EFFECTIVE_DATE = "2026-01-01"
VERSION_NUMBER = 1


@dataclass(frozen=True)
class PolicyDefinition:

    policy_code: str
    title: str
    required_permission: str
    sections: tuple[tuple[str, str], ...]


POLICIES = (

    PolicyDefinition(
        policy_code="HR-HANDBOOK",
        title="Employee Handbook",
        required_permission=GENERAL_PERMISSION,
        sections=(
            (
                "Purpose and Scope",
                "Vertex is a fictional organization with "
                "approximately 1,000 employees. This handbook "
                "describes the internal workplace practices "
                "used in the WorkforceIQ AI demonstration.",
            ),
            (
                "Employment Responsibilities",
                "Employees are expected to maintain professional "
                "conduct, protect company information, "
                "complete assigned responsibilities and "
                "communicate workplace concerns promptly.",
            ),
            (
                "Employee Self-Service",
                "Employees may access their own profile, "
                "attendance, payroll and leave information. "
                "Access to information belonging to another "
                "employee requires appropriate authorization.",
            ),
            (
                "HR Support",
                "Employees should contact the HR department "
                "for employment-related questions, record "
                "corrections and policy clarification.",
            ),
        ),
    ),

    PolicyDefinition(
        policy_code="HR-ATTENDANCE",
        title="Attendance and Working Hours Policy",
        required_permission=GENERAL_PERMISSION,
        sections=(
            (
                "Standard Working Hours",
                "The standard office schedule is Monday "
                "through Friday, from 9:00 AM to 6:00 PM, "
                "including a one-hour meal break. "
                "Standard scheduled working time is "
                "eight hours per working day.",
            ),
            (
                "Attendance Recording",
                "Employees must record check-in and check-out "
                "using the approved attendance system. "
                "Attendance corrections must be submitted "
                "to HR for verification.",
            ),
            (
                "Late Arrival",
                "Employees should notify their reporting "
                "manager when they expect to arrive late. "
                "Repeated late arrivals may require "
                "a documented attendance review.",
            ),
            (
                "Absence Management",
                "Employees who cannot attend work should "
                "inform their reporting manager. Missing "
                "attendance records must be investigated "
                "before classifying an employee as absent.",
            ),
        ),
    ),

    PolicyDefinition(
        policy_code="HR-LEAVE",
        title="Leave and Holiday Policy",
        required_permission=GENERAL_PERMISSION,
        sections=(
            (
                "Annual Leave",
                "Eligible full-time employees receive "
                "18 days of paid annual leave per "
                "calendar year under this fictional policy.",
            ),
            (
                "Casual Leave",
                "Eligible employees receive six days "
                "of paid casual leave per calendar year "
                "for personal requirements.",
            ),
            (
                "Sick Leave",
                "Eligible employees receive eight days "
                "of paid sick leave per calendar year. "
                "Employees should notify their reporting "
                "manager when illness prevents attendance.",
            ),
            (
                "Leave Application",
                "Planned leave should be requested in advance. "
                "Leave requests require approval by an "
                "authorized reviewer. A pending request "
                "does not constitute approved leave.",
            ),
            (
                "Available Leave Balance",
                "Available leave is determined using recorded "
                "allocations, consumed leave and reservations. "
                "Employees should check their personal leave "
                "balance because entitlement may differ "
                "from the standard allocation.",
            ),
        ),
    ),

    PolicyDefinition(
        policy_code="HR-WFH",
        title="Work From Home Policy",
        required_permission=GENERAL_PERMISSION,
        sections=(
            (
                "Eligibility",
                "Employees whose responsibilities can be "
                "performed remotely may request work from "
                "home with their reporting manager's approval.",
            ),
            (
                "Remote Working Limit",
                "Eligible employees may request up to two "
                "standard work-from-home days per week. "
                "Additional remote working arrangements "
                "require HR and manager approval.",
            ),
            (
                "Request Procedure",
                "Employees should submit planned remote "
                "working requests at least one working day "
                "in advance. Emergency requests may be "
                "considered by the reporting manager.",
            ),
            (
                "Remote Working Responsibilities",
                "Remote employees must remain available "
                "during agreed working hours, attend "
                "scheduled meetings and use approved "
                "company systems.",
            ),
        ),
    ),

    PolicyDefinition(
        policy_code="HR-COMPENSATION",
        title="Compensation and Benefits Policy",
        required_permission=GENERAL_PERMISSION,
        sections=(
            (
                "Salary Structure",
                "Employee compensation may include basic "
                "salary, house rent allowance and other "
                "approved allowances. Individual compensation "
                "is determined by the recorded salary structure.",
            ),
            (
                "Payroll Schedule",
                "Monthly payroll is normally scheduled "
                "for payment by the fifth working day "
                "of the following month. Actual payment "
                "status must be verified from payroll records.",
            ),
            (
                "Payroll Confidentiality",
                "Individual salary and payroll records "
                "are confidential. Employees may access "
                "their own records, while broader access "
                "requires authorized payroll permissions.",
            ),
            (
                "Payroll Corrections",
                "Employees should report payroll discrepancies "
                "to HR or Finance. Corrections require "
                "verification and authorized processing.",
            ),
        ),
    ),

    PolicyDefinition(
        policy_code="HR-TRAVEL",
        title="Travel and Expense Reimbursement Policy",
        required_permission=GENERAL_PERMISSION,
        sections=(
            (
                "Business Travel Approval",
                "Official business travel requires prior "
                "approval from the reporting manager.",
            ),
            (
                "Eligible Expenses",
                "Approved transportation, accommodation "
                "and reasonable business-related meal "
                "expenses may be reimbursed.",
            ),
            (
                "Expense Submission",
                "Employees should submit supporting "
                "receipts and an expense statement within "
                "seven calendar days after completing "
                "approved business travel.",
            ),
            (
                "Review and Reimbursement",
                "Expense claims are reviewed by the "
                "authorized manager and Finance department. "
                "Unsupported or personal expenses are "
                "not normally reimbursable.",
            ),
        ),
    ),

    PolicyDefinition(
        policy_code="HR-CONDUCT",
        title="Employee Code of Conduct",
        required_permission=GENERAL_PERMISSION,
        sections=(
            (
                "Professional Conduct",
                "Employees must treat colleagues, customers "
                "and business partners respectfully.",
            ),
            (
                "Workplace Respect",
                "Harassment, bullying, discrimination "
                "and retaliation are prohibited under "
                "the organization's internal policy.",
            ),
            (
                "Conflicts of Interest",
                "Employees should disclose actual or "
                "potential conflicts of interest to HR "
                "or their reporting manager.",
            ),
            (
                "Reporting Concerns",
                "Employees may report suspected misconduct "
                "through designated HR reporting channels. "
                "Reports should be handled confidentially.",
            ),
        ),
    ),

    PolicyDefinition(
        policy_code="HR-SECURITY",
        title="Information Security Policy",
        required_permission=GENERAL_PERMISSION,
        sections=(
            (
                "Account Protection",
                "Employees must use individual accounts "
                "and protect their authentication credentials. "
                "Sharing passwords or access tokens "
                "is prohibited.",
            ),
            (
                "Data Access",
                "Company data may be accessed only "
                "for authorized business purposes. "
                "Employees must not attempt to bypass "
                "role-based access controls.",
            ),
            (
                "Sensitive Information",
                "Employee records, salary details and "
                "restricted business documents must not "
                "be disclosed to unauthorized parties.",
            ),
            (
                "Incident Reporting",
                "Suspected credential compromise, data "
                "leakage or unauthorized access must "
                "be reported promptly to the designated "
                "IT security team.",
            ),
        ),
    ),

    PolicyDefinition(
        policy_code="HR-RECRUITMENT",
        title="Recruitment and Probation Policy",
        required_permission=GENERAL_PERMISSION,
        sections=(
            (
                "Recruitment",
                "Recruitment decisions are based on "
                "job-related qualifications, relevant "
                "experience and documented assessment.",
            ),
            (
                "Onboarding",
                "New employees complete identity verification, "
                "employment documentation and the "
                "organization's orientation program.",
            ),
            (
                "Probation Period",
                "The standard probation period is three "
                "months unless an alternative period "
                "is specified in the employee's "
                "employment agreement.",
            ),
            (
                "Confirmation",
                "Employment confirmation is subject "
                "to a documented performance review "
                "and authorized HR approval.",
            ),
        ),
    ),

    PolicyDefinition(
        policy_code="HR-SEPARATION",
        title="Resignation and Separation Policy",
        required_permission=GENERAL_PERMISSION,
        sections=(
            (
                "Resignation Procedure",
                "Employees should submit their resignation "
                "through the approved HR process and "
                "inform their reporting manager.",
            ),
            (
                "Standard Notice Period",
                "The standard notice period for confirmed "
                "employees is 30 calendar days under "
                "this fictional policy. Individual "
                "employment agreements may specify "
                "different arrangements.",
            ),
            (
                "Handover",
                "Departing employees are expected to "
                "complete assigned handover responsibilities "
                "and return organization-owned property.",
            ),
            (
                "Final Settlement",
                "Final settlement is processed following "
                "verification of employment records, "
                "clearance requirements and approved "
                "outstanding amounts.",
            ),
        ),
    ),

    PolicyDefinition(
        policy_code="HR-PERFORMANCE",
        title="Restricted HR Performance Calibration Guide",
        required_permission=RESTRICTED_PERMISSION,
        sections=(
            (
                "Restricted Access",
                "This document is intended only for "
                "authorized HR personnel and administrators "
                "with restricted policy access.",
            ),
            (
                "Performance Review Cycle",
                "The organization conducts two formal "
                "performance review cycles each year, "
                "with review windows in June and December.",
            ),
            (
                "Internal Calibration",
                "Authorized reviewers evaluate documented "
                "performance evidence, role responsibilities "
                "and consistency of assessment criteria.",
            ),
            (
                "Confidential Review Records",
                "Internal calibration discussions and "
                "individual assessment records must not "
                "be disclosed to unauthorized employees.",
            ),
            (
                "Decision Review",
                "Final performance decisions require "
                "documented review and appropriate "
                "management approval. Automated tools "
                "must not independently determine "
                "employment outcomes.",
            ),
        ),
    ),

    PolicyDefinition(
        policy_code="HR-GRIEVANCE",
        title="Workplace Grievance Policy",
        required_permission=GENERAL_PERMISSION,
        sections=(
            (
                "Scope",
                "Employees may raise concerns relating "
                "to workplace conduct, working conditions, "
                "employment processes or interpersonal "
                "workplace issues.",
            ),
            (
                "Submission Process",
                "Employees may submit workplace grievances "
                "to the HR department through designated "
                "communication channels.",
            ),
            (
                "Acknowledgement",
                "HR aims to acknowledge submitted grievances "
                "within two working days and provide "
                "information about the review process.",
            ),
            (
                "Confidentiality and Follow-Up",
                "Grievances should be handled confidentially. "
                "Retaliation against employees who raise "
                "concerns in good faith is prohibited.",
            ),
        ),
    ),
)


def render_document(
    policy: PolicyDefinition,
) -> str:

    parts = [
        f"# {policy.title}",
        (
            "Fictional Vertex organizational policy. "
            "Created exclusively for the WorkforceIQ AI "
            "portfolio demonstration."
        ),
    ]

    for section_title, content in policy.sections:

        parts.append(
            f"## {section_title}\n\n{content}"
        )

    return "\n\n".join(parts) + "\n"


def generate_policy_files(
    output_directory: Path,
) -> list[dict]:

    documents = []

    pending_files: dict[Path, bytes] = {}

    for policy in POLICIES:

        filename = (
            policy.policy_code.lower() + ".md"
        )

        content = render_document(policy)

        content_bytes = content.encode("utf-8")

        checksum = hashlib.sha256(
            content_bytes
        ).hexdigest()

        pending_files[
            output_directory / filename
        ] = content_bytes

        documents.append({
            "policy_code": policy.policy_code,
            "title": policy.title,
            "version_number": VERSION_NUMBER,
            "source_name": filename,
            "effective_date": EFFECTIVE_DATE,
            "required_permission": (
                policy.required_permission
            ),
            "content_sha256": checksum,
        })

    manifest = {
        "organization": "Vertex",
        "synthetic": True,
        "documents": documents,
    }

    manifest_content = (
        json.dumps(
            manifest,
            indent=4,
            ensure_ascii=False,
        ) + "\n"
    ).encode("utf-8")

    pending_files[
        output_directory / "manifest.json"
    ] = manifest_content

    # Check all existing files before writing anything.
    # Never silently overwrite modified documents.

    for path, content_bytes in pending_files.items():

        if (
            path.exists()
            and path.read_bytes() != content_bytes
        ):

            raise FileExistsError(
                f"Existing file has different content: {path}"
            )

    output_directory.mkdir(
        parents=True,
        exist_ok=True,
    )

    for path, content_bytes in pending_files.items():

        if not path.exists():

            path.write_bytes(content_bytes)

    return documents


def main():

    print("=" * 60)
    print("WorkforceIQ AI - HR Policy Generator")
    print("=" * 60)

    documents = generate_policy_files(
        POLICY_DIRECTORY
    )

    general_count = 0
    restricted_count = 0

    for document in documents:

        print(
            f"{document['policy_code']} | "
            f"{document['required_permission']}"
        )

        if (
            document["required_permission"]
            == GENERAL_PERMISSION
        ):

            general_count += 1

        else:

            restricted_count += 1

    print("\n" + "=" * 60)
    print("POLICY GENERATION SUMMARY")
    print("=" * 60)

    print(f"Total documents: {len(documents)}")
    print(f"General documents: {general_count}")
    print(f"Restricted documents: {restricted_count}")
    print(f"Output directory: {POLICY_DIRECTORY}")
    print("Gemini API calls: 0")

    print("\nPolicy generation completed successfully.")


if __name__ == "__main__":

    main()