from flask import Blueprint, render_template, request, redirect, url_for, flash
from flask_login import login_required, current_user
from models import db, User, Group, Attendance, Subject
from datetime import datetime, date

bp = Blueprint('attendance', __name__, url_prefix='/attendance')

@bp.route('/group/<int:group_id>')
@login_required
def view_group(group_id):
    group = Group.query.get_or_404(group_id)
    
    # Проверка прав доступа
    if current_user.role == 'teacher' and group.teacher_id != current_user.id:
        flash('Нет доступа к этой группе', 'danger')
        return redirect(url_for('index'))
    
    if current_user.role == 'kurator' and group.kurator_id != current_user.id:
        flash('Нет доступа к этой группе', 'danger')
        return redirect(url_for('index'))
    
    students = User.query.filter_by(group_id=group_id, role='student').order_by(User.full_name).all()
    subjects = Subject.query.filter_by(group_id=group_id).all()
    today = date.today()
    
    # Получаем существующие записи посещаемости
    attendance_records = {}
    for student in students:
        for subject in subjects:
            record = Attendance.query.filter_by(
                student_id=student.id,
                subject_id=subject.id,
                date=today
            ).first()
            key = f"{student.id}_{subject.id}"
            attendance_records[key] = record
    
    return render_template('attendance.html', 
                         group=group, 
                         students=students,
                         subjects=subjects,
                         today=today,
                         attendance_records=attendance_records)

@bp.route('/mark', methods=['POST'])
@login_required
def mark_attendance():
    """Отметить посещаемость для нескольких студентов"""
    student_ids = request.form.getlist('student_ids')
    subject_id = request.form.get('subject_id')
    date_str = request.form.get('date')
    status = request.form.get('status')
    comment = request.form.get('comment', '')
    
    if not student_ids or not subject_id or not date_str:
        flash('Не все данные заполнены', 'danger')
        return redirect(request.referrer)
    
    attendance_date = datetime.strptime(date_str, '%Y-%m-%d').date()
    subject = Subject.query.get_or_404(subject_id)
    
    # Проверка прав
    if current_user.role == 'teacher' and subject.teacher_id != current_user.id:
        flash('Нет доступа', 'danger')
        return redirect(request.referrer)
    
    count = 0
    for student_id in student_ids:
        existing = Attendance.query.filter_by(
            student_id=student_id,
            subject_id=subject_id,
            date=attendance_date
        ).first()
        
        if existing:
            existing.status = status
            existing.comment = comment
            existing.teacher_id = current_user.id
        else:
            attendance = Attendance(
                student_id=student_id,
                subject_id=subject_id,
                date=attendance_date,
                status=status,
                comment=comment,
                teacher_id=current_user.id
            )
            db.session.add(attendance)
        count += 1
    
    db.session.commit()
    
    status_labels = {
        'present': 'присутствовали',
        'absent': 'отсутствовали',
        'excused': 'отсутствовали по уважительной причине',
        'late': 'опоздали'
    }
    
    flash(f'Отмечено {count} студентов: {status_labels.get(status, status)}', 'success')
    return redirect(request.referrer)

@bp.route('/stats/<int:group_id>')
@login_required
def stats(group_id):
    group = Group.query.get_or_404(group_id)
    
    if current_user.role == 'teacher' and group.teacher_id != current_user.id:
        flash('Нет доступа', 'danger')
        return redirect(url_for('index'))
    
    students = User.query.filter_by(group_id=group_id, role='student').order_by(User.full_name).all()
    subjects = Subject.query.filter_by(group_id=group_id).all()
    
    stats = []
    for student in students:
        student_data = {
            'student': student,
            'subjects': {},
            'total_present': 0,
            'total_absent': 0,
            'total_excused': 0,
            'total_late': 0,
            'total_lessons': 0
        }
        
        for subject in subjects:
            records = Attendance.query.filter_by(student_id=student.id, subject_id=subject.id).all()
            present = len([r for r in records if r.status == 'present'])
            absent = len([r for r in records if r.status == 'absent'])
            excused = len([r for r in records if r.status == 'excused'])
            late = len([r for r in records if r.status == 'late'])
            total = len(records)
            
            percent = round((present + excused) / total * 100, 1) if total > 0 else 0
            
            student_data['subjects'][subject.name] = {
                'present': present,
                'absent': absent,
                'excused': excused,
                'late': late,
                'total': total,
                'percent': percent
            }
            
            student_data['total_present'] += present
            student_data['total_absent'] += absent
            student_data['total_excused'] += excused
            student_data['total_late'] += late
            student_data['total_lessons'] += total
        
        total_lessons = student_data['total_lessons']
        student_data['total_percent'] = round(
            (student_data['total_present'] + student_data['total_excused']) / total_lessons * 100, 1
        ) if total_lessons > 0 else 0
        
        stats.append(student_data)
    
    return render_template('attendance_stats.html', group=group, stats=stats, subjects=subjects)

@bp.route('/history/<int:student_id>')
@login_required
def history(student_id):
    student = User.query.get_or_404(student_id)
    
    # Проверка прав доступа
    if current_user.role == 'student' and current_user.id != student_id:
        flash('Нет доступа', 'danger')
        return redirect(url_for('index'))
    
    if current_user.role == 'teacher':
        group = Group.query.get(student.group_id)
        if group and group.teacher_id != current_user.id:
            flash('Нет доступа к этому студенту', 'danger')
            return redirect(url_for('index'))
    
    records = Attendance.query.filter_by(student_id=student_id).order_by(Attendance.date.desc()).all()
    
    return render_template('attendance_history.html', student=student, records=records)

@bp.route('/subject/<int:subject_id>')
@login_required
def subject_attendance(subject_id):
    """Посещаемость по конкретному предмету"""
    subject = Subject.query.get_or_404(subject_id)
    group = Group.query.get(subject.group_id)
    
    if current_user.role == 'teacher' and subject.teacher_id != current_user.id:
        flash('Нет доступа', 'danger')
        return redirect(url_for('index'))
    
    students = User.query.filter_by(group_id=group.id, role='student').order_by(User.full_name).all()
    
    # Получаем все даты, когда были занятия
    dates = db.session.query(Attendance.date).filter_by(subject_id=subject_id).distinct().order_by(Attendance.date).all()
    dates = [d[0] for d in dates]
    
    # Собираем данные по студентам
    students_data = []
    for student in students:
        records = Attendance.query.filter_by(student_id=student.id, subject_id=subject_id).all()
        records_by_date = {r.date: r for r in records}
        
        present_count = len([r for r in records if r.status == 'present'])
        absent_count = len([r for r in records if r.status == 'absent'])
        excused_count = len([r for r in records if r.status == 'excused'])
        late_count = len([r for r in records if r.status == 'late'])
        total = len(records)
        percent = round((present_count + excused_count) / total * 100, 1) if total > 0 else 0
        
        students_data.append({
            'student': student,
            'records_by_date': records_by_date,
            'present_count': present_count,
            'absent_count': absent_count,
            'excused_count': excused_count,
            'late_count': late_count,
            'total': total,
            'percent': percent
        })
    
    return render_template('subject_attendance.html', 
                         subject=subject, 
                         group=group,
                         students=students_data,
                         dates=dates)