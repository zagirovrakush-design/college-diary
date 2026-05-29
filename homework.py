from flask import Blueprint, render_template, request, redirect, url_for, flash, send_file
from flask_login import login_required, current_user
from models import db, Group, Subject, Homework, HomeworkSubmission, User
from datetime import datetime
import os
from werkzeug.utils import secure_filename

bp = Blueprint('homework', __name__, url_prefix='/homework')

UPLOAD_FOLDER = 'uploads/homework'
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

@bp.route('/teacher/add', methods=['GET', 'POST'])
@login_required
def add_homework():
    if current_user.role != 'teacher':
        flash('Доступ запрещён', 'danger')
        return redirect(url_for('index'))
    
    # Получаем предметы, которые ведёт преподаватель
    subjects = Subject.query.filter_by(teacher_id=current_user.id).all()
    
    if request.method == 'POST':
        subject_id = request.form['subject_id']
        description = request.form['description']
        deadline = datetime.strptime(request.form['deadline'], '%Y-%m-%d').date()
        
        # Получаем предмет, чтобы узнать группу
        subject = Subject.query.get(subject_id)
        
        if not subject or subject.teacher_id != current_user.id:
            flash('Предмет не найден или нет доступа', 'danger')
            return redirect(url_for('homework.add_homework'))
        
        homework = Homework(
            subject_id=subject_id,
            teacher_id=current_user.id,
            description=description,
            deadline=deadline
        )
        
        # Обработка файла
        if 'file' in request.files:
            file = request.files['file']
            if file and file.filename:
                filename = secure_filename(f"{datetime.now().strftime('%Y%m%d_%H%M%S')}_{file.filename}")
                filepath = os.path.join(UPLOAD_FOLDER, filename)
                file.save(filepath)
                homework.file_path = filepath
        
        db.session.add(homework)
        db.session.commit()
        flash('Домашнее задание добавлено!', 'success')
        return redirect(url_for('teacher.dashboard'))
    
    return render_template('add_homework.html', subjects=subjects)

@bp.route('/view/<int:subject_id>')
@login_required
def view_homeworks(subject_id):
    """Просмотр ДЗ по предмету"""
    subject = Subject.query.get_or_404(subject_id)
    
    # Проверка прав
    if current_user.role == 'teacher' and subject.teacher_id != current_user.id:
        flash('Нет доступа', 'danger')
        return redirect(url_for('index'))
    
    homeworks = Homework.query.filter_by(subject_id=subject_id).order_by(Homework.created_at.desc()).all()
    
    submissions = {}
    if current_user.role == 'student':
        for homework in homeworks:
            sub = HomeworkSubmission.query.filter_by(
                homework_id=homework.id, 
                student_id=current_user.id
            ).first()
            submissions[homework.id] = sub
    
    return render_template('view_homeworks.html', 
                         subject=subject,
                         homeworks=homeworks, 
                         submissions=submissions)

@bp.route('/submit/<int:homework_id>', methods=['POST'])
@login_required
def submit_homework(homework_id):
    if current_user.role != 'student':
        flash('Доступ запрещён', 'danger')
        return redirect(url_for('index'))
    
    homework = Homework.query.get_or_404(homework_id)
    
    # Проверяем, что студент учится в группе этого предмета
    subject = Subject.query.get(homework.subject_id)
    if not subject or current_user.group_id != subject.group_id:
        flash('Нет доступа к этому заданию', 'danger')
        return redirect(url_for('index'))
    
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
            filename = secure_filename(f"{current_user.id}_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{file.filename}")
            filepath = os.path.join(UPLOAD_FOLDER, filename)
            file.save(filepath)
            submission.file_path = filepath
    
    submission.comment = request.form.get('comment')
    submission.submitted_at = datetime.now()
    db.session.commit()
    
    flash('Домашнее задание отправлено!', 'success')
    return redirect(url_for('homework.view_homeworks', subject_id=homework.subject_id))

@bp.route('/grade/<int:submission_id>', methods=['POST'])
@login_required
def grade_homework(submission_id):
    if current_user.role != 'teacher':
        flash('Доступ запрещён', 'danger')
        return redirect(url_for('index'))
    
    submission = HomeworkSubmission.query.get_or_404(submission_id)
    homework = Homework.query.get(submission.homework_id)
    subject = Subject.query.get(homework.subject_id)
    
    if subject.teacher_id != current_user.id:
        flash('Нет доступа', 'danger')
        return redirect(url_for('index'))
    
    submission.grade = request.form['grade']
    submission.teacher_comment = request.form.get('teacher_comment')
    db.session.commit()
    
    flash('Оценка за домашнее задание выставлена!', 'success')
    return redirect(request.referrer)

@bp.route('/download/<int:submission_id>')
@login_required
def download_submission(submission_id):
    submission = HomeworkSubmission.query.get_or_404(submission_id)
    
    if current_user.role not in ['teacher', 'admin', 'zavuch'] and current_user.id != submission.student_id:
        flash('Нет доступа', 'danger')
        return redirect(url_for('index'))
    
    return send_file(submission.file_path, as_attachment=True)