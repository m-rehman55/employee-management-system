"""
utils/soft_delete.py - Enterprise Soft-Delete Archive & Recycle Bin Engine.
Captures full JSON snapshots into AuditLog on deletion so Administrators can
inspect, restore, or permanently purge deleted records without breaking relational constraints.
"""
import json
from datetime import date, datetime
from decimal import Decimal
from flask import session, request
from extensions import db
from models.auth import AuditLog
from models.department import Department
from models.employee import Employee
from models.leave import LeaveRequest, LeaveType
from models.attendance import AttendanceRecord, WorkShift
from models.payroll import PayrollRecord, PayrollPeriod, PayrollItemDetail


def _serialize_value(val):
    if val is None:
        return None
    if isinstance(val, datetime):
        return {'__type__': 'datetime', 'val': val.isoformat()}
    if isinstance(val, date):
        return {'__type__': 'date', 'val': val.isoformat()}
    if isinstance(val, Decimal):
        return {'__type__': 'decimal', 'val': str(val)}
    return val


def _deserialize_value(val):
    if isinstance(val, dict) and '__type__' in val:
        t = val['__type__']
        raw = val['val']
        if t == 'datetime':
            return datetime.fromisoformat(raw)
        if t == 'date':
            return date.fromisoformat(raw)
        if t == 'decimal':
            return Decimal(raw)
    return val


def serialize_model_instance(obj):
    """Serializes all SQLAlchemy column attributes of a model instance."""
    data = {}
    for col in obj.__table__.columns:
        data[col.name] = _serialize_value(getattr(obj, col.name))
    return data


def archive_record(target_model, obj, summary, extra=None):
    """Stores a recoverable soft-delete snapshot in AuditLog before row removal."""
    payload = {
        'summary': summary,
        'data': serialize_model_instance(obj),
    }
    if extra:
        payload['extra'] = extra

    entry = AuditLog(
        user_id=session.get('user_id'),
        action='SOFT_DELETE',
        target_model=target_model,
        record_id=obj.id,
        details=json.dumps(payload),
        ip_address=request.remote_addr if request else '127.0.0.1'
    )
    db.session.add(entry)
    return entry


def get_archived_items():
    """Returns all active soft-deleted items awaiting restore or permanent purge."""
    logs = AuditLog.query.filter_by(action='SOFT_DELETE').order_by(AuditLog.timestamp.desc()).all()
    items = []
    for log in logs:
        try:
            payload = json.loads(log.details) if log.details else {}
        except Exception:
            payload = {'summary': log.details or 'Archived record', 'data': {}}
        items.append({
            'log_id': log.id,
            'target_model': log.target_model,
            'record_id': log.record_id,
            'summary': payload.get('summary', f'{log.target_model} #{log.record_id}'),
            'data': payload.get('data', {}),
            'timestamp': log.timestamp,
            'deleted_by': log.user.username if log.user else 'System',
        })
    return items


