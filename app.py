import os
from flask import Flask, redirect, url_for, send_from_directory
from flask_login import LoginManager, current_user
from werkzeug.security import generate_password_hash
from models import db, User, Group, Subject
import auth, teacher, student, admin, profile, attendance, homework, backup, journal
import socket

app = Flask(__name__)

# Настройки из переменных окружения
app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'secret-key-change-in-production')
app.config['SQLALCHEMY_DATABASE_URI'] = os.environ.get('DATABASE_URL', 'postgresql://postgres:l1751sq2233@localhost:5432/college_diary')
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['SQLALCHEMY_ENGINE_OPTIONS'] = {
    'pool_size': 10,
    'pool_recycle': 3600,
    'pool_pre_ping': True,
}
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024

# Безопасность сессий
app.config['SESSION_COOKIE_HTTPONLY'] = True
app.config['SESSION_COOKIE_SAMESITE'] = 'Lax'

# Создаём необходимые папки
os.makedirs('uploads', exist_ok=True)
os.makedirs('uploads/homework', exist_ok=True)
os.makedirs('backups', exist_ok=True)

db.init_app(app)
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'

@login_manager.user_loader
def load_user(user_id):
    return db.session.get(User, int(user_id))

# Регистрация blueprint'ов
app.register_blueprint(auth.bp)
app.register_blueprint(teacher.bp)
app.register_blueprint(student.bp)
app.register_blueprint(admin.bp)
app.register_blueprint(profile.bp)
app.register_blueprint(attendance.bp)
app.register_blueprint(homework.bp)
app.register_blueprint(backup.bp)
app.register_blueprint(journal.bp)

@app.route('/uploads/<path:filename>')
def uploaded_file(filename):
    return send_from_directory('uploads', filename)

@app.route('/')
def index():
    if current_user.is_authenticated:
        if current_user.role == 'admin':
            return redirect(url_for('admin.dashboard'))
        elif current_user.role in ['zavuch', 'kurator']:
            return redirect(url_for('admin.dashboard'))
        elif current_user.role == 'teacher':
            return redirect(url_for('teacher.dashboard'))
        else:
            return redirect(url_for('student.dashboard'))
    return redirect(url_for('auth.login'))

@app.errorhandler(413)
def too_large(e):
    from flask import flash, request
    flash('Файл слишком большой. Максимальный размер 16MB', 'danger')
    return redirect(request.url)

def init_db():
    with app.app_context():
        db.create_all()
        
        if User.query.count() == 0:
            print("🔄 Создание начальных данных...")
            
            admin_user = User(
                username='admin',
                password=generate_password_hash('admin123'),
                role='admin',
                full_name='Системный Администратор',
                email='admin@college.ru'
            )
            db.session.add(admin_user)
            
            zavuch_user = User(
                username='zavuch',
                password=generate_password_hash('zavuch123'),
                role='zavuch',
                full_name='Заведующий учебной частью',
                email='zavuch@college.ru'
            )
            db.session.add(zavuch_user)
            
            kurator_user = User(
                username='kurator',
                password=generate_password_hash('kurator123'),
                role='kurator',
                full_name='Петрова Мария Ивановна',
                email='kurator@college.ru'
            )
            db.session.add(kurator_user)
            
            teacher_user = User(
                username='ivanov',
                password=generate_password_hash('pass'),
                role='teacher',
                full_name='Иванов Иван Иванович',
                email='ivanov@college.ru'
            )
            db.session.add(teacher_user)
            
            db.session.commit()
            
            teacher = User.query.filter_by(username='ivanov').first()
            kurator = User.query.filter_by(username='kurator').first()
            
            if teacher:
                group = Group(name='П-101', teacher_id=teacher.id, kurator_id=kurator.id if kurator else None)
                db.session.add(group)
                db.session.commit()
                
                subjects_data = ['Программирование', 'Базы данных', 'WEB-разработка', 'ООП', 'Алгоритмы']
                for subject_name in subjects_data:
                    subject = Subject(name=subject_name, teacher_id=teacher.id, group_id=group.id)
                    db.session.add(subject)
                db.session.commit()
                
                students_data = [
                    ('petrov', 'pass', 'Петров Петр Петрович'),
                    ('sidorov', 'pass', 'Сидоров Сидор Сидорович'),
                    ('ivanova', 'pass', 'Иванова Анна Сергеевна'),
                    ('smirnov', 'pass', 'Смирнов Алексей Владимирович'),
                    ('kozlov', 'pass', 'Козлов Дмитрий Андреевич')
                ]
                
                for username, password, full_name in students_data:
                    student = User(
                        username=username,
                        password=generate_password_hash(password),
                        role='student',
                        full_name=full_name,
                        group_id=group.id
                    )
                    db.session.add(student)
                db.session.commit()
            
            print("✅ Начальные данные созданы!")
        
        print("=" * 50)
        print("✅ БАЗА ДАННЫХ POSTGRESQL ГОТОВА К РАБОТЕ!")
        print("=" * 50)
        print("АДМИН: admin / admin123")
        print("ЗАВУЧ: zavuch / zavuch123")
        print("КУРАТОР: kurator / kurator123")
        print("ПРЕПОДАВАТЕЛЬ: ivanov / pass")
        print("СТУДЕНТЫ: petrov / pass, sidorov / pass, ivanova / pass, smirnov / pass, kozlov / pass")
        print("=" * 50)

if __name__ == '__main__':
    init_db()
    app.run(debug=False, host='0.0.0.0', port=8080)