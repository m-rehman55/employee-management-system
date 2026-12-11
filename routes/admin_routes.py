"""Administrative operations that must not be exposed to ordinary users."""
from decimal import Decimal
from pathlib import Path
from flask import Blueprint, redirect, url_for, flash, send_file, abort, render_template, session, request
from utils.decorators import login_required, role_required
from utils.audit import log_audit
from utils.backup import create_sqlite_backup, sqlite_database_path
from utils.validators import validate_numeric
from utils.soft_delete import get_archived_items, restore_archived_record, purge_archived_record
from models.auth import PasswordResetRequest, PasswordResetToken, Role, User, AuditLog
from models.employee import Employee
from models.department import Department, Designation
from extensions import db
from utils.time import utc_now

admin_bp = Blueprint('admin', __name__, url_prefix='/admin')


@admin_bp.route('/password-resets', methods=['GET'])
@login_required
@role_required('Administrator')
def password_resets():
    requests = PasswordResetRequest.query.order_by(PasswordResetRequest.requested_at.desc()).all()
    return render_template('admin/password_resets.html', reset_requests=requests)


@admin_bp.route('/password-resets/<int:id>/approve', methods=['POST'])
@login_required
@role_required('Administrator')
def approve_password_reset(id):
    reset_request = db.get_or_404(PasswordResetRequest, id)
    if reset_request.status != 'Pending':
        flash('This password reset request has already been reviewed.', 'warning')
        return redirect(url_for('admin.password_resets'))
    PasswordResetToken.query.filter_by(user_id=reset_request.user_id, used_at=None).update({'used_at': utc_now()})
    reset, raw_token = PasswordResetToken.issue(reset_request.user)
    reset_request.status = 'Approved'
    reset_request.reviewed_at = utc_now()
    reset_request.reviewed_by = session.get('user_id')
    db.session.add(reset)
    db.session.commit()
    link = url_for('auth.reset_password', token=raw_token, _external=True)
    log_audit('APPROVE', 'PasswordResetRequest', id, f'Approved reset request for {reset_request.user.username}')
    return render_template('admin/password_resets.html', reset_requests=PasswordResetRequest.query.order_by(PasswordResetRequest.requested_at.desc()).all(), generated_link=link)


@admin_bp.route('/password-resets/<int:id>/reject', methods=['POST'])
@login_required
@role_required('Administrator')
def reject_password_reset(id):
    reset_request = db.get_or_404(PasswordResetRequest, id)
    if reset_request.status == 'Pending':
        reset_request.status = 'Rejected'
        reset_request.reviewed_at = utc_now()
        reset_request.reviewed_by = session.get('user_id')
        db.session.commit()
        log_audit('REJECT', 'PasswordResetRequest', id, f'Rejected reset request for {reset_request.user.username}')
    flash('Password reset request rejected.', 'info')
    return redirect(url_for('admin.password_resets'))


@admin_bp.route('/backup', methods=['POST'])
@login_required
@role_required('Administrator')
def backup():
    try:
        destination = create_sqlite_backup()
    except RuntimeError as exc:
        flash(str(exc), 'danger')
        return redirect(url_for('dashboard.index'))
    log_audit('BACKUP', 'Database', None, f'Created database backup {destination.name}')
    flash(f'Database backup created successfully: {destination.name}', 'success')
    return redirect(url_for('dashboard.index'))


@admin_bp.route('/backup/<path:filename>', methods=['GET'])
@login_required
@role_required('Administrator')
def download_backup(filename):
    backup_dir = sqlite_database_path().parent / 'backups'
    requested = (backup_dir / filename).resolve()
    if requested.parent != backup_dir.resolve() or not requested.is_file():
        abort(404)
    return send_file(requested, as_attachment=True, download_name=requested.name)


# -------------------------------------------------------------------------
# ROLE-BASED ACCESS CONTROL (RBAC) & USER PROVISIONING
# -------------------------------------------------------------------------

@admin_bp.route('/roles', methods=['GET'])
@login_required
@role_required('Administrator')
def list_roles():
    """READ: Displays all System Access Roles (RBAC), User accounts, and Organizational Designations."""
    roles = Role.query.order_by(Role.id).all()
    users = User.query.order_by(User.id).all()
    employees = Employee.query.filter_by(status='Active').order_by(Employee.first_name).all()
    departments = Department.query.filter_by(is_active=True).order_by(Department.name).all()
    designations = Designation.query.order_by(Designation.title).all()

    user_emp_ids = {u.employee_id for u in users if u.employee_id}
    available_employees = [e for e in employees if e.id not in user_emp_ids]

    return render_template(
        'admin/roles.html',
        roles=roles,
        users=users,
        available_employees=available_employees,
        departments=departments,
        designations=designations
    )


