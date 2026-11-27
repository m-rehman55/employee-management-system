"""
routes/employee_routes.py - Employee Management Blueprint.
Provides full CRUD operations, server-side validation, relational updates, and PRG pattern.
"""
from datetime import datetime, date
from decimal import Decimal
from flask import Blueprint, render_template, request, redirect, url_for, flash, abort, session
from extensions import db
from models.employee import (
    Employee, EmployeeProfile, EmployeeEmergencyContact, EmployeeEducation,
    EmployeeExperience, EmployeeBankDetail, EmployeeSkill, EmployeeNote, EmployeeAssetAssignment
)
from models.department import Department, Designation
from utils.decorators import login_required, role_required
from utils.validators import validate_email, validate_date
from utils.audit import log_audit

employee_bp = Blueprint('employees', __name__, url_prefix='/employees')

@employee_bp.route('/', methods=['GET'])
@login_required
def list_employees():
    """READ: Lists all employees with search and department filtering."""
    search = request.args.get('search', '').strip()
    dept_id = request.args.get('dept_id', '')

    query = Employee.query
    if session.get('role_name') == 'Employee':
        query = query.filter(Employee.id == session.get('employee_id', -1))

    if search:
        query = query.filter(
            (Employee.first_name.ilike(f'%{search}%')) |
            (Employee.last_name.ilike(f'%{search}%')) |
            (Employee.employee_code.ilike(f'%{search}%')) |
            (Employee.email.ilike(f'%{search}%'))
        )
    if dept_id and dept_id.isdigit():
        query = query.filter(Employee.department_id == int(dept_id))

    employees = query.order_by(Employee.id.desc()).all()
    departments = Department.query.order_by(Department.name).all()

    return render_template(
        'employees/list.html',
        employees=employees,
        departments=departments,
        search=search,
        selected_dept_id=dept_id
    )


@employee_bp.route('/<int:id>', methods=['GET'])
@login_required
def detail(id):
    """READ: Displays comprehensive employee profile and relational records."""
    employee = db.get_or_404(Employee, id)
    if session.get('role_name') == 'Employee' and employee.id != session.get('employee_id'):
        abort(403)
    return render_template('employees/detail.html', employee=employee)


@employee_bp.route('/add', methods=['GET', 'POST'])
@login_required
@role_required('Administrator', 'HR Manager')
def add():
    """CREATE: Adds a new employee with server-side validation."""
    departments = Department.query.filter_by(is_active=True).all()
    designations = Designation.query.filter_by(is_active=True).all()

    if request.method == 'POST':
        # Form field extraction
        employee_code = request.form.get('employee_code', '').strip().upper()
        first_name = request.form.get('first_name', '').strip()
        last_name = request.form.get('last_name', '').strip()
        email = request.form.get('email', '').strip().lower()
        phone = request.form.get('phone', '').strip()
        dob_str = request.form.get('date_of_birth', '').strip()
        gender = request.form.get('gender', '').strip()
        hire_date_str = request.form.get('hire_date', '').strip()
        dept_id = request.form.get('department_id')
        desig_id = request.form.get('designation_id')
        employment_type = request.form.get('employment_type', 'Full-Time').strip()
        status = request.form.get('status', 'Active').strip()

        # Extended profile fields
        national_id = request.form.get('national_id', '').strip()
        blood_group = request.form.get('blood_group', '').strip()
        current_address = request.form.get('current_address', '').strip()
        bank_name = request.form.get('bank_name', '').strip()
        account_number = request.form.get('account_number', '').strip()

        # Server-side validations
        errors = []
        if not employee_code:
            errors.append("Employee Code is required.")
        elif Employee.query.filter_by(employee_code=employee_code).first():
            errors.append(f"Employee Code '{employee_code}' already exists.")

        if not first_name or not last_name:
            errors.append("Both First Name and Last Name are required.")

        valid_email, email_err = validate_email(email)
        if not valid_email:
            errors.append(email_err)
        elif Employee.query.filter_by(email=email).first():
            errors.append(f"Email '{email}' is already registered to another employee.")

        if not phone:
            errors.append("Phone number is required.")

        valid_dob, dob, dob_err = validate_date(dob_str, "Date of Birth")
        if not valid_dob:
            errors.append(dob_err)

        valid_hire, hire_date, hire_err = validate_date(hire_date_str, "Hire Date")
        if not valid_hire:
            errors.append(hire_err)

        if not gender:
            errors.append("Gender selection is required.")

        # Foreign Key validation
        department = db.session.get(Department, int(dept_id)) if (dept_id and dept_id.isdigit()) else None
        designation = db.session.get(Designation, int(desig_id)) if (desig_id and desig_id.isdigit()) else None

        if errors:
            for error in errors:
                flash(error, 'danger')
            return render_template(
                'employees/form.html',
                action='Add',
                employee=None,
                form_data=request.form,
                departments=departments,
                designations=designations
            )

        # Database Insertion
        new_emp = Employee(
            employee_code=employee_code,
            first_name=first_name,
            last_name=last_name,
            email=email,
            phone=phone,
            date_of_birth=dob,
            gender=gender,
            hire_date=hire_date,
            department_id=department.id if department else None,
            designation_id=designation.id if designation else None,
            employment_type=employment_type,
            status=status
        )
        db.session.add(new_emp)
        db.session.flush()

        # Create Profile
        new_profile = EmployeeProfile(
            employee_id=new_emp.id,
            national_id=national_id,
            blood_group=blood_group,
            current_address=current_address
        )
        db.session.add(new_profile)

        # Create Bank Detail if entered
        if bank_name and account_number:
            new_bank = EmployeeBankDetail(
                employee_id=new_emp.id,
                bank_name=bank_name,
                branch_name='Main Branch',
                account_number=account_number,
                account_holder_name=new_emp.full_name,
                is_primary=True
            )
            db.session.add(new_bank)

        db.session.commit()
        log_audit('CREATE', 'Employee', new_emp.id, f"Created employee {new_emp.employee_code} ({new_emp.full_name})")

        flash(f"Employee {new_emp.full_name} ({new_emp.employee_code}) was successfully created!", 'success')
        return redirect(url_for('employees.detail', id=new_emp.id))

    return render_template(
        'employees/form.html',
        action='Add',
        employee=None,
        form_data={},
        departments=departments,
        designations=designations
    )


