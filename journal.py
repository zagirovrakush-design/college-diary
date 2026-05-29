from flask import Blueprint, render_template, request, jsonify, flash, redirect, url_for
from flask_login import login_required, current_user
from models import db, Group, Subject, Grade, User, Attendance
from datetime import datetime, date, timedelta

bp = Blueprint('journal', __name__, url_prefix='/journal')

@bp.route('/')
@login_required
def index():
    if current_user.role == 'teacher':
        groups = Group.query.filter_by(teacher_id=current_user.id).all()
    elif current_user.role in ['admin', 'zavuch', 'kurator']:
        groups = Group.query.all()
    else:
        groups = []
    
    return render_template('journal_index.html', groups=groups)

@bp.route('/get_subjects/<int:group_id>')
@login_required
def get_subjects(group_id):
    group = Group.query.get_or_404(group_id)
    
    if current_user.role == 'teacher':
        subjects = Subject.query.filter_by(group_id=group_id, teacher_id=current_user.id).all()
    else:
        subjects = Subject.query.filter_by(group_id=group_id).all()
    
    subjects_data = [{'id': s.id, 'name': s.name} for s in subjects]
    return jsonify(subjects_data)

@bp.route('/get_dates/<int:subject_id>')
@login_required
def get_dates(subject_id):
    subject = Subject.query.get_or_404(subject_id)
    
    grades = Grade.query.filter_by(subject_id=subject_id).order_by(Grade.date).all()
    dates = list(set([g.date for g in grades]))
    dates.sort()
    
    dates_data = [{'date': d.strftime('%Y-%m-%d'), 'display': d.strftime('%d.%m.%Y')} for d in dates]
    
    today = date.today()
    suggested_dates = []
    for i in range(7):
        new_date = today + timedelta(days=i)
        if new_date not in dates:
            suggested_dates.append({'date': new_date.strftime('%Y-%m-%d'), 'display': new_date.strftime('%d.%m.%Y') + ' (новая)'})
    
    response = jsonify({'existing_dates': dates_data, 'suggested_dates': suggested_dates})
    response.headers['Cache-Control'] = 'no-store, no-cache, must-revalidate'
    return response

@bp.route('/journal_data/<int:subject_id>')
@login_required
def journal_data(subject_id):
    subject = Subject.query.get_or_404(subject_id)
    group = Group.query.get_or_404(subject.group_id)
    
    if current_user.role == 'teacher' and subject.teacher_id != current_user.id:
        return jsonify({'error': 'Нет доступа'}), 403
    
    students = User.query.filter_by(group_id=group.id, role='student').order_by(User.full_name).all()
    grades = Grade.query.filter_by(subject_id=subject_id).order_by(Grade.date).all()
    
    columns = {}
    for grade in grades:
        date_str = grade.date.strftime('%Y-%m-%d')
        if date_str not in columns:
            columns[date_str] = {
                'date': date_str,
                'display_date': grade.date.strftime('%d.%m.%Y'),
                'topic': grade.topic or '',
                'grades': {}
            }
        columns[date_str]['grades'][grade.student_id] = {
            'id': grade.id,
            'value': grade.value,
            'comment': grade.comment
        }
    
    sorted_columns = sorted(columns.items(), key=lambda x: x[0])
    
    students_data = []
    for student in students:
        student_grades = Grade.query.filter_by(student_id=student.id, subject_id=subject_id).all()
        
        total = 0
        count = 0
        for g in student_grades:
            if g.value.isdigit():
                total += int(g.value)
                count += 1
        avg = round(total / count, 2) if count > 0 else 0
        
        grades_row = {}
        for grade in student_grades:
            date_str = grade.date.strftime('%Y-%m-%d')
            grades_row[date_str] = {
                'value': grade.value,
                'comment': grade.comment,
                'id': grade.id
            }
        
        students_data.append({
            'id': student.id,
            'name': student.full_name,
            'avg': avg,
            'grades': grades_row
        })
    
    response = jsonify({
        'subject_name': subject.name,
        'group_name': group.name,
        'columns': [{'date': c[0], 'display_date': c[1]['display_date'], 'topic': c[1]['topic']} for c in sorted_columns],
        'students': students_data
    })
    response.headers['Cache-Control'] = 'no-store, no-cache, must-revalidate, private'
    response.headers['Pragma'] = 'no-cache'
    response.headers['Expires'] = '0'
    return response

