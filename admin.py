from flask import Blueprint, render_template, request, redirect, url_for, flash, jsonify, Response
from flask_login import login_required, current_user
from models import db, User, Group, Grade, Attendance, Homework, HomeworkSubmission, Subject
from werkzeug.security import generate_password_hash
from datetime import datetime

bp = Blueprint('admin', __name__, url_prefix='/admin')

def calculate_performance_stats(students):
    """Подсчёт статистики успеваемости для списка студентов"""
    stats = {
        'total_students': len(students),
        'excellent_count': 0,
        'good_count': 0,
        'c_count': 0,
        'bad_count': 0,
        'no_grades_count': 0,
        'grade_5_count': 0,
        'grade_4_count': 0,
        'grade_3_count': 0,
        'grade_2_count': 0,
        'grade_n_count': 0,
        'total_avg': 0,
        'with_grades': 0
    }
    
    total_avg_sum = 0
    students_with_grades = 0
    
    for student in students:
        avg = get_student_average(student.id)
        
        if avg > 0:
            students_with_grades += 1
            total_avg_sum += avg
            
            if avg >= 4.5:
                stats['excellent_count'] += 1
            elif avg >= 3.5:
                stats['good_count'] += 1
            elif avg >= 2.5:
                stats['c_count'] += 1
            else:
                stats['bad_count'] += 1
        else:
            stats['no_grades_count'] += 1
        
        grades = Grade.query.filter_by(student_id=student.id).all()
        for grade in grades:
            if grade.value == '5':
                stats['grade_5_count'] += 1
            elif grade.value == '4':
                stats['grade_4_count'] += 1
            elif grade.value == '3':
                stats['grade_3_count'] += 1
            elif grade.value == '2':
                stats['grade_2_count'] += 1
            elif grade.value in ['Н', 'Н*']:
                stats['grade_n_count'] += 1
    
    stats['with_grades'] = students_with_grades
    stats['total_avg'] = round(total_avg_sum / students_with_grades, 2) if students_with_grades > 0 else 0
    
    return stats

def get_student_average(student_id):
    """Получить средний балл студента"""
    grades = Grade.query.filter_by(student_id=student_id).all()
    total = 0
    count = 0
    for grade in grades:
        if grade.value.isdigit():
            total += int(grade.value)
            count += 1
    return round(total / count, 2) if count > 0 else 0

def get_performance_level(avg):
    """Определить уровень успеваемости по среднему баллу"""
    if avg >= 4.5:
        return 'excellent'
    elif avg >= 3.5:
        return 'good'
    elif avg >= 2.5:
        return 'normal'
    elif avg > 0:
        return 'bad'
    else:
        return 'no_grades'

@bp.route('/dashboard')
@login_required
def dashboard():
    if current_user.role not in ['admin', 'zavuch', 'kurator']:
        flash('Доступ запрещён', 'danger')
        return redirect(url_for('index'))
    
    if current_user.role == 'kurator':
        groups = Group.query.filter_by(kurator_id=current_user.id).all()
    else:
        groups = Group.query.all()
    
    teachers = User.query.filter_by(role='teacher').all()
    students = User.query.filter_by(role='student').all()
    
    return render_template('admin_dashboard.html', 
                         groups=groups, 
                         teachers=teachers, 
                         students=students,
                         user_role=current_user.role)

@bp.route('/performance_report')
@login_required
def performance_report():
    """Страница с графиками успеваемости"""
    if current_user.role not in ['admin', 'zavuch', 'kurator', 'teacher']:
        flash('Доступ запрещён', 'danger')
        return redirect(url_for('index'))
    
    if current_user.role == 'teacher':
        groups = Group.query.filter_by(teacher_id=current_user.id).all()
    elif current_user.role == 'kurator':
        groups = Group.query.filter_by(kurator_id=current_user.id).all()
    else:
        groups = Group.query.all()
    
    students = User.query.filter_by(role='student').all()
    stats = calculate_performance_stats(students)
    
    groups_stats = []
    for group in groups:
        group_students = User.query.filter_by(group_id=group.id, role='student').all()
        if group_students:
            group_stats = calculate_performance_stats(group_students)
            groups_stats.append({
                'group': group,
                'stats': group_stats
            })
    
    return render_template('performance_report.html', 
                         stats=stats, 
                         groups_stats=groups_stats,
                         groups=groups,
                         user_role=current_user.role)