@employee_bp.route('/<int:id>/edit', methods=['GET', 'POST'])
@login_required
@role_required('Administrator', 'HR Manager')
def edit(id):
    """UPDATE: Edits existing employee record."""
    employee = db.get_or_404(Employee, id)
    departments = Department.query.filter_by(is_active=True).all()
    designations = Designation.query.filter_by(is_active=True).all()

    if request.method == 'POST':
        first_name = request.form.get('first_name', '').strip()
        last_name = request.form.get('last_name', '').strip()
        email = request.form.get('email', '').strip().lower()
        phone = request.form.get('phone', '').strip()
        dob_str = request.form.get('date_of_birth', '').strip()
        gender = request.form.get('gender', '').strip()
        hire_date_str = request.form.get('hire_date', '').strip()
        dept_id = request.form.get('department_id')
        desig_id = request.form.get('designation_id')
        employment_type = request.form.get('employment_type', 'Full-Time').strip()
        status = request.form.get('status', 'Active').strip()

        # Server-side validation
        errors = []
        if not first_name or not last_name:
            errors.append("First Name and Last Name cannot be empty.")

        valid_email, email_err = validate_email(email)
        if not valid_email:
            errors.append(email_err)
        else:
            existing = Employee.query.filter_by(email=email).first()
            if existing and existing.id != employee.id:
                errors.append(f"Email '{email}' is already in use by another employee.")

        if not phone:
            errors.append("Phone number is required.")

        valid_dob, dob, dob_err = validate_date(dob_str, "Date of Birth")
        if not valid_dob:
            errors.append(dob_err)

        valid_hire, hire_date, hire_err = validate_date(hire_date_str, "Hire Date")
        if not valid_hire:
            errors.append(hire_err)

        if errors:
            for error in errors:
                flash(error, 'danger')
            return render_template(
                'employees/form.html',
                action='Edit',
                employee=employee,
                form_data=request.form,
                departments=departments,
                designations=designations
            )

        # Apply updates
        employee.first_name = first_name
        employee.last_name = last_name
        employee.email = email
        employee.phone = phone
        employee.date_of_birth = dob
        employee.gender = gender
        employee.hire_date = hire_date
        employee.department_id = int(dept_id) if (dept_id and dept_id.isdigit()) else None
        employee.designation_id = int(desig_id) if (desig_id and desig_id.isdigit()) else None
        employee.employment_type = employment_type
        employee.status = status

        # Update profile if existing
        if employee.profile:
            employee.profile.national_id = request.form.get('national_id', '').strip()
            employee.profile.blood_group = request.form.get('blood_group', '').strip()
            employee.profile.current_address = request.form.get('current_address', '').strip()

        db.session.commit()
        log_audit('UPDATE', 'Employee', employee.id, f"Updated profile for employee {employee.employee_code}")

        flash(f"Employee {employee.full_name} was updated successfully!", 'success')
        return redirect(url_for('employees.detail', id=employee.id))

    return render_template(
        'employees/form.html',
        action='Edit',
        employee=employee,
        form_data={},
        departments=departments,
        designations=designations
    )


