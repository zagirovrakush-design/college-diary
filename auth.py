from flask import Blueprint, render_template, request, redirect, url_for, flash, session
from flask_login import login_user, logout_user, login_required, current_user
from werkzeug.security import check_password_hash
from models import User, LoginAttempt
from datetime import datetime, timedelta
import re

bp = Blueprint('auth', __name__, url_prefix='/auth')

def get_client_ip():
    """Получение реального IP клиента (с учётом прокси)"""
    if request.headers.get('X-Forwarded-For'):
        return request.headers.get('X-Forwarded-For').split(',')[0]
    return request.remote_addr

@bp.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('index'))
    
    # Очищаем устаревшие записи (старше 24 часов)
    LoginAttempt.cleanup_expired()
    
    # Получаем IP клиента
    client_ip = get_client_ip()
    
    # Проверяем, не заблокирован ли IP
    is_blocked, block_until = LoginAttempt.is_blocked(client_ip)
    if is_blocked:
        remaining = int((block_until - datetime.now()).seconds)
        flash(f'Слишком много попыток входа. Попробуйте через {remaining} секунд.', 'danger')
        return render_template('login.html')
    
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '')
        
        # Базовая валидация
        if not username or not password:
            flash('Заполните все поля', 'danger')
            return render_template('login.html')
        
        # Ограничение длины (защита от DoS)
        if len(username) > 100 or len(password) > 100:
            flash('Недопустимая длина полей', 'danger')
            return render_template('login.html')
        
        # Поиск пользователя (SQLAlchemy ORM защищает от SQL-инъекций)
        user = User.query.filter_by(username=username).first()
        
        if user and check_password_hash(user.password, password):
            # Успешный вход - сбрасываем попытки
            LoginAttempt.reset_for_ip(client_ip)
            login_user(user)
            session.permanent = True
            
            # Перенаправление на предыдущую страницу или на дашборд
            next_page = request.args.get('next')
            if next_page and next_page.startswith('/'):
                return redirect(next_page)
            return redirect(url_for('index'))
        else:
            # Неудачная попытка - сохраняем в БД
            LoginAttempt.increment_attempts(client_ip, username)
            
            # Получаем обновлённый счётчик
            record = LoginAttempt.get_by_ip(client_ip)
            attempts = record.attempts if record else 0
            remaining_attempts = 5 - attempts
            
            if remaining_attempts > 0:
                flash(f'Неверный логин или пароль. Осталось попыток: {remaining_attempts}', 'danger')
            else:
                flash(f'Неверный логин или пароль. IP заблокирован на 5 минут.', 'danger')
    
    return render_template('login.html')

@bp.route('/logout')
@login_required
def logout():
    logout_user()
    flash('Вы успешно вышли из системы', 'info')
    return redirect(url_for('auth.login'))