from flask import Blueprint, render_template, flash, redirect, url_for, send_file, Response
from flask_login import login_required, current_user
from models import db, Backup
from datetime import datetime
import os
import subprocess

bp = Blueprint('backup', __name__, url_prefix='/backup')

BACKUP_FOLDER = 'backups'
os.makedirs(BACKUP_FOLDER, exist_ok=True)

# Настройки подключения к PostgreSQL
DB_NAME = 'college_diary'
DB_USER = 'postgres'
DB_PASSWORD = 'l1751sq2233'  # ЗАМЕНИТЕ НА ВАШ ПАРОЛЬ
DB_HOST = 'localhost'
DB_PORT = '5432'

# Укажите полный путь к pg_dump и psql
# Для PostgreSQL 18 (измените версию если нужно)
PG_DUMP_PATH = r'C:\Program Files\PostgreSQL\18\bin\pg_dump.exe'
PSQL_PATH = r'C:\Program Files\PostgreSQL\18\bin\psql.exe'

# Если PostgreSQL другой версии, попробуйте:
# PG_DUMP_PATH = r'C:\Program Files\PostgreSQL\15\bin\pg_dump.exe'
# PG_DUMP_PATH = r'C:\Program Files\PostgreSQL\14\bin\pg_dump.exe'

# Если не сработает, поищите файл pg_dump.exe на диске C:

def admin_required():
    if current_user.role != 'admin':
        flash('Доступ запрещён. Только для администратора.', 'danger')
        return False
    return True

@bp.route('/')
@login_required
def index():
    if current_user.role != 'admin':
        flash('Доступ запрещён', 'danger')
        return redirect(url_for('index'))
    
    backups = Backup.query.order_by(Backup.created_at.desc()).all()
    return render_template('backups.html', backups=backups)

@bp.route('/create')
@login_required
def create():
    if current_user.role != 'admin':
        flash('Доступ запрещён', 'danger')
        return redirect(url_for('index'))
    
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    backup_file = os.path.join(BACKUP_FOLDER, f'diary_backup_{timestamp}.sql')
    
    try:
        # Проверяем существование pg_dump
        if not os.path.exists(PG_DUMP_PATH):
            raise Exception(f"pg_dump не найден по пути: {PG_DUMP_PATH}")
        
        cmd = [
            PG_DUMP_PATH,
            '-h', DB_HOST,
            '-p', DB_PORT,
            '-U', DB_USER,
            '-d', DB_NAME,
            '-f', backup_file,
            '--no-owner',
            '--no-privileges',
            '--clean',
            '--if-exists'
        ]
        
        env = os.environ.copy()
        env['PGPASSWORD'] = DB_PASSWORD
        
        result = subprocess.run(cmd, env=env, capture_output=True, text=True, encoding='utf-8', errors='ignore')
        
        if result.returncode != 0:
            raise Exception(f"Ошибка pg_dump: {result.stderr}")
        
        backup = Backup(
            filename=backup_file,
            size=os.path.getsize(backup_file),
            created_by=current_user.id
        )
        db.session.add(backup)
        db.session.commit()
        
        flash(f'Резервная копия PostgreSQL создана: {os.path.basename(backup_file)}', 'success')
        
    except Exception as e:
        flash(f'Ошибка при создании резервной копии: {str(e)}', 'danger')
        print(f"Backup error: {e}")
    
    return redirect(url_for('backup.index'))

@bp.route('/download/<int:backup_id>')
@login_required
def download(backup_id):
    if current_user.role != 'admin':
        flash('Доступ запрещён', 'danger')
        return redirect(url_for('index'))
    
    backup = Backup.query.get_or_404(backup_id)
    
    if not os.path.exists(backup.filename):
        flash('Файл резервной копии не найден', 'danger')
        return redirect(url_for('backup.index'))
    
    return send_file(
        backup.filename, 
        as_attachment=True,
        download_name=os.path.basename(backup.filename)
    )

@bp.route('/restore/<int:backup_id>')
@login_required
def restore(backup_id):
    if current_user.role != 'admin':
        flash('Только администратор может восстанавливать базу данных', 'danger')
        return redirect(url_for('index'))
    
    backup = Backup.query.get_or_404(backup_id)
    
    if not os.path.exists(backup.filename):
        flash('Файл резервной копии не найден', 'danger')
        return redirect(url_for('backup.index'))
    
    try:
        if not os.path.exists(PSQL_PATH):
            raise Exception(f"psql не найден по пути: {PSQL_PATH}")
        
        cmd = [
            PSQL_PATH,
            '-h', DB_HOST,
            '-p', DB_PORT,
            '-U', DB_USER,
            '-d', DB_NAME,
            '-f', backup.filename
        ]
        
        env = os.environ.copy()
        env['PGPASSWORD'] = DB_PASSWORD
        
        result = subprocess.run(cmd, env=env, capture_output=True, text=True, encoding='utf-8', errors='ignore')
        
        if result.returncode != 0:
            raise Exception(f"Ошибка psql: {result.stderr}")
        
        flash('База данных успешно восстановлена!', 'success')
        
    except Exception as e:
        flash(f'Ошибка при восстановлении: {str(e)}', 'danger')
        print(f"Restore error: {e}")
    
    return redirect(url_for('backup.index'))

@bp.route('/delete/<int:backup_id>')
@login_required
def delete(backup_id):
    if current_user.role != 'admin':
        flash('Доступ запрещён', 'danger')
        return redirect(url_for('index'))
    
    backup = Backup.query.get_or_404(backup_id)
    
    if os.path.exists(backup.filename):
        os.remove(backup.filename)
    
    db.session.delete(backup)
    db.session.commit()
    
    flash('Резервная копия удалена', 'success')
    return redirect(url_for('backup.index'))