from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin
from datetime import datetime, timedelta  # <--- ДОБАВЛЕН timedelta

db = SQLAlchemy()

class User(UserMixin, db.Model):
    __tablename__ = 'user'
    
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password = db.Column(db.String(200), nullable=False)
    role = db.Column(db.String(20), nullable=False)
    full_name = db.Column(db.String(100), nullable=False)
    group_id = db.Column(db.Integer, db.ForeignKey('group.id'), nullable=True)
    email = db.Column(db.String(100), nullable=True)
    phone = db.Column(db.String(20), nullable=True)
    avatar = db.Column(db.String(200), nullable=True)
    theme = db.Column(db.String(10), default='light')
    
    # Отношения
    group = db.relationship('Group', foreign_keys=[group_id], backref='students')

class Group(db.Model):
    __tablename__ = 'group'
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(50), unique=True, nullable=False)
    teacher_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    kurator_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=True)
    
    teacher = db.relationship('User', foreign_keys=[teacher_id], backref='groups_taught')
    kurator = db.relationship('User', foreign_keys=[kurator_id], backref='groups_kurator')

class Subject(db.Model):
    __tablename__ = 'subject'
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    teacher_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    group_id = db.Column(db.Integer, db.ForeignKey('group.id'), nullable=False)
    
    teacher = db.relationship('User', backref='subjects')
    group = db.relationship('Group', backref='subjects')

class Grade(db.Model):
    __tablename__ = 'grade'
    
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    teacher_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    subject_id = db.Column(db.Integer, db.ForeignKey('subject.id'), nullable=False)
    value = db.Column(db.String(10), nullable=False)
    comment = db.Column(db.String(200))
    date = db.Column(db.Date, nullable=False, default=datetime.utcnow)
    topic = db.Column(db.String(200), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    student = db.relationship('User', foreign_keys=[student_id], backref='grades')
    teacher = db.relationship('User', foreign_keys=[teacher_id])
    subject = db.relationship('Subject', backref='grades')

class Attendance(db.Model):
    __tablename__ = 'attendance'
    
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    date = db.Column(db.Date, nullable=False)
    status = db.Column(db.String(20), nullable=False)
    subject_id = db.Column(db.Integer, db.ForeignKey('subject.id'), nullable=False)
    teacher_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    comment = db.Column(db.String(200))
    
    student = db.relationship('User', foreign_keys=[student_id])
    teacher = db.relationship('User', foreign_keys=[teacher_id])
    subject = db.relationship('Subject', backref='attendances')

class Homework(db.Model):
    __tablename__ = 'homework'
    
    id = db.Column(db.Integer, primary_key=True)
    subject_id = db.Column(db.Integer, db.ForeignKey('subject.id'), nullable=False)
    teacher_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    description = db.Column(db.Text, nullable=False)
    deadline = db.Column(db.Date, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    file_path = db.Column(db.String(200), nullable=True)
    
    subject = db.relationship('Subject', backref='homeworks')
    teacher = db.relationship('User', foreign_keys=[teacher_id])

class HomeworkSubmission(db.Model):
    __tablename__ = 'homework_submission'
    
    id = db.Column(db.Integer, primary_key=True)
    homework_id = db.Column(db.Integer, db.ForeignKey('homework.id'), nullable=False)
    student_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    submitted_at = db.Column(db.DateTime, default=datetime.utcnow)
    file_path = db.Column(db.String(200), nullable=True)
    comment = db.Column(db.Text)
    grade = db.Column(db.Integer, nullable=True)
    teacher_comment = db.Column(db.Text)
    
    homework = db.relationship('Homework', backref='submissions')
    student = db.relationship('User', foreign_keys=[student_id])

class Backup(db.Model):
    __tablename__ = 'backup'
    
    id = db.Column(db.Integer, primary_key=True)
    filename = db.Column(db.String(200), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    size = db.Column(db.Integer, nullable=False)
    created_by = db.Column(db.Integer, db.ForeignKey('user.id'))

# Новая модель для отслеживания попыток входа (защита от перебора)
class LoginAttempt(db.Model):
    __tablename__ = 'login_attempt'
    
    id = db.Column(db.Integer, primary_key=True)
    ip = db.Column(db.String(45), nullable=False)  # IPv6 тоже поддерживает
    username = db.Column(db.String(80), nullable=True)  # какой логин пытались использовать
    attempts = db.Column(db.Integer, default=1)
    block_until = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    @classmethod
    def get_by_ip(cls, ip):
        """Получить запись о попытках по IP"""
        return cls.query.filter_by(ip=ip).first()
    
    @classmethod
    def increment_attempts(cls, ip, username=None):
        """Увеличить счётчик попыток для IP"""
        from app import db  # <--- ДОБАВЛЕН ИМПОРТ
        record = cls.get_by_ip(ip)
        if record:
            record.attempts += 1
            if record.attempts >= 5:
                # Блокируем на 5 минут
                record.block_until = datetime.now() + timedelta(minutes=5)
            record.updated_at = datetime.now()
        else:
            record = cls(
                ip=ip,
                username=username,
                attempts=1
            )
            db.session.add(record)
        db.session.commit()
        return record
    
    @classmethod
    def reset_for_ip(cls, ip):
        """Сбросить попытки для IP при успешном входе"""
        record = cls.get_by_ip(ip)
        if record:
            db.session.delete(record)
            db.session.commit()
            return True
        return False
    
    @classmethod
    def is_blocked(cls, ip):
        """Проверить, заблокирован ли IP"""
        record = cls.get_by_ip(ip)
        if record and record.block_until and datetime.now() < record.block_until:
            return True, record.block_until
        return False, None
    
    @classmethod
    def cleanup_expired(cls):
        """Очистка устаревших записей (старше 24 часов)"""
        cutoff = datetime.now() - timedelta(hours=24)
        cls.query.filter(cls.created_at < cutoff).delete()
        db.session.commit()