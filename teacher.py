from flask import Blueprint, render_template, request, redirect, url_for, flash, jsonify
from flask_login import login_required, current_user
from models import db, User, Group, Grade, Subject, Attendance, Homework
from datetime import datetime

bp = Blueprint('teacher', __name__, url_prefix='/teacher')

@bp.route('/dashboard')
@login_required
def dashboard():
    if current_user.role != 'teacher':
        return redirect(url_for('index'))
    
    groups = Group.query.filter_by(teacher_id=current_user.id).all()
    subjects = Subject.query.filter_by(teacher_id=current_user.id).all()
    
    stats = {
        'groups_count': len(groups),
        'subjects_count': len(subjects),
        'students_count': 0,
        'grades_count': Grade.query.filter_by(teacher_id=current_user.id).count()
    }
    
    for group in groups:
        stats['students_count'] += User.query.filter_by(group_id=group.id, role='student').count()
    
    return render_template('teacher_dashboard.html', groups=groups, subjects=subjects, stats=stats)

@bp.route('/group/<int:group_id>')
@login_required
def group_students(group_id):
    group = Group.query.get_or_404(group_id)
    
    if group.teacher_id != current_user.id:
        flash('Нет доступа к этой группе', 'danger')
        return redirect(url_for('teacher.dashboard'))
    
    students = User.query.filter_by(group_id=group_id, role='student').order_by(User.full_name).all()
    subjects = Subject.query.filter_by(group_id=group_id, teacher_id=current_user.id).all()
    
    for student in students:
        grades = Grade.query.filter_by(student_id=student.id).all()
        total = 0
        count = 0
        for grade in grades:
            if grade.value.isdigit():
                total += int(grade.value)
                count += 1
        student.avg_grade = round(total / count, 2) if count > 0 else 0
    
    return render_template('teacher_groups.html', group=group, students=students, subjects=subjects)

@bp.route('/group/<int:group_id>/json')
@login_required
def group_students_json(group_id):
    group = Group.query.get_or_404(group_id)
    
    if group.teacher_id != current_user.id and current_user.role not in ['admin', 'zavuch', 'kurator']:
        return jsonify({'error': 'Нет доступа'}), 403
    
    students = User.query.filter_by(group_id=group_id, role='student').order_by(User.full_name).all()
    students_data = [{'id': s.id, 'name': s.full_name, 'username': s.username} for s in students]
    
    return jsonify(students_data)

@bp.route('/grade/<int:student_id>', methods=['GET', 'POST'])
@login_required
def grade_student(student_id):
    student = User.query.get_or_404(student_id)
    group = Group.query.get(student.group_id)
    
    if not group or group.teacher_id != current_user.id:
        flash('Вы не можете ставить оценки этому студенту', 'danger')
        return redirect(url_for('teacher.dashboard'))
    
    subjects = Subject.query.filter_by(group_id=group.id, teacher_id=current_user.id).all()
    
    if request.method == 'POST':
        subject_id = request.form['subject_id']
        value = request.form['value']
        comment = request.form.get('comment', '')
        topic = request.form.get('topic', '')
        grade_date = datetime.strptime(request.form['date'], '%Y-%m-%d').date()
        
        existing = Grade.query.filter_by(
            student_id=student.id,
            subject_id=subject_id,
            date=grade_date
        ).first()
        
        if existing:
            existing.value = value
            existing.comment = comment
            existing.topic = topic
            existing.teacher_id = current_user.id
            flash('Оценка обновлена', 'success')
        else:
            grade = Grade(
                student_id=student.id,
                teacher_id=current_user.id,
                subject_id=subject_id,
                value=value,
                comment=comment,
                date=grade_date,
                topic=topic
            )
            db.session.add(grade)
            flash('Оценка сохранена', 'success')
        
        db.session.commit()
        return redirect(url_for('teacher.group_students', group_id=student.group_id))
    
    return render_template('grade_student.html', student=student, subjects=subjects, today=datetime.now().date())

@bp.route('/edit_grade/<int:grade_id>', methods=['GET', 'POST'])
@login_required
def edit_grade(grade_id):
    grade = Grade.query.get_or_404(grade_id)
    student = User.query.get(grade.student_id)
    group = Group.query.get(student.group_id)
    
    if group.teacher_id != current_user.id:
        flash('Нет доступа', 'danger')
        return redirect(url_for('teacher.dashboard'))
    
    if request.method == 'POST':
        grade.value = request.form['value']
        grade.comment = request.form.get('comment', '')
        grade.topic = request.form.get('topic', '')
        db.session.commit()
        flash('Оценка изменена', 'success')
        return redirect(url_for('teacher.group_students', group_id=student.group_id))
    
    return render_template('edit_grade.html', grade=grade, student=student)

