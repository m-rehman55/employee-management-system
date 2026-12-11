"""
routes/payroll_routes.py - Payroll Management Blueprint.
Provides full CRUD operations, automated salary calculations, payslip generation, and PRG pattern.
"""
from datetime import datetime, date
from decimal import Decimal
from flask import Blueprint, render_template, request, redirect, url_for, flash, abort, session
from extensions import db
from models.payroll import PayrollRecord, PayrollPeriod, PayrollItemDetail, EmployeeSalaryAssignment
from models.employee import Employee
from utils.decorators import login_required, role_required
from utils.validators import validate_numeric, validate_date
from utils.audit import log_audit
from utils.soft_delete import archive_record

payroll_bp = Blueprint('payroll', __name__, url_prefix='/payroll')

@payroll_bp.route('/', methods=['GET'])
@login_required
def list_payroll():
    """READ: Displays generated payslips with period and status filtering."""
    period_id = request.args.get('period_id', '')
    status_filter = request.args.get('status', '').strip()

    query = PayrollRecord.query
    if session.get('role_name') == 'Employee':
        query = query.filter(PayrollRecord.employee_id == session.get('employee_id', -1))

    if period_id and period_id.isdigit():
        query = query.filter(PayrollRecord.payroll_period_id == int(period_id))
    if status_filter:
        query = query.filter(PayrollRecord.payment_status == status_filter)

    records = query.order_by(PayrollRecord.id.desc()).all()
    periods = PayrollPeriod.query.order_by(PayrollPeriod.id.desc()).all()

    # Calculate live summary statistics for active view
    total_disbursed = sum(r.net_salary for r in records if r.payment_status == 'Paid')
    total_unpaid = sum(r.net_salary for r in records if r.payment_status in {'Unpaid', 'Pending'})
    paid_count = sum(1 for r in records if r.payment_status == 'Paid')
    unpaid_count = sum(1 for r in records if r.payment_status in {'Unpaid', 'Pending'})

    return render_template(
        'payroll/list.html',
        records=records,
        periods=periods,
        selected_period_id=period_id,
        selected_status=status_filter,
        total_disbursed=total_disbursed,
        total_unpaid=total_unpaid,
        paid_count=paid_count,
        unpaid_count=unpaid_count
    )


@payroll_bp.route('/period/create', methods=['POST'])
@login_required
@role_required('Administrator', 'HR Manager')
def create_period():
    """CREATE: Adds a new monthly payroll wage cycle (e.g. November 2026)."""
    period_name = request.form.get('period_name', '').strip()
    month_str = request.form.get('period_month', '').strip()
    year_str = request.form.get('period_year', '').strip()
    start_date_str = request.form.get('start_date', '').strip()
    end_date_str = request.form.get('end_date', '').strip()

    errors = []
    if not period_name:
        errors.append("Period name is required (e.g. November 2026 Payroll Cycle).")
    if not month_str.isdigit() or not (1 <= int(month_str) <= 12):
        errors.append("Valid month (1-12) is required.")
    if not year_str.isdigit() or int(year_str) < 2020:
        errors.append("Valid year (e.g. 2026) is required.")

    valid_sdate, sdate, sdate_err = validate_date(start_date_str, "Start Date")
    if not valid_sdate:
        errors.append(sdate_err)

    valid_edate, edate, edate_err = validate_date(end_date_str, "End Date")
    if not valid_edate:
        errors.append(edate_err)

    if errors:
        for err in errors:
            flash(err, 'danger')
        return redirect(url_for('payroll.list_payroll'))

    new_period = PayrollPeriod(
        period_name=period_name,
        period_month=int(month_str),
        period_year=int(year_str),
        start_date=sdate,
        end_date=edate,
        status='Draft'
    )
    db.session.add(new_period)
    db.session.commit()
    log_audit('CREATE', 'PayrollPeriod', new_period.id, f"Created payroll cycle: {period_name}")
    flash(f"Payroll cycle '{period_name}' created successfully!", 'success')
    return redirect(url_for('payroll.list_payroll', period_id=new_period.id))