@bp.route('/performance_report_data')
@login_required
def performance_report_data():
    """API: данные для графиков (JSON)"""
    if current_user.role not in ['admin', 'zavuch', 'kurator', 'teacher']:
        return jsonify({'error': 'Нет доступа'}), 403
    
    group_id = request.args.get('group_id', type=int)
    
    if group_id:
        students = User.query.filter_by(group_id=group_id, role='student').all()
        group = Group.query.get(group_id)
        group_name = group.name if group else 'Группа'
    else:
        students = User.query.filter_by(role='student').all()
        group_name = 'Все группы'
    
    stats = calculate_performance_stats(students)
    
    pie_data = {
        'labels': ['Отличники (4.5-5.0)', 'Хорошисты (3.5-4.49)', 'Троечники (2.5-3.49)', 'Двоечники (0-2.49)', 'Без оценок'],
        'values': [stats['excellent_count'], stats['good_count'], stats['c_count'], stats['bad_count'], stats['no_grades_count']],
        'colors': ['#28a745', '#17a2b8', '#ffc107', '#dc3545', '#6c757d']
    }
    
    histogram_data = {
        'labels': ['5', '4', '3', '2', 'Н/Н*'],
        'values': [stats['grade_5_count'], stats['grade_4_count'], stats['grade_3_count'], stats['grade_2_count'], stats['grade_n_count']],
        'colors': ['#28a745', '#17a2b8', '#ffc107', '#dc3545', '#6c757d']
    }
    
    students_data = []
    for student in students:
        avg = get_student_average(student.id)
        level = get_performance_level(avg)
        students_data.append({
            'id': student.id,
            'name': student.full_name,
            'avg': avg,
            'level': level,
            'group': student.group.name if student.group else '—'
        })
    
    students_data.sort(key=lambda x: x['avg'], reverse=True)
    
    return jsonify({
        'group_name': group_name,
        'total_students': stats['total_students'],
        'with_grades': stats['with_grades'],
        'without_grades': stats['no_grades_count'],
        'average_grade': stats['total_avg'],
        'pie_data': pie_data,
        'histogram_data': histogram_data,
        'students': students_data
    })

@bp.route('/users')
@login_required
def users_list():
    """Список всех пользователей с возможностью просмотра/сброса паролей"""
    if current_user.role not in ['admin', 'zavuch']:
        flash('Доступ запрещён', 'danger')
        return redirect(url_for('index'))
    
    users = User.query.order_by(User.role, User.full_name).all()
    
    users_by_role = {
        'admin': [],
        'zavuch': [],
        'kurator': [],
        'teacher': [],
        'student': []
    }
    
    for user in users:
        if user.role in users_by_role:
            users_by_role[user.role].append(user)
    
    return render_template('admin_users.html', users_by_role=users_by_role)

@bp.route('/user/<int:user_id>/change_role', methods=['POST'])
@login_required
def change_role(user_id):
    """Изменить роль пользователя"""
    if current_user.role != 'admin':
        flash('Только администратор может изменять роли', 'danger')
        return redirect(url_for('admin.users_list'))
    
    user = User.query.get_or_404(user_id)
    new_role = request.form.get('role')
    
    if user.id == current_user.id:
        flash('Нельзя изменить роль самому себе', 'danger')
        return redirect(url_for('admin.users_list'))
    
    if new_role not in ['admin', 'zavuch', 'kurator', 'teacher', 'student']:
        flash('Недопустимая роль', 'danger')
        return redirect(url_for('admin.users_list'))
    
    user.role = new_role
    db.session.commit()
    
    flash(f'Роль пользователя {user.full_name} изменена на "{new_role}"', 'success')
    return redirect(url_for('admin.users_list'))

@bp.route('/user/<int:user_id>/reset_password', methods=['POST'])
@login_required
def reset_password(user_id):
    """Сброс пароля до стандартного 'pass'"""
    if current_user.role not in ['admin', 'zavuch']:
        flash('Доступ запрещён', 'danger')
        return redirect(url_for('index'))
    
    user = User.query.get_or_404(user_id)
    
    if user.role == 'admin' and current_user.role != 'admin':
        flash('Только администратор может сбросить пароль другого администратора', 'danger')
        return redirect(url_for('admin.users_list'))
    
    new_password = 'pass'
    user.password = generate_password_hash(new_password)
    db.session.commit()
    
    flash(f'Пароль для {user.full_name} сброшен на "{new_password}"', 'success')
    return redirect(url_for('admin.users_list'))