def restore_archived_record(log_id):
    """Restores a soft-deleted record from its JSON snapshot back into the live database."""
    log = db.session.get(AuditLog, log_id)
    if not log or log.action != 'SOFT_DELETE':
        return False, "Archived record was not found or has already been restored."

    try:
        payload = json.loads(log.details)
    except Exception:
        return False, "Archived snapshot payload is corrupted."

    raw_data = {k: _deserialize_value(v) for k, v in payload.get('data', {}).items()}
    model_name = log.target_model

    model_map = {
        'Department': Department,
        'LeaveRequest': LeaveRequest,
        'AttendanceRecord': AttendanceRecord,
        'PayrollRecord': PayrollRecord,
    }
    model_cls = model_map.get(model_name)
    if not model_cls:
        return False, f"Restore is not supported for '{model_name}'."

    # Validate parent foreign keys & uniqueness constraints before restoring
    if model_name == 'Department':
        if Department.query.filter_by(code=raw_data.get('code')).first():
            return False, f"Cannot restore: Department code '{raw_data.get('code')}' already exists."
        if raw_data.get('manager_id') and not db.session.get(Employee, raw_data['manager_id']):
            raw_data['manager_id'] = None

    elif model_name == 'LeaveRequest':
        if not db.session.get(Employee, raw_data.get('employee_id')):
            return False, "Cannot restore: Linked employee no longer exists."
        if not db.session.get(LeaveType, raw_data.get('leave_type_id')):
            return False, "Cannot restore: Linked leave type no longer exists."

    elif model_name == 'AttendanceRecord':
        if not db.session.get(Employee, raw_data.get('employee_id')):
            return False, "Cannot restore: Linked employee no longer exists."
        if raw_data.get('shift_id') and not db.session.get(WorkShift, raw_data['shift_id']):
            raw_data['shift_id'] = None
        dup = AttendanceRecord.query.filter_by(
            employee_id=raw_data.get('employee_id'),
            work_date=raw_data.get('work_date')
        ).first()
        if dup:
            return False, f"Cannot restore: An attendance record already exists for {raw_data.get('work_date')}."

    elif model_name == 'PayrollRecord':
        if not db.session.get(Employee, raw_data.get('employee_id')):
            return False, "Cannot restore: Linked employee no longer exists."
        if not db.session.get(PayrollPeriod, raw_data.get('payroll_period_id')):
            return False, "Cannot restore: Linked payroll period no longer exists."
        dup = PayrollRecord.query.filter_by(
            employee_id=raw_data.get('employee_id'),
            payroll_period_id=raw_data.get('payroll_period_id')
        ).first()
        if dup:
            return False, "Cannot restore: A payslip already exists for this employee in that payroll period."

    # Preserve original ID if unused; otherwise let SQLite assign a new ID
    orig_id = raw_data.get('id')
    if orig_id and db.session.get(model_cls, orig_id) is not None:
        raw_data.pop('id', None)

    valid_cols = {c.name for c in model_cls.__table__.columns}
    filtered = {k: v for k, v in raw_data.items() if k in valid_cols}

    restored_obj = model_cls(**filtered)
    db.session.add(restored_obj)
    db.session.flush()

    # Restore itemized payslip line items if available
    if model_name == 'PayrollRecord':
        extra_items = payload.get('extra', {}).get('items', [])
        if extra_items:
            for item in extra_items:
                db.session.add(PayrollItemDetail(
                    payroll_record_id=restored_obj.id,
                    component_name=item.get('component_name', 'Component'),
                    item_type=item.get('item_type', 'Earning'),
                    amount=Decimal(str(item.get('amount', '0')))
                ))
        else:
            db.session.add(PayrollItemDetail(payroll_record_id=restored_obj.id, component_name='Basic Salary', item_type='Earning', amount=restored_obj.basic_salary))
            if (restored_obj.total_allowances or Decimal(0)) > 0:
                db.session.add(PayrollItemDetail(payroll_record_id=restored_obj.id, component_name='Allowances', item_type='Earning', amount=restored_obj.total_allowances))
            if (restored_obj.total_deductions or Decimal(0)) > 0:
                db.session.add(PayrollItemDetail(payroll_record_id=restored_obj.id, component_name='Statutory Deductions', item_type='Deduction', amount=restored_obj.total_deductions))

    log.action = 'RESTORED'
    db.session.add(AuditLog(
        user_id=session.get('user_id'),
        action='RESTORE',
        target_model=model_name,
        record_id=restored_obj.id,
        details=f"Restored {payload.get('summary', model_name)} from Recycle Bin",
        ip_address=request.remote_addr if request else '127.0.0.1'
    ))
    db.session.commit()
    return True, f"Restored {payload.get('summary', model_name)} successfully!"


def purge_archived_record(log_id):
    """Permanently purges an archived soft-deleted record from the Recycle Bin."""
    log = db.session.get(AuditLog, log_id)
    if not log or log.action != 'SOFT_DELETE':
        return False, "Archived item not found."
    try:
        payload = json.loads(log.details) if log.details else {}
        summary = payload.get('summary', f"{log.target_model} #{log.record_id}")
    except Exception:
        summary = f"{log.target_model} #{log.record_id}"

    log.action = 'PURGED'
    log.details = f"Permanently purged from Recycle Bin: {summary}"
    db.session.commit()
    return True, f"Permanently purged '{summary}' from Recycle Bin."