@payroll_bp.route('/run-batch', methods=['POST'])
@login_required
@role_required('Administrator', 'HR Manager')
def run_batch():
    """AUTOMATION: Generates monthly payslips for all active employees for the selected period."""
    period_id = request.form.get('payroll_period_id', '').strip()
    if not period_id.isdigit():
        flash("Please select a valid payroll period for batch processing.", 'danger')
        return redirect(url_for('payroll.list_payroll'))

    period = db.session.get(PayrollPeriod, int(period_id))
    if not period:
        flash("Selected payroll period was not found.", 'danger')
        return redirect(url_for('payroll.list_payroll'))

    active_employees = Employee.query.filter_by(status='Active').all()
    created_count = 0

    for emp in active_employees:
        # Check if payslip already exists for this employee in this period
        existing = PayrollRecord.query.filter_by(employee_id=emp.id, payroll_period_id=period.id).first()
        if existing:
            continue

        # Use employee salary assignment or corporate default package
        asgn = emp.salary_assignment
        if asgn:
            basic = asgn.basic_salary or Decimal('60000.00')
            allowances = (asgn.house_rent_allowance or Decimal(0)) + (asgn.conveyance_allowance or Decimal(0)) + (asgn.medical_allowance or Decimal(0))
        else:
            basic = Decimal('65000.00')
            allowances = Decimal('20000.00')

        gross = basic + allowances
        tax = gross * Decimal('0.05')
        pf = basic * Decimal('0.08')
        total_ded = tax + pf
        net = gross - total_ded

        pr = PayrollRecord(
            employee_id=emp.id,
            payroll_period_id=period.id,
            basic_salary=basic,
            total_allowances=allowances,
            gross_salary=gross,
            total_deductions=total_ded,
            net_salary=net,
            payment_status='Pending',
            payment_method='Bank Transfer'
        )
        db.session.add(pr)
        db.session.flush()

        # Payslip Item Details
        db.session.add(PayrollItemDetail(payroll_record_id=pr.id, component_name='Basic Salary', item_type='Earning', amount=basic))
        if allowances > 0:
            db.session.add(PayrollItemDetail(payroll_record_id=pr.id, component_name='Standard Allowances (HRA/Medical/Conveyance)', item_type='Earning', amount=allowances))
        if total_ded > 0:
            db.session.add(PayrollItemDetail(payroll_record_id=pr.id, component_name='Statutory Deductions (Tax & PF)', item_type='Deduction', amount=total_ded))

        created_count += 1

    period.status = 'Completed'
    period.processed_date = datetime.now()
    db.session.commit()

    log_audit('BATCH_PROCESS', 'PayrollPeriod', period.id, f"Batch generated {created_count} payslips for {period.period_name}")
    if created_count > 0:
        flash(f"Successfully processed payroll! {created_count} new payslip(s) generated for '{period.period_name}'.", 'success')
    else:
        flash(f"All active employees already have issued payslips for '{period.period_name}'.", 'info')

    return redirect(url_for('payroll.list_payroll', period_id=period.id))


@payroll_bp.route('/<int:id>/toggle-status', methods=['POST'])
@login_required
@role_required('Administrator', 'HR Manager')
def toggle_status(id):
    """QUICK ACTION: 1-Click toggle payment status between Paid and Unpaid."""
    record = db.get_or_404(PayrollRecord, id)
    if record.payment_status == 'Paid':
        record.payment_status = 'Unpaid'
        record.payment_date = None
        new_status = 'Unpaid'
    else:
        record.payment_status = 'Paid'
        record.payment_date = date.today()
        new_status = 'Paid'

    db.session.commit()
    log_audit('UPDATE_STATUS', 'PayrollRecord', record.id, f"Changed status of payslip #{record.id} to {new_status}")
    flash(f"Payslip #{record.id} for {record.employee.full_name} marked as {new_status}!", 'success')
    return redirect(request.referrer or url_for('payroll.list_payroll'))


@payroll_bp.route('/<int:id>', methods=['GET'])
@login_required
def detail(id):
    """READ: Renders the printable official payslip with itemized line items."""
    record = db.get_or_404(PayrollRecord, id)
    if session.get('role_name') == 'Employee' and record.employee_id != session.get('employee_id'):
        abort(403)
    return render_template('payroll/detail.html', record=record)


