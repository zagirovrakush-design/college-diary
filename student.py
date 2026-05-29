from flask import Blueprint, render_template, request, redirect, url_for, flash
from flask_login import login_required, current_user
from models import db, Grade, Homework, HomeworkSubmission, Attendance, Subject, Group
from datetime import datetime
import os
from werkzeug.utils import secure_filename

bp = Blueprint('student', __name__, url_prefix='/student')

def get_subject_class(name):
    name_lower = name.lower()
    if 'программирова' in name_lower or 'programming' in name_lower:
        return 'programming'
    elif 'баз' in name_lower or 'database' in name_lower:
        return 'database'
    elif 'web' in name_lower or 'веб' in name_lower:
        return 'web'
    elif 'ооп' in name_lower or 'oop' in name_lower:
        return 'oop'
    elif 'алгоритм' in name_lower or 'algorithm' in name_lower:
        return 'algorithms'
    else:
        return 'default'

@bp.route('/dashboard')
@login_required
def dashboard():
    if current_user.role != 'student':
        return redirect(url_for('index'))
    
    # Получаем группу студента через group_id
    group = Group.query.get(current_user.group_id) if current_user.group_id else None
    
    if not group:
        flash('Вы не прикреплены к группе. Обратитесь к администратору.', 'warning')
        return render_template('student_dashboard.html', 
                             subjects_data=[], 
                             total_avg=0,
                             homeworks_by_subject={},
                             attendance_records=[],
                             group_name='—',
                             now=datetime.now())
    
    # Получаем все предметы группы
    subjects = Subject.query.filter_by(group_id=group.id).all()
    
    # Собираем данные по каждому предмету
    subjects_data = []
    total_sum = 0
    total_count = 0
    
    for subject in subjects:
        # Получаем все оценки студента по этому предмету
        grades = Grade.query.filter_by(student_id=current_user.id, subject_id=subject.id).all()
        
        # Подсчёт среднего балла по предмету
        numeric_grades = []
        grade_details = []
        
        for grade in grades:
            if grade.value.isdigit():
                numeric_grades.append(int(grade.value))
                grade_details.append({
                    'value': grade.value,
                    'date': grade.date,
                    'topic': grade.topic,
                    'comment': grade.comment
                })
            else:
                # Отметки Н и Н* тоже показываем
                grade_details.append({
                    'value': grade.value,
                    'date': grade.date,
                    'topic': grade.topic,
                    'comment': grade.comment
                })
        
        if numeric_grades:
            avg = round(sum(numeric_grades) / len(numeric_grades), 2)
            total_sum += sum(numeric_grades)
            total_count += len(numeric_grades)
        else:
            avg = 0
        
        # Сортируем оценки по дате (сначала новые)
        grade_details.sort(key=lambda x: x['date'], reverse=True)
        
        subjects_data.append({
            'subject_id': subject.id,
            'subject_name': subject.name,
            'avg': avg,
            'grades_count': len(grades),
            'numeric_count': len(numeric_grades),
            'grades': grade_details,
            'class': get_subject_class(subject.name)
        })
    
    # Общий средний балл
    total_avg = round(total_sum / total_count, 2) if total_count > 0 else 0
    
    # Домашние задания - группировка по предметам
    homeworks_by_subject = {}
    today = datetime.now().date()
    
    for subject in subjects:
        subject_homeworks = Homework.query.filter_by(subject_id=subject.id).order_by(Homework.deadline).all()
        
        if subject_homeworks:
            homeworks_list = []
            for homework in subject_homeworks:
                submission = HomeworkSubmission.query.filter_by(
                    homework_id=homework.id,
                    student_id=current_user.id
                ).first()
                
                is_overdue = homework.deadline < today and not submission
                
                homeworks_list.append({
                    'id': homework.id,
                    'description': homework.description,
                    'deadline': homework.deadline,
                    'is_overdue': is_overdue,
                    'file_path': homework.file_path,
                    'submitted': submission is not None,
                    'submitted_at': submission.submitted_at if submission else None,
                    'grade': submission.grade if submission else None,
                    'teacher_comment': submission.teacher_comment if submission else None
                })
            
            homeworks_by_subject[subject.name] = {
                'homeworks': homeworks_list,
                'class': get_subject_class(subject.name)
            }
    
    # Посещаемость
    attendance_records = Attendance.query.filter_by(student_id=current_user.id).order_by(Attendance.date.desc()).all()
    
    return render_template('student_dashboard.html', 
                         subjects_data=subjects_data,
                         total_avg=total_avg,
                         homeworks_by_subject=homeworks_by_subject,
                         attendance_records=attendance_records,
                         group_name=group.name,
                         now=datetime.now())

@bp.route('/submit_homework/<int:homework_id>', methods=['POST'])
@login_required
def submit_homework(homework_id):
    if current_user.role != 'student':
        flash('Доступ запрещён', 'danger')
        return redirect(url_for('index'))
    
    homework = Homework.query.get_or_404(homework_id)
    
    subject = Subject.query.get(homework.subject_id)
    if not subject or current_user.group_id != subject.group_id:
        flash('Нет доступа к этому заданию', 'danger')
        return redirect(url_for('student.dashboard'))
    
    submission = HomeworkSubmission.query.filter_by(
        homework_id=homework_id,
        student_id=current_user.id
    ).first()
    
    if not submission:
        submission = HomeworkSubmission(
            homework_id=homework_id,
            student_id=current_user.id
        )
        db.session.add(submission)
    
    if 'file' in request.files:
        file = request.files['file']
        if file and file.filename:
            upload_folder = 'uploads/homework'
            os.makedirs(upload_folder, exist_ok=True)
            filename = secure_filename(f"{current_user.id}_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{file.filename}")
            filepath = os.path.join(upload_folder, filename)
            file.save(filepath)
            submission.file_path = filepath
    
    submission.comment = request.form.get('comment')
    submission.submitted_at = datetime.now()
    db.session.commit()
    
    flash('Домашнее задание отправлено!', 'success')
    return redirect(url_for('student.dashboard'))