@bp.route('/user/<int:user_id>/set_password', methods=['POST'])
@login_required
def set_password(user_id):
    """Установка произвольного пароля"""
    if current_user.role not in ['admin', 'zavuch']:
        flash('Доступ запрещён', 'danger')
        return redirect(url_for('index'))
    
    user = User.query.get_or_404(user_id)
    
    if user.role == 'admin' and current_user.role != 'admin':
        flash('Только администратор может менять пароль другого администратора', 'danger')
        return redirect(url_for('admin.users_list'))
    
    new_password = request.form.get('new_password')
    if not new_password or len(new_password) < 4:
        flash('Пароль должен содержать минимум 4 символа', 'danger')
        return redirect(url_for('admin.users_list'))
    
    user.password = generate_password_hash(new_password)
    db.session.commit()
    
    flash(f'Пароль для {user.full_name} изменён', 'success')
    return redirect(url_for('admin.users_list'))

@bp.route('/export_users')
@login_required
def export_users():
    """Экспорт списка пользователей в CSV"""
    if current_user.role not in ['admin', 'zavuch']:
        flash('Доступ запрещён', 'danger')
        return redirect(url_for('index'))
    
    import csv
    from io import StringIO
    
    users = User.query.order_by(User.role, User.full_name).all()
    
    output = StringIO()
    writer = csv.writer(output)
    
    writer.writerow(['ID', 'Логин', 'ФИО', 'Роль', 'Группа', 'Email', 'Телефон'])
    
    for user in users:
        group_name = user.group.name if user.group else '—'
        writer.writerow([user.id, user.username, user.full_name, user.role, group_name, user.email or '—', user.phone or '—'])
    
    output.seek(0)
    return Response(
        output.getvalue(),
        mimetype='text/csv',
        headers={'Content-Disposition': 'attachment; filename=users_list.csv'}
    )

@bp.route('/export_users_print')
@login_required
def export_users_print():
    """Версия для печати списка пользователей"""
    if current_user.role not in ['admin', 'zavuch']:
        flash('Доступ запрещён', 'danger')
        return redirect(url_for('index'))
    
    users = User.query.order_by(User.role, User.full_name).all()
    
    users_by_role = {
        'admin': [],
        'zavuch': [],
        'kurator': [],
        'teacher': [],
        'student': []
    }
    
    for user in users:
        if user.role in users_by_role:
            users_by_role[user.role].append(user)
    
    return render_template('admin_users_print.html', users_by_role=users_by_role, now=datetime.now())

@bp.route('/add_group', methods=['GET', 'POST'])
@login_required
def add_group():
    if current_user.role not in ['admin', 'zavuch']:
        flash('Доступ запрещён', 'danger')
        return redirect(url_for('index'))
    
    teachers = User.query.filter_by(role='teacher').all()
    kurators = User.query.filter_by(role='kurator').all()
    
    if request.method == 'POST':
        name = request.form['name']
        teacher_id = request.form['teacher_id']
        kurator_id = request.form.get('kurator_id')
        
        if kurator_id == '' or kurator_id == 'None':
            kurator_id = None
        
        if Group.query.filter_by(name=name).first():
            flash('Группа с таким названием уже существует', 'danger')
            return redirect(url_for('admin.add_group'))
        
        group = Group(name=name, teacher_id=teacher_id, kurator_id=kurator_id if kurator_id else None)
        db.session.add(group)
        db.session.commit()
        flash(f'Группа {name} успешно создана', 'success')
        return redirect(url_for('admin.dashboard'))
    
    return render_template('add_group.html', teachers=teachers, kurators=kurators)

@bp.route('/edit_group/<int:group_id>', methods=['GET', 'POST'])
@login_required
def edit_group(group_id):
    if current_user.role not in ['admin', 'zavuch']:
        flash('Доступ запрещён', 'danger')
        return redirect(url_for('index'))
    
    group = Group.query.get_or_404(group_id)
    teachers = User.query.filter_by(role='teacher').all()
    kurators = User.query.filter_by(role='kurator').all()
    
    if request.method == 'POST':
        group.name = request.form['name']
        group.teacher_id = request.form['teacher_id']
        kurator_id = request.form.get('kurator_id')
        
        if kurator_id == '' or kurator_id == 'None':
            group.kurator_id = None
        else:
            group.kurator_id = kurator_id
        
        db.session.commit()
        flash(f'Группа {group.name} успешно обновлена', 'success')
        return redirect(url_for('admin.dashboard'))
    
    return render_template('edit_group.html', group=group, teachers=teachers, kurators=kurators)

