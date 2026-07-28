"""Create an idempotent OpenEduCat SIS demonstration dataset.

Run from the OdooWorkplace directory:

    Get-Content .\odoo19\scripts\setup_sis_demo_data.py |
        .\odoo19\.venv\Scripts\python.exe .\odoo19\server\odoo-bin shell `
        -c .\odoo19\config\odoo.conf -d odoo19db --no-http

All records use stable codes, registration numbers, or logins so the script
can safely be run again to refresh the demonstration data.
"""

import base64
from datetime import date, timedelta

from odoo import Command


def upsert(model, domain, values):
    record = env[model].sudo().search(domain, limit=1)
    if record:
        record.write(values)
    else:
        record = env[model].sudo().create(values)
    return record


def country(code):
    return env["res.country"].sudo().search([("code", "=", code)], limit=1)


kenya = country("KE")
uganda = country("UG")
tanzania = country("TZ")

# Academic structure
departments = {
    "CIT": upsert(
        "op.department",
        [("code", "=", "CIT")],
        {"name": "Computing and Information Technology", "code": "CIT"},
    ),
    "BUS": upsert(
        "op.department",
        [("code", "=", "BUS")],
        {"name": "Business and Entrepreneurship", "code": "BUS"},
    ),
    "EDU": upsert(
        "op.department",
        [("code", "=", "EDU")],
        {"name": "Education and Social Sciences", "code": "EDU"},
    ),
}

levels = {
    name: upsert("op.program.level", [("name", "=", name)], {"name": name})
    for name in ("Certificate", "Diploma", "Undergraduate")
}

program_specs = (
    ("BCS", "Bachelor of Science in Computer Science", "Undergraduate", "CIT"),
    ("DBA", "Diploma in Business Administration", "Diploma", "BUS"),
    ("BEP", "Bachelor of Education (Primary)", "Undergraduate", "EDU"),
    ("FCF", "Foundation Certificate", "Certificate", "CIT"),
)
programs = {}
for code, name, level, department in program_specs:
    programs[code] = upsert(
        "op.program",
        [("code", "=", code)],
        {
            "name": name,
            "code": code,
            "program_level_id": levels[level].id,
            "department_id": departments[department].id,
            "min_unit_load": 3,
            "max_unit_load": 7,
        },
    )

subject_specs = (
    ("CSC101", "Programming Fundamentals", "both", "compulsory", "CIT"),
    ("CSC102", "Database Systems", "both", "compulsory", "CIT"),
    ("MAT101", "Discrete Mathematics", "theory", "compulsory", "CIT"),
    ("WEB101", "Web Development", "both", "elective", "CIT"),
    ("BUS101", "Principles of Management", "theory", "compulsory", "BUS"),
    ("ACC101", "Financial Accounting", "both", "compulsory", "BUS"),
    ("COM101", "Business Communication", "theory", "elective", "BUS"),
    ("EDU101", "Foundations of Education", "theory", "compulsory", "EDU"),
    ("EDU102", "Curriculum and Instruction", "both", "compulsory", "EDU"),
    ("ICT001", "Digital Literacy", "both", "compulsory", "CIT"),
)
subjects = {}
for code, name, subject_type, registration_type, department in subject_specs:
    subjects[code] = upsert(
        "op.subject",
        [("code", "=", code)],
        {
            "name": name,
            "code": code,
            "type": subject_type,
            "subject_type": registration_type,
            "department_id": departments[department].id,
            "grade_weightage": 100,
        },
    )

course_specs = (
    ("BCS-Y1", "BSc Computer Science - Year 1", "BCS", ("CSC101", "CSC102", "MAT101", "WEB101")),
    ("DBA-Y1", "Diploma Business Administration - Year 1", "DBA", ("BUS101", "ACC101", "COM101")),
    ("BEP-Y1", "Bachelor of Education - Year 1", "BEP", ("EDU101", "EDU102", "COM101")),
    ("FCF-2025", "Foundation Certificate - 2025", "FCF", ("ICT001",)),
)
courses = {}
for code, name, program, subject_codes in course_specs:
    courses[code] = upsert(
        "op.course",
        [("code", "=", code)],
        {
            "name": name,
            "code": code,
            "program_id": programs[program].id,
            "department_id": programs[program].department_id.id,
            "evaluation_type": "GPA",
            "min_unit_load": 3,
            "max_unit_load": 7,
            "subject_ids": [Command.set([subjects[item].id for item in subject_codes])],
        },
    )