@payroll_bp.route('/add', methods=['GET', 'POST'])
@login_required
@role_required('Administrator', 'HR Manager')
def add():
    """CREATE: Generates a new payroll record / payslip with server-side validation."""
    employees = Employee.query.filter_by(status='Active').all()
    periods = PayrollPeriod.query.order_by(PayrollPeriod.id.desc()).all()

    if request.method == 'POST':
        emp_id = request.form.get('employee_id')
        period_id = request.form.get('payroll_period_id')
        basic_str = request.form.get('basic_salary', '0').strip()
        allowances_str = request.form.get('total_allowances', '0').strip()
        deductions_str = request.form.get('total_deductions', '0').strip()
        payment_status = request.form.get('payment_status', 'Unpaid').strip()
        payment_method = request.form.get('payment_method', 'Bank Transfer').strip()
        payment_date_str = request.form.get('payment_date', '').strip()

        errors = []
        employee = db.session.get(Employee, int(emp_id)) if (emp_id and emp_id.isdigit()) else None
        if not employee:
            errors.append("A valid employee must be selected.")

        period = db.session.get(PayrollPeriod, int(period_id)) if (period_id and period_id.isdigit()) else None
        if not period:
            errors.append("A valid payroll cycle period must be selected.")

        if employee and period:
            # Check duplicate payslip in this period
            existing = PayrollRecord.query.filter_by(employee_id=employee.id, payroll_period_id=period.id).first()
            if existing:
                errors.append(f"A payslip for {employee.full_name} has already been issued for {period.period_name}.")

        valid_basic, basic_val, basic_err = validate_numeric(basic_str, "Basic Salary", min_val=0)
        if not valid_basic:
            errors.append(basic_err)

        valid_allow, allow_val, allow_err = validate_numeric(allowances_str, "Total Allowances", min_val=0)
        if not valid_allow:
            errors.append(allow_err)

        valid_ded, ded_val, ded_err = validate_numeric(deductions_str, "Total Deductions", min_val=0)
        if not valid_ded:
            errors.append(ded_err)

        pay_dt = None
        if payment_date_str:
            valid_pdate, pay_dt, pdate_err = validate_date(payment_date_str, "Payment Date")
            if not valid_pdate:
                errors.append(pdate_err)

        if errors:
            for error in errors:
                flash(error, 'danger')
            return render_template(
                'payroll/form.html',
                action='Add',
                record=None,
                form_data=request.form,
                employees=employees,
                periods=periods
            )

        basic_dec = Decimal(str(basic_val))
        allow_dec = Decimal(str(allow_val))
        ded_dec = Decimal(str(ded_val))
        gross_dec = basic_dec + allow_dec
        net_dec = max(Decimal(0), gross_dec - ded_dec)

        new_record = PayrollRecord(
            employee_id=employee.id,
            payroll_period_id=period.id,
            basic_salary=basic_dec,
            total_allowances=allow_dec,
            gross_salary=gross_dec,
            total_deductions=ded_dec,
            net_salary=net_dec,
            payment_status=payment_status,
            payment_date=pay_dt if payment_status == 'Paid' else None,
            payment_method=payment_method
        )
        db.session.add(new_record)
        db.session.flush()

        # Create basic item details breakdown
        db.session.add(PayrollItemDetail(payroll_record_id=new_record.id, component_name='Basic Salary', item_type='Earning', amount=basic_dec))
        if allow_dec > 0:
            db.session.add(PayrollItemDetail(payroll_record_id=new_record.id, component_name='Allowances', item_type='Earning', amount=allow_dec))
        if ded_dec > 0:
            db.session.add(PayrollItemDetail(payroll_record_id=new_record.id, component_name='Statutory Deductions', item_type='Deduction', amount=ded_dec))

        db.session.commit()
        log_audit('CREATE', 'PayrollRecord', new_record.id, f"Generated payslip for {employee.full_name} ({period.period_name}): Net {net_dec}")

        flash(f"Payslip for {employee.full_name} for {period.period_name} was generated successfully!", 'success')
        return redirect(url_for('payroll.detail', id=new_record.id))

    return render_template(
        'payroll/form.html',
        action='Add',
        record=None,
        form_data={'payment_date': date.today().strftime('%Y-%m-%d')},
        employees=employees,
        periods=periods
    )


@payroll_bp.route('/<int:id>/edit', methods=['GET', 'POST'])
@login_required
@role_required('Administrator', 'HR Manager')
def edit(id):
    """UPDATE: Modifies compensation components and payment status."""
    record = db.get_or_404(PayrollRecord, id)
    employees = Employee.query.filter_by(status='Active').all()
    periods = PayrollPeriod.query.order_by(PayrollPeriod.id.desc()).all()

    if request.method == 'POST':
        basic_str = request.form.get('basic_salary', '0').strip()
        allowances_str = request.form.get('total_allowances', '0').strip()
        deductions_str = request.form.get('total_deductions', '0').strip()
        payment_status = request.form.get('payment_status', record.payment_status).strip()
        payment_method = request.form.get('payment_method', record.payment_method).strip()
        payment_date_str = request.form.get('payment_date', '').strip()

        errors = []
        valid_basic, basic_val, basic_err = validate_numeric(basic_str, "Basic Salary", min_val=0)
        if not valid_basic:
            errors.append(basic_err)

        valid_allow, allow_val, allow_err = validate_numeric(allowances_str, "Total Allowances", min_val=0)
        if not valid_allow:
            errors.append(allow_err)

        valid_ded, ded_val, ded_err = validate_numeric(deductions_str, "Total Deductions", min_val=0)
        if not valid_ded:
            errors.append(ded_err)

        pay_dt = None
        if payment_date_str:
            valid_pdate, pay_dt, pdate_err = validate_date(payment_date_str, "Payment Date")
            if not valid_pdate:
                errors.append(pdate_err)

        if errors:
            for error in errors:
                flash(error, 'danger')
            return render_template(
                'payroll/form.html',
                action='Edit',
                record=record,
                form_data=request.form,
                employees=employees,
                periods=periods
            )

        basic_dec = Decimal(str(basic_val))
        allow_dec = Decimal(str(allow_val))
        ded_dec = Decimal(str(ded_val))
        gross_dec = basic_dec + allow_dec
        net_dec = max(Decimal(0), gross_dec - ded_dec)

        record.basic_salary = basic_dec
        record.total_allowances = allow_dec
        record.gross_salary = gross_dec
        record.total_deductions = ded_dec
        record.net_salary = net_dec
        record.payment_status = payment_status
        record.payment_method = payment_method
        if payment_status == 'Paid':
            record.payment_date = pay_dt or date.today()
        else:
            record.payment_date = None

        # Sync primary line items so invoice breakdown remains accurate
        PayrollItemDetail.query.filter_by(payroll_record_id=record.id).delete()
        db.session.add(PayrollItemDetail(payroll_record_id=record.id, component_name='Basic Salary', item_type='Earning', amount=basic_dec))
        if allow_dec > 0:
            db.session.add(PayrollItemDetail(payroll_record_id=record.id, component_name='Allowances (HRA/Medical/Conveyance)', item_type='Earning', amount=allow_dec))
        if ded_dec > 0:
            db.session.add(PayrollItemDetail(payroll_record_id=record.id, component_name='Statutory Deductions', item_type='Deduction', amount=ded_dec))

        db.session.commit()
        log_audit('UPDATE', 'PayrollRecord', record.id, f"Updated payslip #{record.id} for {record.employee.full_name}")

        flash(f"Payslip #{record.id} updated successfully!", 'success')
        return redirect(url_for('payroll.detail', id=record.id))

    return render_template(
        'payroll/form.html',
        action='Edit',
        record=record,
        form_data={},
        employees=employees,
        periods=periods
    )


