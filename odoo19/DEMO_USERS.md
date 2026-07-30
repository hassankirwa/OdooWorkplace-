# OpenEduCat demo accounts

> Demo credentials only. These passwords are stored in plain text by request.
> Do not expose this database to the internet or reuse these credentials in
> production.

Database: `odoo19db`

Login URL: <http://localhost:8071/web/login?db=odoo19db>

## Administrative and academic roles

| Role | Login | Password | Intended access |
|---|---|---|---|
| System Administrator | `demo.system.admin@openeducat.local` | `SysAdmin@Demo19!` | All Odoo settings and all installed OpenEduCat manager roles |
| Academic Manager | `demo.academic.manager@openeducat.local` | `AcademicMgr@19!` | Full SIS, student, faculty, course and academic configuration |
| Faculty | `demo.faculty@openeducat.local` | `Faculty@Demo19!` | Faculty-level SIS and student access |

## Operational User/Manager comparisons

| Role | Login | Password | Intended access |
|---|---|---|---|
| Admissions User | `demo.admissions.user@openeducat.local` | `AdmissionsUser@19!` | Admission applications and daily processing |
| Admissions Manager | `demo.admissions.manager@openeducat.local` | `AdmissionsMgr@19!` | Admissions plus management/configuration |
| Assignments User | `demo.assignments.user@openeducat.local` | `AssignmentsUser@19!` | Assignments and submissions |
| Assignments Manager | `demo.assignments.manager@openeducat.local` | `AssignmentsMgr@19!` | Assignments plus types/configuration |
| Attendance User | `demo.attendance.user@openeducat.local` | `AttendanceUser@19!` | Attendance sheets and lines |
| Attendance Manager | `demo.attendance.manager@openeducat.local` | `AttendanceMgr@19!` | Attendance plus configuration |
| Timetable User | `demo.timetable.user@openeducat.local` | `TimetableUser@19!` | Timetable operation and viewing |
| Timetable Manager | `demo.timetable.manager@openeducat.local` | `TimetableMgr@19!` | Timetable generation and configuration |
| Exams User | `demo.exams.user@openeducat.local` | `ExamsUser@Demo19!` | Sessions, exams, attendees and results |
| Exams Manager | `demo.exams.manager@openeducat.local` | `ExamsMgr@Demo19!` | Exams plus rooms, types and grade configuration |
| Library User | `demo.library.user@openeducat.local` | `LibraryUser@19!` | Library user operations |
| Library Manager | `demo.library.manager@openeducat.local` | `LibraryMgr@19!` | Library circulation, configuration and invoicing integration |

## Specialist and portal roles

| Role | Login | Password | Intended access |
|---|---|---|---|
| Finance Manager | `demo.finance.manager@openeducat.local` | `FinanceMgr@Demo19!` | OpenEduCat fees and customer invoicing |
| Facilities Manager | `demo.facilities.manager@openeducat.local` | `FacilitiesMgr@19!` | Activities, classrooms and facilities |
| Parent Records Manager | `demo.parent.manager@openeducat.local` | `ParentMgr@Demo19!` | Parent records and student-parent relationships |
| Student Portal | `demo.student@openeducat.local` | `Student@Demo19!` | Portal access linked to the demo student's own record |
| Parent Portal | `demo.parent@openeducat.local` | `Parent@Demo19!` | Portal access linked to the demo student as guardian |

## Recreate or refresh

The setup script is idempotent and can be rerun through the Odoo shell:

```powershell
Get-Content .\odoo19\scripts\setup_demo_users.py |
    .\odoo19\.venv\Scripts\python.exe .\odoo19\server\odoo-bin shell `
        --config .\odoo19\config\odoo.conf `
        --database odoo19db `
        --no-http
```