batch_specs = (
    ("BCS26A", "BCS 2026 Cohort A", "BCS-Y1", date(2026, 1, 12), date(2026, 12, 18)),
    ("DBA26A", "DBA 2026 Cohort A", "DBA-Y1", date(2026, 1, 12), date(2026, 12, 18)),
    ("BEP26A", "BEd 2026 Cohort A", "BEP-Y1", date(2026, 1, 12), date(2026, 12, 18)),
    ("FCF25A", "Foundation 2025 Cohort", "FCF-2025", date(2025, 1, 13), date(2025, 11, 28)),
)
batches = {}
for code, name, course_code, start_date, end_date in batch_specs:
    batches[code] = upsert(
        "op.batch",
        [("code", "=", code)],
        {
            "name": name,
            "code": code,
            "course_id": courses[course_code].id,
            "start_date": start_date,
            "end_date": end_date,
        },
    )

academic_year = upsert(
    "op.academic.year",
    [("name", "=", "2026 Academic Year")],
    {
        "name": "2026 Academic Year",
        "start_date": date(2026, 1, 1),
        "end_date": date(2026, 12, 31),
        "term_structure": "others",
    },
)
term_specs = (
    ("Term 1", date(2026, 1, 5), date(2026, 4, 24)),
    ("Term 2", date(2026, 5, 4), date(2026, 8, 21)),
    ("Term 3", date(2026, 9, 1), date(2026, 12, 11)),
)
terms = {}
for name, start_date, end_date in term_specs:
    terms[name] = upsert(
        "op.academic.term",
        [("name", "=", name), ("academic_year_id", "=", academic_year.id)],
        {
            "name": name,
            "term_start_date": start_date,
            "term_end_date": end_date,
            "academic_year_id": academic_year.id,
        },
    )

categories = {
    code: upsert("op.category", [("code", "=", code)], {"name": name, "code": code})
    for code, name in (
        ("GOV", "Government Sponsored"),
        ("PRV", "Private Sponsored"),
        ("INT", "International Student"),
    )
}

# Faculty records reuse the already-created role-demo user partners.
faculty_specs = (
    (
        "demo.faculty@openeducat.local",
        "Grace",
        "Wanjiku",
        date(1986, 3, 14),
        "female",
        "CIT",
        ("CSC101", "WEB101"),
        "+254 711 100 101",
    ),
    (
        "demo.attendance.user@openeducat.local",
        "Peter",
        "Omondi",
        date(1982, 9, 21),
        "male",
        "BUS",
        ("BUS101", "COM101"),
        "+254 711 100 102",
    ),
    (
        "demo.exams.user@openeducat.local",
        "Sarah",
        "Naliaka",
        date(1989, 6, 8),
        "female",
        "EDU",
        ("EDU101", "EDU102"),
        "+254 711 100 103",
    ),
)
faculties = {}
for login, first, last, birth_date, gender, department, subject_codes, mobile in faculty_specs:
    user = env["res.users"].sudo().search([("login", "=", login)], limit=1)
    if not user:
        raise RuntimeError(f"Required role-demo user is missing: {login}")
    user.partner_id.write(
        {
            "name": f"{first} {last}",
            "phone": mobile,
            "street": "University Way",
            "city": "Nairobi",
            "country_id": kenya.id,
        }
    )
    faculty = env["op.faculty"].sudo().search([("partner_id", "=", user.partner_id.id)], limit=1)
    faculty_values = {
        "partner_id": user.partner_id.id,
        "first_name": first,
        "last_name": last,
        "birth_date": birth_date,
        "gender": gender,
        "nationality": kenya.id,
        "main_department_id": departments[department].id,
        "allowed_department_ids": [Command.set([departments[department].id])],
        "faculty_subject_ids": [Command.set([subjects[item].id for item in subject_codes])],
    }
    if faculty:
        faculty.write(faculty_values)
    else:
        faculty = env["op.faculty"].sudo().create(faculty_values)
    if not faculty.image_1920:
        faculty.partner_id.image_1920 = faculty.partner_id._avatar_generate_svg()
    faculties[department] = faculty

