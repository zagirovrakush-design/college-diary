# migrate_db.py
from app import app
from models import db
import sqlite3

with app.app_context():
    conn = sqlite3.connect('instance/diary.db')
    cursor = conn.cursor()
    
    # Проверяем, существует ли колонка grade_type
    cursor.execute("PRAGMA table_info(grade)")
    columns = [column[1] for column in cursor.fetchall()]
    
    if 'grade_type' not in columns:
        print("Добавляем колонку grade_type...")
        cursor.execute("ALTER TABLE grade ADD COLUMN grade_type VARCHAR(20) DEFAULT 'practice'")
        print("✅ Колонка grade_type добавлена")
    else:
        print("Колонка grade_type уже существует")
    
    conn.commit()
    conn.close()
    print("Миграция завершена!")