@admin_bp.route('/roles/add', methods=['POST'])
@login_required
@role_required('Administrator')
def add_role():
    """CREATE: Creates a new custom System Access Role (RBAC)."""
    role_name = request.form.get('role_name', '').strip()
    description = request.form.get('description', '').strip()

    if not role_name:
        flash("Role Name cannot be empty.", 'danger')
        return redirect(url_for('admin.list_roles'))

    if Role.query.filter(Role.role_name.ilike(role_name)).first():
        flash(f"System role '{role_name}' already exists.", 'warning')
        return redirect(url_for('admin.list_roles'))

    new_role = Role(role_name=role_name, description=description)
    db.session.add(new_role)
    db.session.commit()
    log_audit('CREATE', 'Role', new_role.id, f"Created system role '{new_role.role_name}'")
    flash(f"System role '{new_role.role_name}' has been created successfully!", 'success')
    return redirect(url_for('admin.list_roles'))


@admin_bp.route('/roles/<int:id>/edit', methods=['POST'])
@login_required
@role_required('Administrator')
def edit_role(id):
    """UPDATE: Updates an existing system role's description or custom name."""
    role = db.get_or_404(Role, id)
    role_name = request.form.get('role_name', '').strip()
    description = request.form.get('description', '').strip()

    # Core system roles cannot be renamed to protect permission decorators
    if role.role_name not in ['Administrator', 'HR Manager', 'Employee']:
        if role_name and role_name != role.role_name:
            existing = Role.query.filter(Role.role_name.ilike(role_name), Role.id != role.id).first()
            if existing:
                flash(f"Another role named '{role_name}' already exists.", 'danger')
                return redirect(url_for('admin.list_roles'))
            role.role_name = role_name

    role.description = description
    db.session.commit()
    log_audit('UPDATE', 'Role', role.id, f"Updated system role '{role.role_name}'")
    flash(f"System role '{role.role_name}' updated successfully!", 'success')
    return redirect(url_for('admin.list_roles'))


@admin_bp.route('/roles/<int:id>/delete', methods=['POST'])
@login_required
@role_required('Administrator')
def delete_role(id):
    """DELETE: Removes a custom system role (core protected roles cannot be deleted)."""
    role = db.get_or_404(Role, id)
    if role.role_name in ['Administrator', 'HR Manager', 'Employee']:
        flash(f"Core system role '{role.role_name}' is protected and cannot be deleted.", 'danger')
        return redirect(url_for('admin.list_roles'))

    if role.users:
        flash(f"Cannot delete role '{role.role_name}' because {len(role.users)} user(s) are actively assigned to it. Please reassign them first.", 'warning')
        return redirect(url_for('admin.list_roles'))

    role_name = role.role_name
    db.session.delete(role)
    db.session.commit()
    log_audit('DELETE', 'Role', id, f"Deleted custom role '{role_name}'")
    flash(f"Custom role '{role_name}' has been successfully removed.", 'info')
    return redirect(url_for('admin.list_roles'))


@admin_bp.route('/users/<int:id>/change-role', methods=['POST'])
@login_required
@role_required('Administrator')
def change_user_role(id):
    """Reassigns an existing system user to a different RBAC role."""
    user = db.get_or_404(User, id)
    new_role_id = request.form.get('role_id')
    if not new_role_id or not new_role_id.isdigit():
        flash("Invalid role selected.", 'danger')
        return redirect(url_for('admin.list_roles'))

    role = db.get_or_404(Role, int(new_role_id))
    user.role_id = role.id
    db.session.commit()
    log_audit('CHANGE_ROLE', 'User', user.id, f"Changed role for user '{user.username}' to '{role.role_name}'")
    flash(f"User '{user.username}' is now assigned the role of '{role.role_name}'.", 'success')
    return redirect(url_for('admin.list_roles'))


@admin_bp.route('/users/create', methods=['POST'])
@login_required
@role_required('Administrator')
def create_user():
    """Provisions a new system login user account linked to an employee."""
    username = request.form.get('username', '').strip()
    password = request.form.get('password', '').strip()
    role_id = request.form.get('role_id')
    emp_id = request.form.get('employee_id')

    if not username or not password or not role_id:
        flash("Username, password, and role are all mandatory.", 'danger')
        return redirect(url_for('admin.list_roles'))

    if User.query.filter_by(username=username).first():
        flash(f"Username '{username}' is already in use. Please select a unique username.", 'danger')
        return redirect(url_for('admin.list_roles'))

    role = db.get_or_404(Role, int(role_id))
    employee_id_val = int(emp_id) if (emp_id and emp_id.isdigit()) else None

    new_user = User(
        username=username,
        role_id=role.id,
        employee_id=employee_id_val,
        is_active=True
    )
    new_user.set_password(password)
    db.session.add(new_user)
    db.session.commit()
    log_audit('CREATE', 'User', new_user.id, f"Created user '{new_user.username}' with role '{role.role_name}'")
    flash(f"System user account '{new_user.username}' provisioned successfully with role '{role.role_name}'!", 'success')
    return redirect(url_for('admin.list_roles'))


