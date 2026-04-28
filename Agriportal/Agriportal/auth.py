'''
This file defines the authentication blueprint for the Agriportal application.
'''

from flask import Blueprint, render_template, redirect, url_for, flash, request
from flask_login import login_user, logout_user, login_required, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from Agriportal.models import db, Farmer, Merchant, Admin

auth = Blueprint('auth', __name__)

@auth.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        if current_user.is_farmer:
            return redirect(url_for('farmer.dashboard'))
        elif current_user.is_merchant:
            return redirect(url_for('merchant.dashboard'))
        elif current_user.is_admin:
            return redirect(url_for('admin.dashboard'))

    if request.method == 'POST':
        email = request.form.get('email')
        password = request.form.get('password')
        role = request.form.get('role')

        user = None
        if role == 'farmer':
            user = Farmer.query.filter_by(email=email).first()
        elif role == 'merchant':
            user = Merchant.query.filter_by(email=email).first()
        elif role == 'admin':
            user = Admin.query.filter_by(email=email).first()

        if not user or not check_password_hash(user.password, password):
            flash('Please check your login details and try again.', 'danger')
            return redirect(url_for('auth.login'))
        else:
            login_user(user)
            print(f"DEBUG: Logged in user: {user.email}, Role from form: {role}")
            print(f"DEBUG: user.is_farmer: {user.is_farmer}, user.is_merchant: {user.is_merchant}, user.is_admin: {user.is_admin}")
            # Redirect based on the role selected during login
            if role == 'farmer':
                return redirect(url_for('farmer.dashboard'))
            elif role == 'merchant':
                return redirect(url_for('merchant.dashboard'))
            elif role == 'admin':
                return redirect(url_for('admin.dashboard'))
            else:
                # Fallback in case role is not recognized (should not happen with form validation)
                return redirect(url_for('auth.login'))
    
    return render_template('login.html')

@auth.route('/register', methods=['GET', 'POST'])
def register():
    if current_user.is_authenticated:
        if current_user.is_farmer:
            return redirect(url_for('farmer.dashboard'))
        elif current_user.is_merchant:
            return redirect(url_for('merchant.dashboard'))
        elif current_user.is_admin:
            return redirect(url_for('admin.dashboard'))

    if request.method == 'POST':
        name = request.form.get('name')
        email = request.form.get('email')
        phone = request.form.get('phone')
        password = request.form.get('password')
        confirm_password = request.form.get('confirm_password')
        role = request.form.get('role')

        if password != confirm_password:
            flash('Passwords do not match.', 'danger')
            return redirect(url_for('auth.register'))

        hashed_password = generate_password_hash(password, method='pbkdf2:sha256')

        if role == 'farmer':
            new_user = Farmer(name=name, email=email, phone=phone, password=hashed_password)
        elif role == 'merchant':
            new_user = Merchant(name=name, email=email, phone=phone, password=hashed_password)
        else:
            flash('Invalid role selected.', 'danger')
            return redirect(url_for('auth.register'))

        try:
            db.session.add(new_user)
            db.session.commit()
            flash('Account created successfully! Please login.', 'success')
            return redirect(url_for('auth.login'))
        except Exception as e:
            flash(f'Error creating account: {e}', 'danger')
            db.session.rollback()
            return redirect(url_for('auth.register'))
    
    return render_template('register.html')

@auth.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('auth.login'))
