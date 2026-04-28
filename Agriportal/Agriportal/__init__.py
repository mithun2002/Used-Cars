'''
This file initializes the Flask application.
'''

from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin, LoginManager
from Agriportal.models import db, Farmer, Merchant, Admin
import os
from flask_mail import Mail

login_manager = LoginManager()
login_manager.login_view = 'auth.login' # Assuming an 'auth' blueprint for login

@login_manager.user_loader
def load_user(user_id):
    user = Farmer.query.get(int(user_id))
    if user: return user
    user = Merchant.query.get(int(user_id))
    if user: return user
    user = Admin.query.get(int(user_id))
    if user: return user
    return None

mail = Mail()

def create_app():
    app = Flask(__name__)
    app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'your_secret_key') # Using environment variable
    app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///agriportal.db'
    app.config['RAZORPAY_KEY_ID'] = os.environ.get('RAZORPAY_KEY_ID')
    app.config['RAZORPAY_KEY_SECRET'] = os.environ.get('RAZORPAY_KEY_SECRET')
    app.config['RAZORPAY_ACCOUNT_ID'] = os.environ.get('RAZORPAY_ACCOUNT_ID') # Main account ID for Route API

    # Flask-Mail configuration
    app.config['MAIL_SERVER'] = 'smtp.googlemail.com'
    app.config['MAIL_PORT'] = 587
    app.config['MAIL_USE_TLS'] = True
    app.config['MAIL_USERNAME'] = os.environ.get('EMAIL_USER')
    app.config['MAIL_PASSWORD'] = os.environ.get('EMAIL_PASS')

    db.init_app(app)
    login_manager.init_app(app)
    mail.init_app(app)

    from Agriportal.auth import auth as auth_blueprint
    app.register_blueprint(auth_blueprint)

    from Agriportal.farmer import farmer as farmer_blueprint
    from Agriportal.merchant import merchant as merchant_blueprint
    from Agriportal.admin import admin as admin_blueprint
    
    app.register_blueprint(farmer_blueprint, url_prefix='/farmer')
    app.register_blueprint(merchant_blueprint, url_prefix='/merchant')
    app.register_blueprint(admin_blueprint, url_prefix='/admin')

    # Create database tables if they don't exist
    with app.app_context():
        db.create_all()

    return app