@bp.route('/add_teacher', methods=['GET', 'POST'])
@login_required
def add_teacher():
    if current_user.role not in ['admin', 'zavuch']:
        flash('Доступ запрещён', 'danger')
        return redirect(url_for('index'))
    
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        full_name = request.form['full_name']
        email = request.form.get('email')
        phone = request.form.get('phone')
        
        if User.query.filter_by(username=username).first():
            flash('Пользователь с таким логином уже существует', 'danger')
            return redirect(url_for('admin.add_teacher'))
        
        teacher = User(
            username=username,
            password=generate_password_hash(password),
            role='teacher',
            full_name=full_name,
            email=email,
            phone=phone
        )
        db.session.add(teacher)
        db.session.commit()
        flash(f'Преподаватель {full_name} успешно добавлен', 'success')
        return redirect(url_for('admin.dashboard'))
    
    return render_template('add_teacher.html')

@bp.route('/add_student', methods=['GET', 'POST'])
@login_required
def add_student():
    if current_user.role not in ['admin', 'zavuch', 'kurator']:
        flash('Доступ запрещён', 'danger')
        return redirect(url_for('index'))
    
    if current_user.role == 'kurator':
        groups = Group.query.filter_by(kurator_id=current_user.id).all()
    else:
        groups = Group.query.all()
    
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        full_name = request.form['full_name']
        group_id = request.form.get('group_id')
        email = request.form.get('email')
        phone = request.form.get('phone')
        
        if User.query.filter_by(username=username).first():
            flash('Пользователь с таким логином уже существует', 'danger')
            return redirect(url_for('admin.add_student'))
        
        student = User(
            username=username,
            password=generate_password_hash(password),
            role='student',
            full_name=full_name,
            group_id=group_id if group_id else None,
            email=email,
            phone=phone
        )
        db.session.add(student)
        db.session.commit()
        flash(f'Студент {full_name} успешно добавлен', 'success')
        return redirect(url_for('admin.dashboard'))
    
    return render_template('add_student.html', groups=groups)

@bp.route('/delete_group/<int:group_id>')
@login_required
def delete_group(group_id):
    if current_user.role not in ['admin', 'zavuch']:
        flash('Доступ запрещён', 'danger')
        return redirect(url_for('index'))
    
    group = Group.query.get_or_404(group_id)
    
    # Убираем привязку студентов
    User.query.filter_by(group_id=group_id).update({'group_id': None})
    
    # Удаляем оценки студентов этой группы
    students = User.query.filter_by(group_id=group_id).all()
    for student in students:
        Grade.query.filter_by(student_id=student.id).delete()
        Attendance.query.filter_by(student_id=student.id).delete()
    
    # Удаляем домашние задания (через subject)
    subjects = Subject.query.filter_by(group_id=group_id).all()
    for subject in subjects:
        Homework.query.filter_by(subject_id=subject.id).delete()
    
    db.session.delete(group)
    db.session.commit()
    
    flash(f'Группа {group.name} удалена', 'success')
    return redirect(url_for('admin.dashboard'))

@bp.route('/delete_user/<int:user_id>')
@login_required
def delete_user(user_id):
    if current_user.role not in ['admin', 'zavuch']:
        flash('Доступ запрещён', 'danger')
        return redirect(url_for('index'))
    
    user = User.query.get_or_404(user_id)
    
    if user.id == current_user.id:
        flash('Нельзя удалить самого себя', 'danger')
        return redirect(url_for('admin.dashboard'))
    
    if user.role == 'teacher':
        groups = Group.query.filter_by(teacher_id=user.id).all()
        for group in groups:
            User.query.filter_by(group_id=group.id).update({'group_id': None})
            subjects = Subject.query.filter_by(group_id=group.id).all()
            for subject in subjects:
                Homework.query.filter_by(subject_id=subject.id).delete()
            db.session.delete(group)
        
        Grade.query.filter_by(teacher_id=user.id).delete()
        Attendance.query.filter_by(teacher_id=user.id).delete()
        db.session.delete(user)
        flash(f'Преподаватель {user.full_name} удалён', 'success')
        
    elif user.role == 'student':
        Grade.query.filter_by(student_id=user.id).delete()
        Attendance.query.filter_by(student_id=user.id).delete()
        HomeworkSubmission.query.filter_by(student_id=user.id).delete()
        db.session.delete(user)
        flash(f'Студент {user.full_name} удалён', 'success')
    
    else:
        flash('Невозможно удалить этого пользователя', 'danger')
    
    db.session.commit()
    return redirect(url_for('admin.dashboard'))