@payroll_bp.route('/<int:id>/add-item', methods=['POST'])
@login_required
@role_required('Administrator', 'HR Manager')
def add_item(id):
    """INVOICING: Adds a custom Earning (Bonus/Reimbursement) or Deduction line item to a payslip."""
    record = db.get_or_404(PayrollRecord, id)
    component_name = request.form.get('component_name', '').strip()
    item_type = request.form.get('item_type', 'Earning').strip()
    amount_str = request.form.get('amount', '0').strip()

    if not component_name:
        flash("Line item description is required.", 'danger')
        return redirect(url_for('payroll.detail', id=id))

    if item_type not in {'Earning', 'Deduction'}:
        item_type = 'Earning'

    valid_amt, amt_val, amt_err = validate_numeric(amount_str, "Amount", min_val=1)
    if not valid_amt:
        flash(amt_err, 'danger')
        return redirect(url_for('payroll.detail', id=id))

    amt_dec = Decimal(str(amt_val))
    db.session.add(PayrollItemDetail(
        payroll_record_id=record.id,
        component_name=component_name,
        item_type=item_type,
        amount=amt_dec
    ))

    if item_type == 'Earning':
        record.total_allowances = (record.total_allowances or Decimal(0)) + amt_dec
    else:
        record.total_deductions = (record.total_deductions or Decimal(0)) + amt_dec

    record.gross_salary = (record.basic_salary or Decimal(0)) + (record.total_allowances or Decimal(0))
    record.net_salary = max(Decimal(0), record.gross_salary - (record.total_deductions or Decimal(0)))
    db.session.commit()

    log_audit('ADD_INVOICE_ITEM', 'PayrollRecord', record.id, f"Added {item_type} '{component_name}' (Rs. {amt_dec}) to payslip #{record.id}")
    flash(f"Added {item_type.lower()} '{component_name}' (Rs. {amt_dec:,.2f}) to Payslip #{record.id}.", 'success')
    return redirect(url_for('payroll.detail', id=id))


@payroll_bp.route('/<int:id>/delete', methods=['POST'])
@login_required
@role_required('Administrator', 'HR Manager')
def delete(id):
    """DELETE: Soft-deletes a payslip record into the Admin Recycle Bin."""
    record = db.get_or_404(PayrollRecord, id)
    emp_name = record.employee.full_name if record.employee else 'Unknown'
    period_name = record.period.period_name if record.period else 'Period'

    items_snapshot = [
        {'component_name': it.component_name, 'item_type': it.item_type, 'amount': str(it.amount)}
        for it in record.items
    ]
    archive_record(
        'PayrollRecord',
        record,
        f"Payslip #{id} — {emp_name} ({period_name}, Net Rs. {record.net_salary:,.0f})",
        extra={'items': items_snapshot}
    )

    db.session.delete(record)
    db.session.commit()

    log_audit('DELETE', 'PayrollRecord', id, f"Soft-deleted payslip #{id} for {emp_name} ({period_name})")
    flash(f"Payslip #{id} for {emp_name} was moved to the Recycle Bin.", 'info')
    return redirect(url_for('payroll.list_payroll'))