@bp.route('/delete_grade/<int:grade_id>')
@login_required
def delete_grade(grade_id):
    grade = Grade.query.get_or_404(grade_id)
    student = User.query.get(grade.student_id)
    group = Group.query.get(student.group_id)
    
    if group.teacher_id != current_user.id:
        flash('Нет доступа', 'danger')
        return redirect(url_for('teacher.dashboard'))
    
    db.session.delete(grade)
    db.session.commit()
    flash('Оценка удалена', 'success')
    return redirect(url_for('teacher.group_students', group_id=student.group_id))

@bp.route('/add_subject', methods=['POST'])
@login_required
def add_subject():
    if current_user.role != 'teacher':
        flash('Нет доступа', 'danger')
        return redirect(url_for('index'))
    
    name = request.form['name']
    group_id = request.form['group_id']
    
    existing = Subject.query.filter_by(name=name, group_id=group_id, teacher_id=current_user.id).first()
    if existing:
        flash('Такой предмет уже есть в этой группе', 'danger')
        return redirect(url_for('teacher.dashboard'))
    
    subject = Subject(name=name, teacher_id=current_user.id, group_id=group_id)
    db.session.add(subject)
    db.session.commit()
    
    flash(f'Предмет "{name}" добавлен', 'success')
    return redirect(url_for('teacher.dashboard'))

@bp.route('/delete_subject/<int:subject_id>')
@login_required
def delete_subject(subject_id):
    subject = Subject.query.get_or_404(subject_id)
    
    if subject.teacher_id != current_user.id:
        flash('Нет доступа', 'danger')
        return redirect(url_for('teacher.dashboard'))
    
    Grade.query.filter_by(subject_id=subject_id).delete()
    Attendance.query.filter_by(subject_id=subject_id).delete()
    Homework.query.filter_by(subject_id=subject_id).delete()
    
    db.session.delete(subject)
    db.session.commit()
    
    flash(f'Предмет "{subject.name}" удалён', 'success')
    return redirect(url_for('teacher.dashboard'))

@bp.route('/statistics/<int:group_id>')
@login_required
def statistics(group_id):
    group = Group.query.get_or_404(group_id)
    
    if group.teacher_id != current_user.id and current_user.role not in ['admin', 'zavuch']:
        flash('Нет доступа', 'danger')
        return redirect(url_for('index'))
    
    students = User.query.filter_by(group_id=group_id, role='student').all()
    subjects = Subject.query.filter_by(group_id=group_id, teacher_id=current_user.id).all()
    
    stats = []
    for student in students:
        student_stats = {
            'student': student,
            'subjects': {}
        }
        
        for subject in subjects:
            grades = Grade.query.filter_by(student_id=student.id, subject_id=subject.id).all()
            numeric = [int(g.value) for g in grades if g.value.isdigit()]
            avg = round(sum(numeric) / len(numeric), 2) if numeric else 0
            
            attendance = Attendance.query.filter_by(student_id=student.id, subject_id=subject.id).count()
            present = Attendance.query.filter_by(student_id=student.id, subject_id=subject.id, status='present').count()
            absent = Attendance.query.filter_by(student_id=student.id, subject_id=subject.id, status='absent').count()
            
            student_stats['subjects'][subject.name] = {
                'avg': avg,
                'attendance_percent': round(present / attendance * 100, 1) if attendance > 0 else 0,
                'absent': absent
            }
        
        all_grades = Grade.query.filter_by(student_id=student.id).all()
        all_numeric = [int(g.value) for g in all_grades if g.value.isdigit()]
        student_stats['total_avg'] = round(sum(all_numeric) / len(all_numeric), 2) if all_numeric else 0
        
        stats.append(student_stats)
    
    return render_template('teacher_statistics.html', group=group, stats=stats, subjects=subjects)

@bp.route('/performance_report')
@login_required
def performance_report():
    """Страница с графиками успеваемости для преподавателя"""
    if current_user.role != 'teacher':
        flash('Доступ запрещён', 'danger')
        return redirect(url_for('index'))
    
    groups = Group.query.filter_by(teacher_id=current_user.id).all()
    
    return render_template('performance_report.html', groups=groups)

