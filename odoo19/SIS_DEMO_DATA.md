# OpenEduCat SIS demo data

This dataset was prepared against the official OpenEduCat Student Information
System feature page and its three student screenshots.

## What is populated

- 8 student profiles with registration number, names, gender, birth date,
  blood group, nationality, category, identity number, phone, email, address,
  emergency contact, barcode, and generated avatar.
- 3 departments, 4 programs, 4 courses, 4 batches, and 10 subjects.
- 9 course-enrollment records with roll numbers, including one finished 2025
  enrollment for multi-year history.
- 8 approved subject registrations with compulsory and elective subjects.
- 2026 academic year and three terms.
- 3 faculty profiles linked to existing role-demo users.
- 4 guardian records, including the existing parent portal user, linked only
  to their assigned students.
- 8 student library cards.
- 8 basic enrollment-verification attachments on the student records.
- 3 attendance registers, 36 completed attendance sheets, and attendance
  lines with present, absent-unexcused, absent-excused, and late examples.

## Main portal demonstration

- Student: `demo.student@openeducat.local` / `Student@Demo19!`
- Parent: `demo.parent@openeducat.local` / `Parent@Demo19!`
- Academic manager: `demo.academic.manager@openeducat.local` /
  `AcademicMgr@19!`
- Attendance manager: `demo.attendance.manager@openeducat.local` /
  `AttendanceMgr@19!`

The complete role list remains in `DEMO_USERS.md`.

The student account authenticates and `/my` loads. The Community 19 package
does not provide the `/my/child` controller used by its parent-login redirect,
so the parent credentials authenticate but that page currently returns 404.
This is a package capability gap, not missing guardian data.

## Official-page gap audit

Available and demonstrated locally: profiles, emergency contacts, photos,
course/batch enrollment, roll numbers, subject registration, academic years
and terms, retained enrollment history, guardian links, basic attachments,
library card numbers, and attendance history.

Not present in this Community 19 source package: advanced document workflows,
health/medical records, discipline records, alumni conversion, achievements,
automatic gradebooks/report cards, early-warning dashboards, and the complete
parent self-service portal. Those official-page features require additional
OpenEduCat Enterprise/add-on modules or custom development.

## Refresh

The loader is idempotent:

```powershell
Get-Content .\odoo19\scripts\setup_sis_demo_data.py |
    .\odoo19\.venv\Scripts\python.exe .\odoo19\server\odoo-bin shell `
    -c .\odoo19\config\odoo.conf -d odoo19db --no-http
```

Before the first load, the database was backed up to:

`backups/odoo19db-before-sis-demo-20260726.dump`
