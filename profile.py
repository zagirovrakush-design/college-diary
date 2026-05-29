from flask import Blueprint, render_template, request, redirect, url_for, flash, session
from flask_login import login_required, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from models import db

bp = Blueprint('profile', __name__, url_prefix='/profile')

@bp.route('/')
@login_required
def index():
    return render_template('profile.html')

@bp.route('/change_password', methods=['POST'])
@login_required
def change_password():
    old_password = request.form['old_password']
    new_password = request.form['new_password']
    confirm_password = request.form['confirm_password']
    
    if not check_password_hash(current_user.password, old_password):
        flash('Неверный текущий пароль', 'danger')
        return redirect(url_for('profile.index'))
    
    if new_password != confirm_password:
        flash('Новые пароли не совпадают', 'danger')
        return redirect(url_for('profile.index'))
    
    if len(new_password) < 4:
        flash('Пароль должен содержать минимум 4 символа', 'danger')
        return redirect(url_for('profile.index'))
    
    current_user.password = generate_password_hash(new_password)
    db.session.commit()
    
    flash('Пароль успешно изменён!', 'success')
    return redirect(url_for('profile.index'))

@bp.route('/update_profile', methods=['POST'])
@login_required
def update_profile():
    current_user.email = request.form.get('email')
    current_user.phone = request.form.get('phone')
    db.session.commit()
    
    flash('Профиль обновлён!', 'success')
    return redirect(url_for('profile.index'))

@bp.route('/toggle_theme')
@login_required
def toggle_theme():
    current_user.theme = 'dark' if current_user.theme == 'light' else 'light'
    db.session.commit()
    session['theme'] = current_user.theme
    return redirect(request.referrer or url_for('index'))