@bp.route('/performance_report_data')
@login_required
def performance_report_data():
    """API: данные для графиков по выбранной группе"""
    try:
        # Разрешаем доступ админу, завучу, куратору и учителю
        if current_user.role not in ['admin', 'zavuch', 'kurator', 'teacher']:
            return jsonify({'error': 'Нет доступа'}), 403
        
        group_id = request.args.get('group_id', type=int)
        
        # Получаем группы в зависимости от роли
        if current_user.role == 'teacher':
            allowed_groups = [g.id for g in Group.query.filter_by(teacher_id=current_user.id).all()]
        elif current_user.role == 'kurator':
            allowed_groups = [g.id for g in Group.query.filter_by(kurator_id=current_user.id).all()]
        elif current_user.role in ['admin', 'zavuch']:
            allowed_groups = [g.id for g in Group.query.all()]
        else:
            allowed_groups = []
        
        # Получаем студентов
        if group_id:
            if group_id not in allowed_groups:
                return jsonify({'error': 'Нет доступа к этой группе'}), 403
            students = User.query.filter_by(group_id=group_id, role='student').all()
            group = Group.query.get(group_id)
            group_name = group.name if group else 'Группа'
        else:
            students = User.query.filter_by(role='student').all()
            group_name = 'Все группы'
        
        # Если нет студентов, возвращаем пустые данные
        if not students:
            return jsonify({
                'group_name': group_name,
                'total_students': 0,
                'excellent': 0,
                'good': 0,
                'normal': 0,
                'bad': 0,
                'no_grades': 0,
                'average_grade': 0,
                'pie_data': {
                    'labels': ['Отличники', 'Хорошисты', 'Троечники', 'Двоечники', 'Без оценок'],
                    'values': [0, 0, 0, 0, 0],
                    'colors': ['#28a745', '#17a2b8', '#ffc107', '#dc3545', '#6c757d']
                },
                'histogram_data': {
                    'labels': ['5', '4', '3', '2', 'Н/Н*'],
                    'values': [0, 0, 0, 0, 0],
                    'colors': ['#28a745', '#17a2b8', '#ffc107', '#dc3545', '#6c757d']
                },
                'students': []
            })
        
        def get_student_avg(student_id):
            grades = Grade.query.filter_by(student_id=student_id).all()
            total = 0
            count = 0
            for grade in grades:
                if grade.value.isdigit():
                    total += int(grade.value)
                    count += 1
            return round(total / count, 2) if count > 0 else 0
        
        excellent = 0
        good = 0
        normal = 0
        bad = 0
        no_grades = 0
        total_avg_sum = 0
        students_with_grades = 0
        
        grade_5 = 0
        grade_4 = 0
        grade_3 = 0
        grade_2 = 0
        grade_n = 0
        
        students_list = []
        
        for student in students:
            avg = get_student_avg(student.id)
            
            grades = Grade.query.filter_by(student_id=student.id).all()
            for g in grades:
                if g.value == '5':
                    grade_5 += 1
                elif g.value == '4':
                    grade_4 += 1
                elif g.value == '3':
                    grade_3 += 1
                elif g.value == '2':
                    grade_2 += 1
                elif g.value in ['Н', 'Н*']:
                    grade_n += 1
            
            if avg > 0:
                students_with_grades += 1
                total_avg_sum += avg
                if avg >= 4.5:
                    level = 'excellent'
                    level_text = 'Отличник'
                    excellent += 1
                elif avg >= 3.5:
                    level = 'good'
                    level_text = 'Хорошист'
                    good += 1
                elif avg >= 2.5:
                    level = 'normal'
                    level_text = 'Троечник'
                    normal += 1
                else:
                    level = 'bad'
                    level_text = 'Двоечник'
                    bad += 1
            else:
                level = 'no_grades'
                level_text = 'Нет оценок'
                no_grades += 1
            
            student_group_name = '—'
            if student.group_id:
                sg = Group.query.get(student.group_id)
                if sg:
                    student_group_name = sg.name
            
            students_list.append({
                'name': student.full_name,
                'avg': avg,
                'level': level,
                'level_text': level_text,
                'group': student_group_name
            })
        
        students_list.sort(key=lambda x: x['avg'], reverse=True)
        total_students = len(students)
        total_avg = round(total_avg_sum / students_with_grades, 2) if students_with_grades > 0 else 0
        
        return jsonify({
            'group_name': group_name,
            'total_students': total_students,
            'excellent': excellent,
            'good': good,
            'normal': normal,
            'bad': bad,
            'no_grades': no_grades,
            'average_grade': total_avg,
            'pie_data': {
                'labels': ['Отличники', 'Хорошисты', 'Троечники', 'Двоечники', 'Без оценок'],
                'values': [excellent, good, normal, bad, no_grades],
                'colors': ['#28a745', '#17a2b8', '#ffc107', '#dc3545', '#6c757d']
            },
            'histogram_data': {
                'labels': ['5', '4', '3', '2', 'Н/Н*'],
                'values': [grade_5, grade_4, grade_3, grade_2, grade_n],
                'colors': ['#28a745', '#17a2b8', '#ffc107', '#dc3545', '#6c757d']
            },
            'students': students_list
        })
        
    except Exception as e:
        print(f"ERROR in performance_report_data: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({'error': str(e)}), 500