# Student profiles, including every Community field visible in the profile screenshot.
student_specs = (
    {
        "gr_no": "OE2026-001",
        "first": "Amina",
        "middle": "Njeri",
        "last": "Kamau",
        "gender": "f",
        "birth": date(2005, 5, 6),
        "blood": "A-",
        "email": "amina.kamau@student.demo",
        "mobile": "+254 712 450 001",
        "street": "12 Mamlaka Road",
        "city": "Nairobi",
        "country": kenya,
        "nationality": kenya,
        "category": "GOV",
        "course": "BCS-Y1",
        "batch": "BCS26A",
        "roll": "BCS-001",
        "subjects": ("CSC101", "CSC102", "MAT101", "WEB101"),
        "portal_login": "demo.student@openeducat.local",
    },
    {
        "gr_no": "OE2026-002",
        "first": "Brian",
        "middle": "Kiptoo",
        "last": "Cheruiyot",
        "gender": "m",
        "birth": date(2004, 11, 17),
        "blood": "O+",
        "email": "brian.cheruiyot@student.demo",
        "mobile": "+254 712 450 002",
        "street": "45 Nandi Road",
        "city": "Eldoret",
        "country": kenya,
        "nationality": kenya,
        "category": "PRV",
        "course": "BCS-Y1",
        "batch": "BCS26A",
        "roll": "BCS-002",
        "subjects": ("CSC101", "CSC102", "MAT101"),
    },
    {
        "gr_no": "OE2026-003",
        "first": "Chao",
        "middle": "Asha",
        "last": "Mwangangi",
        "gender": "f",
        "birth": date(2005, 2, 9),
        "blood": "B+",
        "email": "chao.mwangangi@student.demo",
        "mobile": "+254 712 450 003",
        "street": "8 Beach Road",
        "city": "Mombasa",
        "country": kenya,
        "nationality": kenya,
        "category": "GOV",
        "course": "BCS-Y1",
        "batch": "BCS26A",
        "roll": "BCS-003",
        "subjects": ("CSC101", "CSC102", "MAT101", "WEB101"),
    },
    {
        "gr_no": "OE2026-004",
        "first": "Daniel",
        "middle": "Okello",
        "last": "Ouma",
        "gender": "m",
        "birth": date(2003, 8, 26),
        "blood": "AB+",
        "email": "daniel.ouma@student.demo",
        "mobile": "+254 712 450 004",
        "street": "19 Oginga Odinga Street",
        "city": "Kisumu",
        "country": kenya,
        "nationality": kenya,
        "category": "PRV",
        "course": "DBA-Y1",
        "batch": "DBA26A",
        "roll": "DBA-001",
        "subjects": ("BUS101", "ACC101", "COM101"),
    },
    {
        "gr_no": "OE2026-005",
        "first": "Esther",
        "middle": "Atieno",
        "last": "Odhiambo",
        "gender": "f",
        "birth": date(2004, 12, 3),
        "blood": "O-",
        "email": "esther.odhiambo@student.demo",
        "mobile": "+254 712 450 005",
        "street": "22 Milimani Estate",
        "city": "Nakuru",
        "country": kenya,
        "nationality": kenya,
        "category": "GOV",
        "course": "DBA-Y1",
        "batch": "DBA26A",
        "roll": "DBA-002",
        "subjects": ("BUS101", "ACC101"),
    },
    {
        "gr_no": "OE2026-006",
        "first": "Farid",
        "middle": "Hassan",
        "last": "Ali",
        "gender": "m",
        "birth": date(2005, 7, 12),
        "blood": "A+",
        "email": "farid.ali@student.demo",
        "mobile": "+254 712 450 006",
        "street": "31 Kenyatta Avenue",
        "city": "Garissa",
        "country": kenya,
        "nationality": kenya,
        "category": "PRV",
        "course": "BEP-Y1",
        "batch": "BEP26A",
        "roll": "BEP-001",
        "subjects": ("EDU101", "EDU102", "COM101"),
    },
    {
        "gr_no": "OE2026-007",
        "first": "Gloria",
        "middle": "Akello",
        "last": "Nabwire",
        "gender": "f",
        "birth": date(2004, 4, 18),
        "blood": "B-",
        "email": "gloria.nabwire@student.demo",
        "mobile": "+256 772 450 007",
        "street": "Plot 10 Makerere Hill",
        "city": "Kampala",
        "country": uganda,
        "nationality": uganda,
        "category": "INT",
        "course": "BEP-Y1",
        "batch": "BEP26A",
        "roll": "BEP-002",
        "subjects": ("EDU101", "EDU102"),
    },
    {
        "gr_no": "OE2026-008",
        "first": "Hassan",
        "middle": "Juma",
        "last": "Mwinyi",
        "gender": "m",
        "birth": date(2003, 10, 30),
        "blood": "AB-",
        "email": "hassan.mwinyi@student.demo",
        "mobile": "+255 754 450 008",
        "street": "14 Bagamoyo Road",
        "city": "Dar es Salaam",
        "country": tanzania,
        "nationality": tanzania,
        "category": "INT",
        "course": "DBA-Y1",
        "batch": "DBA26A",
        "roll": "DBA-003",
        "subjects": ("BUS101", "ACC101", "COM101"),
    },
)