@bp.route('/update_grade', methods=['POST'])
@login_required
def update_grade():
    data = request.json
    student_id = data.get('student_id')
    subject_id = data.get('subject_id')
    date_str = data.get('date')
    value = data.get('value')
    comment = data.get('comment', '')
    topic = data.get('topic', '')
    
    subject = Subject.query.get_or_404(subject_id)
    
    if current_user.role == 'teacher' and subject.teacher_id != current_user.id:
        return jsonify({'error': 'Нет доступа'}), 403
    
    grade_date = datetime.strptime(date_str, '%Y-%m-%d').date()
    
    grade = Grade.query.filter_by(
        student_id=student_id,
        subject_id=subject_id,
        date=grade_date
    ).first()
    
    if value and value.strip():
        if grade:
            grade.value = value
            grade.comment = comment
            grade.topic = topic
            grade.teacher_id = current_user.id
        else:
            grade = Grade(
                student_id=student_id,
                teacher_id=current_user.id,
                subject_id=subject_id,
                value=value,
                comment=comment,
                date=grade_date,
                topic=topic
            )
            db.session.add(grade)
    else:
        if grade:
            db.session.delete(grade)
    
    db.session.commit()
    
    student_grades = Grade.query.filter_by(student_id=student_id, subject_id=subject_id).all()
    total = 0
    count = 0
    for g in student_grades:
        if g.value.isdigit():
            total += int(g.value)
            count += 1
    new_avg = round(total / count, 2) if count > 0 else 0
    
    response = jsonify({'success': True, 'new_avg': new_avg})
    response.headers['Cache-Control'] = 'no-store, no-cache, must-revalidate'
    return response

@bp.route('/add_column', methods=['POST'])
@login_required
def add_column():
    data = request.json
    subject_id = data.get('subject_id')
    date_str = data.get('date')
    topic = data.get('topic', '')
    
    subject = Subject.query.get_or_404(subject_id)
    
    if current_user.role == 'teacher' and subject.teacher_id != current_user.id:
        return jsonify({'error': 'Нет доступа'}), 403
    
    grade_date = datetime.strptime(date_str, '%Y-%m-%d').date()
    
    existing = Grade.query.filter_by(subject_id=subject_id, date=grade_date).first()
    if existing:
        return jsonify({'error': 'Столбец с этой датой уже существует'}), 400
    
    students = User.query.filter_by(group_id=subject.group_id, role='student').all()
    for student in students:
        grade = Grade(
            student_id=student.id,
            teacher_id=current_user.id,
            subject_id=subject_id,
            value='',
            date=grade_date,
            topic=topic
        )
        db.session.add(grade)
    
    db.session.commit()
    
    return jsonify({'success': True})

@bp.route('/delete_column', methods=['POST'])
@login_required
def delete_column():
    data = request.json
    subject_id = data.get('subject_id')
    date_str = data.get('date')
    
    subject = Subject.query.get_or_404(subject_id)
    
    if current_user.role == 'teacher' and subject.teacher_id != current_user.id:
        return jsonify({'error': 'Нет доступа'}), 403
    
    grade_date = datetime.strptime(date_str, '%Y-%m-%d').date()
    
    Grade.query.filter_by(subject_id=subject_id, date=grade_date).delete()
    db.session.commit()
    
    return jsonify({'success': True})

@bp.route('/update_topic', methods=['POST'])
@login_required
def update_topic():
    data = request.json
    subject_id = data.get('subject_id')
    date_str = data.get('date')
    topic = data.get('topic')
    
    subject = Subject.query.get_or_404(subject_id)
    
    if current_user.role == 'teacher' and subject.teacher_id != current_user.id:
        return jsonify({'error': 'Нет доступа'}), 403
    
    grade_date = datetime.strptime(date_str, '%Y-%m-%d').date()
    
    grades = Grade.query.filter_by(subject_id=subject_id, date=grade_date).all()
    for grade in grades:
        grade.topic = topic
    
    db.session.commit()
    
    return jsonify({'success': True})