@employee_bp.route('/<int:id>/delete', methods=['POST'])
@login_required
@role_required('Administrator', 'HR Manager')
def delete(id):
    """Deactivate an employee while preserving history and auditability."""
    employee = db.get_or_404(Employee, id)
    emp_code = employee.employee_code
    emp_name = employee.full_name

    if employee.status == 'Inactive':
        flash(f"Employee {emp_name} is already inactive.", 'info')
        return redirect(url_for('employees.list_employees'))

    employee.status = 'Inactive'
    if employee.user:
        employee.user.is_active = False

    # Clear department manager reference if this employee manages any department
    managed_depts = Department.query.filter_by(manager_id=employee.id).all()
    for d in managed_depts:
        d.manager_id = None

    db.session.commit()

    log_audit('DEACTIVATE', 'Employee', id, f"Deactivated employee {emp_code} ({emp_name}); history preserved")
    flash(f"Employee {emp_name} ({emp_code}) was deactivated. History was preserved.", 'info')
    return redirect(url_for('employees.list_employees'))


@employee_bp.route('/<int:id>/restore', methods=['POST'])
@login_required
@role_required('Administrator', 'HR Manager')
def restore(id):
    """Restore an inactive employee without recreating historical records."""
    employee = db.get_or_404(Employee, id)
    employee.status = 'Active'
    if employee.user:
        employee.user.is_active = True
    db.session.commit()
    log_audit('RESTORE', 'Employee', employee.id, f"Restored employee {employee.employee_code}")
    flash(f"Employee {employee.full_name} was restored.", 'success')
    return redirect(url_for('employees.list_employees'))


@employee_bp.route('/<int:id>/add-skill', methods=['POST'])
@login_required
@role_required('Administrator', 'HR Manager')
def add_skill(id):
    """Adds a new skill and proficiency rating to an employee."""
    employee = db.get_or_404(Employee, id)
    skill_name = request.form.get('skill_name', '').strip()
    proficiency = request.form.get('proficiency_level', 'Intermediate').strip()
    years_str = request.form.get('years_experience', '1.0').strip()
    is_certified = 'is_certified' in request.form

    if not skill_name:
        flash("Skill name is required.", 'danger')
        return redirect(url_for('employees.detail', id=id))

    try:
        years = Decimal(years_str)
    except Exception:
        years = Decimal('1.0')

    skill = EmployeeSkill(
        employee_id=id,
        skill_name=skill_name,
        proficiency_level=proficiency,
        years_experience=years,
        is_certified=is_certified
    )
    db.session.add(skill)
    db.session.commit()
    log_audit('ADD_SKILL', 'Employee', id, f"Added skill {skill_name} ({proficiency}) to {employee.full_name}")
    flash(f"Skill '{skill_name}' successfully added to {employee.full_name}!", 'success')
    return redirect(url_for('employees.detail', id=id))


@employee_bp.route('/<int:id>/add-asset', methods=['POST'])
@login_required
@role_required('Administrator', 'HR Manager')
def add_asset(id):
    """Issues and assigns a corporate hardware/equipment asset to an employee."""
    employee = db.get_or_404(Employee, id)
    asset_name = request.form.get('asset_name', '').strip()
    asset_tag = request.form.get('asset_tag', '').strip()
    serial_number = request.form.get('serial_number', '').strip()
    notes = request.form.get('condition_notes', '').strip()

    if not asset_name or not asset_tag:
        flash("Asset name and unique asset tag are required.", 'danger')
        return redirect(url_for('employees.detail', id=id))

    existing = EmployeeAssetAssignment.query.filter_by(asset_tag=asset_tag).first()
    if existing:
        flash(f"Asset tag '{asset_tag}' is already assigned to {existing.employee.full_name if existing.employee else 'another user'}.", 'danger')
        return redirect(url_for('employees.detail', id=id))

    asset = EmployeeAssetAssignment(
        employee_id=id,
        asset_name=asset_name,
        asset_tag=asset_tag,
        serial_number=serial_number or None,
        condition_notes=notes or None,
        status='Issued',
        issued_date=date.today()
    )
    db.session.add(asset)
    db.session.commit()
    log_audit('ISSUE_ASSET', 'Employee', id, f"Assigned hardware {asset_name} ({asset_tag}) to {employee.full_name}")
    flash(f"Hardware asset '{asset_name}' issued to {employee.full_name}!", 'success')
    return redirect(url_for('employees.detail', id=id))


