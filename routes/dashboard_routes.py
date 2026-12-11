"""
routes/dashboard_routes.py - Dashboard Blueprint.
Computes and renders database-driven analytics and summaries across all 5 modules.
"""
from datetime import date
from flask import Blueprint, render_template, request, session, make_response, redirect, url_for, jsonify
from extensions import db
from models.employee import Employee
from models.department import Department
from models.leave import LeaveRequest, LeaveBalance
from models.attendance import AttendanceRecord
from models.payroll import PayrollRecord, PayrollPeriod
from models.auth import AuditLog, PasswordResetRequest, Role, User
from utils.decorators import login_required
from utils.security import safe_local_url

dashboard_bp = Blueprint('dashboard', __name__)

@dashboard_bp.route('/')
@dashboard_bp.route('/dashboard')
@login_required
def index():
    """Renders a role-tailored dashboard with real-time database calculations."""
    role_name = session.get('role_name', 'Employee')
    current_theme = request.cookies.get('app_theme')
    if current_theme not in {'light', 'dark'}:
        current_theme = 'auto'

    # Tailored Self-Service Workspace for Employee role
    if role_name == 'Employee':
        emp_id = session.get('employee_id')
        emp = db.session.get(Employee, emp_id) if emp_id else None
        my_balances = LeaveBalance.query.filter_by(employee_id=emp_id).all() if emp_id else []
        my_total_remaining_leaves = sum(float(b.remaining_days or 0) for b in my_balances)
        my_pending_leaves = LeaveRequest.query.filter_by(employee_id=emp_id, status='Pending').count() if emp_id else 0
        my_approved_leaves = LeaveRequest.query.filter_by(employee_id=emp_id, status='Approved').count() if emp_id else 0
        my_recent_leaves = LeaveRequest.query.filter_by(employee_id=emp_id).order_by(LeaveRequest.id.desc()).limit(5).all() if emp_id else []
        my_recent_attendance = AttendanceRecord.query.filter_by(employee_id=emp_id).order_by(AttendanceRecord.work_date.desc()).limit(5).all() if emp_id else []
        my_recent_payslips = PayrollRecord.query.filter_by(employee_id=emp_id).order_by(PayrollRecord.id.desc()).limit(5).all() if emp_id else []
        my_latest_payslip = my_recent_payslips[0] if my_recent_payslips else None
        my_present_count = AttendanceRecord.query.filter(AttendanceRecord.employee_id == emp_id, AttendanceRecord.status.in_(['Present', 'Half-Day'])).count() if emp_id else 0
        my_late_count = AttendanceRecord.query.filter_by(employee_id=emp_id, status='Late').count() if emp_id else 0

        return render_template(
            'dashboard/index.html',
            is_employee_portal=True,
            employee=emp,
            my_balances=my_balances,
            my_total_remaining_leaves=my_total_remaining_leaves,
            my_pending_leaves=my_pending_leaves,
            my_approved_leaves=my_approved_leaves,
            my_recent_leaves=my_recent_leaves,
            my_recent_attendance=my_recent_attendance,
            my_recent_payslips=my_recent_payslips,
            my_latest_payslip=my_latest_payslip,
            my_present_count=my_present_count,
            my_late_count=my_late_count,
            current_theme=current_theme
        )

    # Executive / Management Dashboard (Administrator, HR Manager, Custom Roles)
    total_employees = Employee.query.count()
    active_employees = Employee.query.filter_by(status='Active').count()
    total_departments = Department.query.count()
    pending_leaves = LeaveRequest.query.filter_by(status='Pending').count()

    today = date.today()
    today_attendance = AttendanceRecord.query.filter_by(work_date=today).count()

    latest_period = PayrollPeriod.query.order_by(PayrollPeriod.id.desc()).first()
    total_payroll_disbursed = 0
    payroll_records = []
    if latest_period:
        payroll_records = PayrollRecord.query.filter_by(payroll_period_id=latest_period.id).all()
        total_payroll_disbursed = sum(r.net_salary for r in payroll_records)

    recent_employees = Employee.query.order_by(Employee.id.desc()).limit(5).all()
    recent_leaves = LeaveRequest.query.order_by(LeaveRequest.id.desc()).limit(5).all()
    recent_attendance = AttendanceRecord.query.order_by(AttendanceRecord.id.desc()).limit(5).all()
    departments = Department.query.all()

    dept_names = [d.name for d in departments]
    dept_headcounts = [len(d.employees) for d in departments]
    dept_budgets = [float(d.budget) for d in departments]

    approved_leaves = LeaveRequest.query.filter_by(status='Approved').count()
    rejected_leaves = LeaveRequest.query.filter_by(status='Rejected').count()
    present_records = AttendanceRecord.query.filter(AttendanceRecord.status.in_(['Present', 'Half-Day'])).count()
    late_records = AttendanceRecord.query.filter_by(status='Late').count()
    absent_records = AttendanceRecord.query.filter_by(status='Absent').count()

    payroll_basic = sum(float(r.basic_salary) for r in payroll_records) if payroll_records else 0
    payroll_allowances = sum(float(r.total_allowances) for r in payroll_records) if payroll_records else 0
    payroll_deductions = sum(float(r.total_deductions) for r in payroll_records) if payroll_records else 0

    # Administrator Control Center Metrics
    recycle_bin_count = 0
    pending_resets_count = 0
    recent_audit_logs = []
    total_roles = 0
    total_users = 0
    if role_name == 'Administrator':
        recycle_bin_count = AuditLog.query.filter_by(action='SOFT_DELETE').count() + Employee.query.filter_by(status='Inactive').count()
        pending_resets_count = PasswordResetRequest.query.filter_by(status='Pending').count()
        recent_audit_logs = AuditLog.query.order_by(AuditLog.timestamp.desc(), AuditLog.id.desc()).limit(6).all()
        total_roles = Role.query.count()
        total_users = User.query.count()

    return render_template(
        'dashboard/index.html',
        is_employee_portal=False,
        total_employees=total_employees,
        active_employees=active_employees,
        total_departments=total_departments,
        pending_leaves=pending_leaves,
        today_attendance=today_attendance,
        total_payroll_disbursed=total_payroll_disbursed,
        latest_period=latest_period,
        recent_employees=recent_employees,
        recent_leaves=recent_leaves,
        recent_attendance=recent_attendance,
        departments=departments,
        current_theme=current_theme,
        dept_names=dept_names,
        dept_headcounts=dept_headcounts,
        dept_budgets=dept_budgets,
        approved_leaves=approved_leaves,
        rejected_leaves=rejected_leaves,
        present_records=present_records,
        late_records=late_records,
        absent_records=absent_records,
        payroll_basic=payroll_basic,
        payroll_allowances=payroll_allowances,
        payroll_deductions=payroll_deductions,
        recycle_bin_count=recycle_bin_count,
        pending_resets_count=pending_resets_count,
        recent_audit_logs=recent_audit_logs,
        total_roles=total_roles,
        total_users=total_users
    )