students = {}
for index, spec in enumerate(student_specs, start=1):
    emergency = upsert(
        "res.partner",
        [("email", "=", f"guardian{index}@sis.demo")],
        {
            "name": f"{spec['last']} Family Emergency Contact",
            "email": f"guardian{index}@sis.demo",
            "phone": f"+254 733 550 {index:03d}",
            "city": spec["city"],
            "country_id": spec["country"].id,
        },
    )
    portal_user = False
    if spec.get("portal_login"):
        portal_user = env["res.users"].sudo().search(
            [("login", "=", spec["portal_login"])], limit=1
        )
    student = env["op.student"].sudo().search([("gr_no", "=", spec["gr_no"])], limit=1)
    if not student and portal_user:
        student = env["op.student"].sudo().search(
            [("user_id", "=", portal_user.id)], limit=1
        )
    if student:
        partner = student.partner_id
    elif portal_user:
        partner = portal_user.partner_id
    else:
        partner = env["res.partner"].sudo().create({"name": "New Student"})
    full_name = " ".join((spec["first"], spec["middle"], spec["last"]))
    partner.write(
        {
            "name": full_name,
            "email": spec["email"],
            "phone": spec["mobile"],
            "street": spec["street"],
            "city": spec["city"],
            "country_id": spec["country"].id,
            "zip": f"00{index:03d}",
        }
    )
    values = {
        "partner_id": partner.id,
        "first_name": spec["first"],
        "middle_name": spec["middle"],
        "last_name": spec["last"],
        "name": full_name,
        "birth_date": spec["birth"],
        "blood_group": spec["blood"],
        "gender": spec["gender"],
        "nationality": spec["nationality"].id,
        "emergency_contact": emergency.id,
        "id_number": f"ID-DEMO-{2026000 + index}",
        "gr_no": spec["gr_no"],
        "category_id": categories[spec["category"]].id,
        "barcode": f"STU{2026000 + index}",
    }
    if portal_user:
        values["user_id"] = portal_user.id
    if student:
        student.write(values)
    else:
        student = env["op.student"].sudo().create(values)
    if not student.image_1920:
        student.partner_id.image_1920 = student.partner_id._avatar_generate_svg()
    students[spec["gr_no"]] = student

    document_name = f"Enrollment Verification - {spec['gr_no']}.txt"
    document_body = (
        f"DEMONSTRATION RECORD\n\n"
        f"Student: {full_name}\n"
        f"Registration number: {spec['gr_no']}\n"
        f"Course: {courses[spec['course']].name}\n"
        f"Batch: {batches[spec['batch']].name}\n"
        f"Academic year: {academic_year.name}\n"
    ).encode()
    attachment = env["ir.attachment"].sudo().search(
        [
            ("res_model", "=", "op.student"),
            ("res_id", "=", student.id),
            ("name", "=", document_name),
        ],
        limit=1,
    )
    attachment_values = {
        "name": document_name,
        "res_model": "op.student",
        "res_id": student.id,
        "type": "binary",
        "mimetype": "text/plain",
        "datas": base64.b64encode(document_body),
    }
    if attachment:
        attachment.write(attachment_values)
    else:
        env["ir.attachment"].sudo().create(attachment_values)

    selected_subjects = [subjects[item].id for item in spec["subjects"]]
    enrollment = env["op.student.course"].sudo().search(
        [
            ("student_id", "=", student.id),
            ("course_id", "=", courses[spec["course"]].id),
            ("batch_id", "=", batches[spec["batch"]].id),
        ],
        limit=1,
    )
    enrollment_values = {
        "student_id": student.id,
        "course_id": courses[spec["course"]].id,
        "batch_id": batches[spec["batch"]].id,
        "roll_number": spec["roll"],
        "academic_years_id": academic_year.id,
        "academic_term_id": terms["Term 2"].id,
        "subject_ids": [Command.set(selected_subjects)],
        "state": "running",
    }
    if enrollment:
        enrollment.write(enrollment_values)
    else:
        enrollment = env["op.student.course"].sudo().create(enrollment_values)

    registration = env["op.subject.registration"].sudo().search(
        [
            ("student_id", "=", student.id),
            ("course_id", "=", courses[spec["course"]].id),
            ("batch_id", "=", batches[spec["batch"]].id),
        ],
        limit=1,
    )
    compulsory = [
        subjects[item].id
        for item in spec["subjects"]
        if subjects[item].subject_type == "compulsory"
    ]
    electives = [
        subjects[item].id
        for item in spec["subjects"]
        if subjects[item].subject_type == "elective"
    ]
    registration_values = {
        "student_id": student.id,
        "course_id": courses[spec["course"]].id,
        "batch_id": batches[spec["batch"]].id,
        "compulsory_subject_ids": [Command.set(compulsory)],
        "elective_subject_ids": [Command.set(electives)],
        "min_unit_load": courses[spec["course"]].min_unit_load,
        "max_unit_load": courses[spec["course"]].max_unit_load,
        "state": "approved",
    }
    if registration:
        registration.write(registration_values)
    else:
        env["op.subject.registration"].sudo().create(registration_values)