@employee_bp.route('/<int:id>/add-education', methods=['POST'])
@login_required
@role_required('Administrator', 'HR Manager')
def add_education(id):
    """Logs academic degrees and qualifications for an employee."""
    employee = db.get_or_404(Employee, id)
    degree = request.form.get('degree_title', '').strip()
    institution = request.form.get('institution', '').strip()
    field = request.form.get('field_of_study', '').strip()
    year_str = request.form.get('graduation_year', '').strip()
    grade = request.form.get('grade_or_gpa', '').strip()

    if not degree or not institution or not field:
        flash("Degree title, institution, and field of study are required.", 'danger')
        return redirect(url_for('employees.detail', id=id))

    year = int(year_str) if year_str.isdigit() else date.today().year

    edu = EmployeeEducation(
        employee_id=id,
        degree_title=degree,
        institution=institution,
        field_of_study=field,
        graduation_year=year,
        grade_or_gpa=grade or None
    )
    db.session.add(edu)
    db.session.commit()
    log_audit('ADD_EDUCATION', 'Employee', id, f"Logged qualification {degree} for {employee.full_name}")
    flash(f"Education credential '{degree}' added to {employee.full_name}!", 'success')
    return redirect(url_for('employees.detail', id=id))


@employee_bp.route('/<int:id>/add-experience', methods=['POST'])
@login_required
@role_required('Administrator', 'HR Manager')
def add_experience(id):
    """Records prior employment and career history for an employee."""
    employee = db.get_or_404(Employee, id)
    company = request.form.get('company_name', '').strip()
    title = request.form.get('job_title', '').strip()
    start_str = request.form.get('start_date', '').strip()
    end_str = request.form.get('end_date', '').strip()
    resp = request.form.get('responsibilities', '').strip()

    if not company or not title:
        flash("Company name and job title are required.", 'danger')
        return redirect(url_for('employees.detail', id=id))

    valid_sdate, sdate, _ = validate_date(start_str, "Start Date")
    start_dt = sdate if valid_sdate else date(2020, 1, 1)

    end_dt = None
    if end_str:
        valid_edate, edate, _ = validate_date(end_str, "End Date")
        if valid_edate:
            end_dt = edate

    exp = EmployeeExperience(
        employee_id=id,
        company_name=company,
        job_title=title,
        start_date=start_dt,
        end_date=end_dt,
        responsibilities=resp or None
    )
    db.session.add(exp)
    db.session.commit()
    log_audit('ADD_EXPERIENCE', 'Employee', id, f"Logged career history at {company} for {employee.full_name}")
    flash(f"Prior experience at '{company}' recorded for {employee.full_name}!", 'success')
    return redirect(url_for('employees.detail', id=id))


@employee_bp.route('/<int:id>/add-contact', methods=['POST'])
@login_required
@role_required('Administrator', 'HR Manager')
def add_contact(id):
    """Adds an emergency contact to an employee."""
    employee = db.get_or_404(Employee, id)
    name = request.form.get('contact_name', '').strip()
    rel = request.form.get('relationship', 'Family').strip()
    phone = request.form.get('phone_number', '').strip()

    if not name or not phone:
        flash("Contact name and phone number are required.", 'danger')
        return redirect(url_for('employees.detail', id=id))

    ec = EmployeeEmergencyContact(
        employee_id=id,
        contact_name=name,
        relationship=rel,
        phone_number=phone
    )
    db.session.add(ec)
    db.session.commit()
    log_audit('ADD_CONTACT', 'Employee', id, f"Added emergency contact {name} for {employee.full_name}")
    flash(f"Emergency contact '{name}' saved!", 'success')
    return redirect(url_for('employees.detail', id=id))


@employee_bp.route('/<int:id>/add-bank', methods=['POST'])
@login_required
@role_required('Administrator', 'HR Manager')
def add_bank(id):
    """Adds or updates payroll disbursement banking details."""
    employee = db.get_or_404(Employee, id)
    bank = request.form.get('bank_name', '').strip()
    branch = request.form.get('branch_name', '').strip()
    account = request.form.get('account_number', '').strip()
    title = request.form.get('account_holder_name', employee.full_name).strip()

    if not bank or not account:
        flash("Bank name and account number / IBAN are required.", 'danger')
        return redirect(url_for('employees.detail', id=id))

    bd = EmployeeBankDetail(
        employee_id=id,
        bank_name=bank,
        branch_name=branch or 'Main Branch',
        account_number=account,
        account_holder_name=title
    )
    db.session.add(bd)
    db.session.commit()
    log_audit('ADD_BANK', 'Employee', id, f"Added bank account at {bank} for {employee.full_name}")
    flash(f"Bank details at '{bank}' saved for {employee.full_name}!", 'success')
    return redirect(url_for('employees.detail', id=id))