@dashboard_bp.route('/api/search')
@login_required
def global_search():
    """Real-time global search API scoped strictly to the authenticated user's role."""
    q = request.args.get('q', '').strip()
    if len(q) < 2:
        return jsonify({'results': []})

    role_name = session.get('role_name', 'Employee')
    emp_id = session.get('employee_id')
    results = []

    # 1. Search Employees (Admins/HR see all; Employees see only themselves)
    emp_query = Employee.query.filter(
        (Employee.first_name.ilike(f'%{q}%')) |
        (Employee.last_name.ilike(f'%{q}%')) |
        (Employee.employee_code.ilike(f'%{q}%')) |
        (Employee.email.ilike(f'%{q}%'))
    )
    if role_name == 'Employee':
        emp_query = emp_query.filter(Employee.id == (emp_id or -1))
    for e in emp_query.limit(5).all():
        results.append({
            'category': 'Employee',
            'title': e.full_name,
            'subtitle': f"{e.employee_code} • {e.department.name if e.department else 'Unassigned'}",
            'url': url_for('employees.detail', id=e.id),
            'icon': 'bi-person-badge'
        })

    # 2. Search Departments (scoped to own department for Employee role)
    dept_query = Department.query.filter((Department.name.ilike(f'%{q}%')) | (Department.code.ilike(f'%{q}%')))
    if role_name == 'Employee':
        emp_obj = db.session.get(Employee, emp_id) if emp_id else None
        dept_query = dept_query.filter(Department.id == (emp_obj.department_id if emp_obj and emp_obj.department_id else -1))
    for d in dept_query.limit(4).all():
        results.append({
            'category': 'Department',
            'title': d.name,
            'subtitle': f"{d.code} • {len(d.employees)} members",
            'url': url_for('departments.detail', id=d.id),
            'icon': 'bi-diagram-3'
        })

    # 3. Search Payroll / Payslips
    pay_query = PayrollRecord.query.join(Employee).filter(
        (Employee.first_name.ilike(f'%{q}%')) |
        (Employee.last_name.ilike(f'%{q}%')) |
        (PayrollRecord.payment_status.ilike(f'%{q}%'))
    )
    if role_name == 'Employee':
        pay_query = pay_query.filter(PayrollRecord.employee_id == (emp_id or -1))
    for p in pay_query.order_by(PayrollRecord.id.desc()).limit(4).all():
        results.append({
            'category': 'Payslip',
            'title': f"Payslip #{p.id} — {p.employee.full_name if p.employee else 'Staff'}",
            'subtitle': f"Rs. {p.net_salary:,.0f} • {p.payment_status} ({p.period.period_name if p.period else ''})",
            'url': url_for('payroll.detail', id=p.id),
            'icon': 'bi-receipt'
        })

    # 4. Search Leaves
    lv_query = LeaveRequest.query.join(Employee).filter(
        (Employee.first_name.ilike(f'%{q}%')) |
        (Employee.last_name.ilike(f'%{q}%')) |
        (LeaveRequest.status.ilike(f'%{q}%')) |
        (LeaveRequest.reason.ilike(f'%{q}%'))
    )
    if role_name == 'Employee':
        lv_query = lv_query.filter(LeaveRequest.employee_id == (emp_id or -1))
    for l in lv_query.order_by(LeaveRequest.id.desc()).limit(4).all():
        results.append({
            'category': 'Leave',
            'title': f"Leave #{l.id} — {l.employee.full_name if l.employee else 'Staff'}",
            'subtitle': f"{l.start_date} to {l.end_date} • {l.status}",
            'url': url_for('leaves.detail', id=l.id),
            'icon': 'bi-calendar-check'
        })

    # 5. Admin-only: Search Roles
    if role_name == 'Administrator':
        for r in Role.query.filter(Role.role_name.ilike(f'%{q}%')).limit(3).all():
            results.append({
                'category': 'System Role',
                'title': r.role_name,
                'subtitle': r.description or 'RBAC Role',
                'url': url_for('admin.list_roles'),
                'icon': 'bi-shield-check'
            })

    return jsonify({'results': results[:12]})