@admin_bp.route('/designations/add', methods=['POST'])
@login_required
@role_required('Administrator', 'HR Manager')
def add_designation():
    """Creates a new organizational Job Designation / Title linked to a department."""
    title = request.form.get('title', '').strip()
    job_code = request.form.get('job_code', '').strip().upper()
    department_id = request.form.get('department_id')
    min_salary_str = request.form.get('min_salary', '0').strip()
    max_salary_str = request.form.get('max_salary', '0').strip()
    description = request.form.get('description', '').strip()

    if not title or not job_code or not department_id:
        flash("Job Title, Job Code, and Department are required.", 'danger')
        return redirect(url_for('admin.list_roles'))

    if Designation.query.filter_by(job_code=job_code).first():
        flash(f"Job Code '{job_code}' already exists.", 'warning')
        return redirect(url_for('admin.list_roles'))

    val_min, min_val, err_min = validate_numeric(min_salary_str, "Minimum Salary", min_val=0)
    val_max, max_val, err_max = validate_numeric(max_salary_str, "Maximum Salary", min_val=0)

    desig = Designation(
        department_id=int(department_id),
        title=title,
        job_code=job_code,
        min_salary=Decimal(str(min_val or 0)),
        max_salary=Decimal(str(max_val or 0)),
        description=description,
        is_active=True
    )
    db.session.add(desig)
    db.session.commit()
    log_audit('CREATE', 'Designation', desig.id, f"Created job designation '{desig.title}' ({desig.job_code})")
    flash(f"Job designation '{desig.title}' ({desig.job_code}) created successfully!", 'success')
    return redirect(url_for('admin.list_roles'))


@admin_bp.route('/users/<int:id>/toggle-active', methods=['POST'])
@login_required
@role_required('Administrator')
def toggle_user_active(id):
    """Toggles a system user login between Active and Suspended."""
    user = db.get_or_404(User, id)
    if user.id == session.get('user_id'):
        flash("You cannot deactivate your own active administrator session.", 'warning')
        return redirect(url_for('admin.list_roles'))

    user.is_active = not user.is_active
    db.session.commit()
    state = 'Activated' if user.is_active else 'Suspended'
    log_audit('UPDATE', 'User', user.id, f"{state} login account '{user.username}'")
    flash(f"User account '{user.username}' has been {state.lower()}.", 'info')
    return redirect(url_for('admin.list_roles'))


# -------------------------------------------------------------------------
# ADMIN RECYCLE BIN (SOFT DELETE RECOVERY) & AUDIT LOGS
# -------------------------------------------------------------------------

@admin_bp.route('/recycle-bin', methods=['GET'])
@login_required
@role_required('Administrator')
def recycle_bin():
    """READ: Displays all soft-deleted module records and deactivated employees."""
    archived_items = get_archived_items()
    inactive_employees = Employee.query.filter_by(status='Inactive').order_by(Employee.id.desc()).all()
    return render_template(
        'admin/recycle_bin.html',
        archived_items=archived_items,
        inactive_employees=inactive_employees
    )


@admin_bp.route('/recycle-bin/<int:log_id>/restore', methods=['POST'])
@login_required
@role_required('Administrator')
def restore_deleted(log_id):
    """RESTORE: Reconstructs a soft-deleted record back into the live database."""
    ok, message = restore_archived_record(log_id)
    flash(message, 'success' if ok else 'danger')
    return redirect(url_for('admin.recycle_bin'))


@admin_bp.route('/recycle-bin/<int:log_id>/purge', methods=['POST'])
@login_required
@role_required('Administrator')
def purge_deleted(log_id):
    """PURGE: Permanently removes a soft-deleted record from the Recycle Bin."""
    ok, message = purge_archived_record(log_id)
    flash(message, 'info' if ok else 'danger')
    return redirect(url_for('admin.recycle_bin'))


@admin_bp.route('/audit-logs', methods=['GET'])
@login_required
@role_required('Administrator')
def audit_logs():
    """READ: Displays the immutable enterprise compliance audit trail."""
    action_filter = request.args.get('action', '').strip()
    query = AuditLog.query
    if action_filter:
        query = query.filter(AuditLog.action == action_filter)
    logs = query.order_by(AuditLog.timestamp.desc(), AuditLog.id.desc()).limit(200).all()
    return render_template('admin/audit_logs.html', logs=logs, selected_action=action_filter)


