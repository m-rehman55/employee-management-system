# AGENTS.md - Repository Guide for AI Coding Agents

Welcome to the **Apex Enterprise Employee Management System (EMS)**. This document acts as the authoritative repository guide for AI coding assistants and autonomous agents.

## 1. Project Overview & Scope

- **Application:** Enterprise Employee Management System (EMS).
- **Core Stack:** Python 3.12, Flask, Flask-SQLAlchemy, SQLite, Bootstrap 5, Chart.js 4.4, JetBrains Mono, Plus Jakarta Sans.
- **Fixed University Scope (CSE601330):** Exactly 5 functional areas:
  1. Employee Management
  2. Department Management
  3. Leave Management
  4. Attendance Management
  5. Payroll Management
- **Database Schema:** Minimum 40 models required; exactly 45 verified SQLAlchemy database models are implemented. Do NOT remove or modify models without authorization.

## 2. Directory Layout & Architecture

```
WEB DEVELOPMENT/
├── app.py                      # Flask application factory (create_app)
├── extensions.py               # SQLAlchemy db instance
├── seed.py                     # Initial database seeder (45 models populated)
├── instance/ems.db             # SQLite database file
├── DESIGN.md                   # Authoritative visual system & design tokens
├── AGENTS.md                   # This agent guidance document
├── CLAUDE.md                   # Coding assistant workflow conventions
├── routes/                     # Blueprint view handlers
│   ├── auth_routes.py          # Session auth, login, logout, password resets
│   ├── dashboard_routes.py     # Executive analytics & Chart.js endpoints
│   ├── employee_routes.py      # Employee directory & profile CRUD
│   ├── department_routes.py    # Department lifecycle CRUD
│   ├── leave_routes.py         # Leave application & approval workflows
│   ├── attendance_routes.py    # Shift logs, clock-in/out records
│   ├── payroll_routes.py       # Salary structures & payslip ledger
│   └── admin_routes.py         # System administration & DB backups
├── models/                     # 45 genuine SQLAlchemy entity models
│   ├── employee.py             # Employee, bank details, emergency contacts, skills...
│   ├── department.py           # Department, projects, locations, assets...
│   ├── leave.py                # LeaveRequest, LeaveType, LeaveBalance, LeavePolicy...
│   ├── attendance.py           # AttendanceRecord, Shift, OvertimeRecord, BreakLog...
│   └── payroll.py              # PayrollRecord, SalaryStructure, Allowance, Deduction...
├── templates/                  # Jinja2 templates (extending base.html)
│   ├── base.html               # Shared layout, quiet sidebar, topbar, theme engine
│   └── dashboard/index.html    # Interactive Chart.js visual analytics & Bento grid
├── static/
│   ├── css/style.css           # Design tokens, typography, dark/light theme CSS
│   └── js/main.js              # Theme engine, CSRF injection, safe confirmations
└── tests/                      # Automated test suite (Pytest)
    ├── test_persistence.py     # Database restart persistence verification
    └── test_system.py          # 21 comprehensive unit & security tests
```

## 3. Verification & Testing Commands

Always run verification before and after making code modifications:

```bash
# Run complete test suite (21 tests)
.\venv\Scripts\python.exe -m pytest -v

# Run individual module tests
.\venv\Scripts\python.exe -m pytest tests/test_system.py -k "test_forty_models_requirement"
.\venv\Scripts\python.exe -m pytest tests/test_system.py -k "test_toggle_theme"
```

## 4. Design & Style Rules (Cross-Reference DESIGN.md)

- Adhere strictly to [DESIGN.md](file:///d:/Desktop/WEB%20DEVELOPMENT/DESIGN.md).
- Keep UI quiet, authoritative, and enterprise-grade.
- Preserve tabular formatting (`font-variant-numeric: tabular-nums`) across all financial, date, and hour data.
- Ensure all components support both Light and Dark themes with zero contrast violations.