# A completed 2025 enrollment illustrates retained multi-year academic history.
amina = students["OE2026-001"]
historic = env["op.student.course"].sudo().search(
    [
        ("student_id", "=", amina.id),
        ("course_id", "=", courses["FCF-2025"].id),
        ("batch_id", "=", batches["FCF25A"].id),
    ],
    limit=1,
)
historic_values = {
    "student_id": amina.id,
    "course_id": courses["FCF-2025"].id,
    "batch_id": batches["FCF25A"].id,
    "roll_number": "FCF-025",
    "subject_ids": [Command.set([subjects["ICT001"].id])],
    "state": "finished",
}
if historic:
    historic.write(historic_values)
else:
    env["op.student.course"].sudo().create(historic_values)

# Parent/guardian links, including the existing parent portal account.
relationship = upsert(
    "op.parent.relationship", [("name", "=", "Guardian")], {"name": "Guardian"}
)
parent_specs = (
    (
        "demo.parent@openeducat.local",
        "Mary Wanjiru Kamau",
        "+254 722 600 001",
        ("OE2026-001", "OE2026-002"),
    ),
    (None, "Joseph Mwangangi", "+254 722 600 002", ("OE2026-003",)),
    (None, "Rose Atieno Odhiambo", "+254 722 600 003", ("OE2026-004", "OE2026-005")),
    (None, "Ahmed Hassan Ali", "+254 722 600 004", ("OE2026-006",)),
)
for number, (login, name, mobile, student_numbers) in enumerate(parent_specs, start=1):
    parent_user = (
        env["res.users"].sudo().search([("login", "=", login)], limit=1)
        if login
        else False
    )
    email = login if login else f"parent{number}@sis.demo"
    partner = parent_user.partner_id if parent_user else upsert(
        "res.partner", [("email", "=", email)], {"name": name, "email": email}
    )
    partner.write(
        {
            "name": name,
            "email": email,
            "phone": mobile,
            "city": "Nairobi",
            "country_id": kenya.id,
        }
    )
    parent = env["op.parent"].sudo().search(
        [("user_id", "=", parent_user.id)], limit=1
    ) if parent_user else env["op.parent"].sudo().search(
        [("name", "=", partner.id)], limit=1
    )
    parent_values = {
        "name": partner.id,
        "student_ids": [Command.set([students[item].id for item in student_numbers])],
        "relationship_id": relationship.id,
        "mobile": mobile,
        "email": email,
    }
    if parent_user:
        parent_values["user_id"] = parent_user.id
    if parent:
        parent.write(parent_values)
    else:
        env["op.parent"].sudo().create(parent_values)

