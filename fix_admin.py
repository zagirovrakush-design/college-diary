# fix_admin.py
from app import app
from models import db, User
from werkzeug.security import generate_password_hash

with app.app_context():
    # Проверяем, существует ли админ
    admin = User.query.filter_by(username='admin').first()
    
    if admin:
        print(f"✅ Админ уже существует: {admin.username}")
        print(f"   ID: {admin.id}, пароль: admin123")
    else:
        # Создаём админа только если его нет
        admin = User(
            username='admin',
            password=generate_password_hash('admin123'),
            role='admin',
           full_name='Системный Администратор'
        )
        db.session.add(admin)
        db.session.commit()
        print("✅ Администратор создан!")
        print("   Логин: admin, пароль: admin123")
    
    # Проверяем преподавателя
    teacher = User.query.filter_by(username='ivanov').first()
    if not teacher:
        teacher = User(
            username='ivanov',
            password=generate_password_hash('pass'),
            role='teacher',
            full_name='Иванов Иван Иванович'
        )
        db.session.add(teacher)
        db.session.commit()
        print("✅ Преподаватель ivanov создан (пароль: pass)")
    else:
        print("✅ Преподаватель ivanov уже существует")