@dashboard_bp.route('/toggle-theme')
def toggle_theme():
    """Toggles or explicitly sets UI theme cookie between light and dark."""
    try:
        requested_theme = request.args.get('theme')
        if requested_theme in {'light', 'dark'}:
            new_theme = requested_theme
        else:
            current_theme = request.cookies.get('app_theme', 'light')
            new_theme = 'dark' if current_theme == 'light' else 'light'

        # If requested via AJAX or API fetch, return JSON directly
        if request.headers.get('X-Requested-With') == 'XMLHttpRequest' or request.is_json:
            from flask import jsonify
            response = make_response(jsonify({'status': 'ok', 'theme': new_theme}))
            response.set_cookie('app_theme', new_theme, path='/', max_age=365*24*60*60, samesite='Lax')
            return response

        fallback = url_for('dashboard.index') if 'user_id' in session else url_for('auth.login')
        ref = safe_local_url(request.referrer, fallback)
        if not ref or 'toggle-theme' in ref:
            ref = fallback
        response = make_response(redirect(ref))
        response.set_cookie('app_theme', new_theme, path='/', max_age=365*24*60*60, samesite='Lax')
        return response
    except Exception:
        fallback = url_for('dashboard.index') if 'user_id' in session else url_for('auth.login')
        return redirect(fallback)