# Library card numbers are generated by OpenEduCat's sequence and shown on profiles.
card_type = upsert(
    "op.library.card.type",
    [("name", "=", "Standard Student Card")],
    {
        "name": "Standard Student Card",
        "allow_media": 5,
        "duration": 14,
        "penalty_amt_per_day": 20,
    },
)
for student in students.values():
    if not student.library_card_id:
        env["op.library.card"].sudo().create(
            {
                "partner_id": student.partner_id.id,
                "library_card_type_id": card_type.id,
                "issue_date": date(2026, 1, 12),
                "type": "student",
                "student_id": student.id,
            }
        )

# Attendance mirrors the screenshot's per-student present/unexcused/excused/late view.
register_specs = (
    ("BCS-T2", "BCS Year 1 - Term 2", "BCS-Y1", "BCS26A", "CSC101", "CIT"),
    ("DBA-T2", "DBA Year 1 - Term 2", "DBA-Y1", "DBA26A", "BUS101", "BUS"),
    ("BEP-T2", "BEd Year 1 - Term 2", "BEP-Y1", "BEP26A", "EDU101", "EDU"),
)
attendance_dates = tuple(date(2026, 6, 1) + timedelta(days=offset) for offset in range(12))
for register_code, name, course_code, batch_code, subject_code, faculty_key in register_specs:
    register = upsert(
        "op.attendance.register",
        [("code", "=", register_code)],
        {
            "name": name,
            "code": register_code,
            "course_id": courses[course_code].id,
            "batch_id": batches[batch_code].id,
            "subject_id": subjects[subject_code].id,
        },
    )
    enrolled = env["op.student.course"].sudo().search(
        [
            ("course_id", "=", courses[course_code].id),
            ("batch_id", "=", batches[batch_code].id),
            ("state", "=", "running"),
        ]
    ).mapped("student_id")
    for day_index, attendance_date in enumerate(attendance_dates):
        sheet = env["op.attendance.sheet"].sudo().search(
            [
                ("register_id", "=", register.id),
                ("attendance_date", "=", attendance_date),
                ("session_id", "=", False),
            ],
            limit=1,
        )
        sheet_values = {
            "register_id": register.id,
            "attendance_date": attendance_date,
            "faculty_id": faculties[faculty_key].id,
            "state": "done",
        }
        if sheet:
            sheet.write(sheet_values)
        else:
            sheet = env["op.attendance.sheet"].sudo().create(sheet_values)
        for student_index, student in enumerate(enrolled):
            status_index = (day_index + student_index) % 11
            status = (
                {"absent": True, "remark": "Absent without notice"}
                if status_index == 4
                else {"excused": True, "remark": "Approved medical absence"}
                if status_index == 7
                else {"late": True, "remark": "Arrived after register closed"}
                if status_index == 9
                else {"present": True, "remark": "Present"}
            )
            line = env["op.attendance.line"].sudo().search(
                [
                    ("attendance_id", "=", sheet.id),
                    ("student_id", "=", student.id),
                ],
                limit=1,
            )
            line_values = {
                "attendance_id": sheet.id,
                "student_id": student.id,
                "present": False,
                "absent": False,
                "excused": False,
                "late": False,
                **status,
            }
            if line:
                line.write(line_values)
            else:
                env["op.attendance.line"].sudo().create(line_values)

env.cr.commit()
print("SIS demo data committed")
print(f"students={len(students)}")
print(f"faculty={env['op.faculty'].sudo().search_count([])}")
print(f"courses={env['op.course'].sudo().search_count([])}")
print(f"batches={env['op.batch'].sudo().search_count([])}")
print(f"subjects={env['op.subject'].sudo().search_count([])}")
print(f"enrollments={env['op.student.course'].sudo().search_count([])}")
print(f"subject_registrations={env['op.subject.registration'].sudo().search_count([])}")
print(f"parents={env['op.parent'].sudo().search_count([])}")
print(f"library_cards={env['op.library.card'].sudo().search_count([])}")
print(
    "student_documents="
    f"{env['ir.attachment'].sudo().search_count([('res_model', '=', 'op.student'), ('res_id', 'in', [student.id for student in students.values()])])}"
)
print(f"attendance_sheets={env['op.attendance.sheet'].sudo().search_count([])}")
print(f"attendance_lines={env['op.attendance.line'].sudo().search_count([])}")
