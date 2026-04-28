'''
This file defines the database models for the Agriportal application.
'''

from flask_sqlalchemy import SQLAlchemy
from datetime import datetime
from flask_login import UserMixin

db = SQLAlchemy()

class Farmer(db.Model, UserMixin):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    phone = db.Column(db.String(20), nullable=False)
    password = db.Column(db.String(60), nullable=False)
    bank_account = db.Column(db.String(100), nullable=True)
    razorpay_sub_account_id = db.Column(db.String(100), nullable=True)
    products = db.relationship('Product', backref='seller', lazy=True)
    transactions = db.relationship('Transaction', backref='farmer', lazy=True)

    def get_id(self):
        return str(self.id)

    @property
    def is_farmer(self):
        return True

    @property
    def is_merchant(self):
        return False

    @property
    def is_admin(self):
        return False

class Merchant(db.Model, UserMixin):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    phone = db.Column(db.String(20), nullable=False)
    password = db.Column(db.String(60), nullable=False)
    orders = db.relationship('Order', backref='buyer', lazy=True)
    transactions = db.relationship('Transaction', backref='merchant', lazy=True)

    def get_id(self):
        return str(self.id)

    @property
    def is_farmer(self):
        return False

    @property
    def is_merchant(self):
        return True

    @property
    def is_admin(self):
        return False

class Admin(db.Model, UserMixin):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password = db.Column(db.String(60), nullable=False)
    role = db.Column(db.String(50), nullable=False, default='Support Admin') # Super Admin, Finance Admin, Support Admin

    def get_id(self):
        return str(self.id)

    @property
    def is_farmer(self):
        return False

    @property
    def is_merchant(self):
        return False

    @property
    def is_admin(self):
        return True

class Product(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    farmer_id = db.Column(db.Integer, db.ForeignKey('farmer.id'), nullable=False)
    name = db.Column(db.String(100), nullable=False)
    description = db.Column(db.Text, nullable=True)
    price = db.Column(db.Float, nullable=False)
    stock = db.Column(db.Integer, nullable=False)
    image = db.Column(db.String(100), nullable=True)
    approved = db.Column(db.Boolean, default=False)
    category = db.Column(db.String(50), nullable=True) # New field for product category
    order_items = db.relationship('OrderItem', backref='product', lazy=True)

class Order(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    merchant_id = db.Column(db.Integer, db.ForeignKey('merchant.id'), nullable=False)
    total_amount = db.Column(db.Float, nullable=False)
    commission_amount = db.Column(db.Float, nullable=False)
    status = db.Column(db.String(50), default='pending') # pending, shipped, delivered, cancelled
    razorpay_payment_id = db.Column(db.String(100), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    order_items = db.relationship('OrderItem', backref='order', lazy=True)
    transactions = db.relationship('Transaction', backref='order', lazy=True)
    disputes = db.relationship('Dispute', backref='order', lazy=True)

class OrderItem(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    order_id = db.Column(db.Integer, db.ForeignKey('order.id'), nullable=False)
    product_id = db.Column(db.Integer, db.ForeignKey('product.id'), nullable=False)
    quantity = db.Column(db.Integer, nullable=False)
    price = db.Column(db.Float, nullable=False)

class Transaction(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    order_id = db.Column(db.Integer, db.ForeignKey('order.id'), nullable=False)
    farmer_id = db.Column(db.Integer, db.ForeignKey('farmer.id'), nullable=False)
    merchant_id = db.Column(db.Integer, db.ForeignKey('merchant.id'), nullable=False)
    amount = db.Column(db.Float, nullable=False)
    commission = db.Column(db.Float, nullable=False)
    payout_status = db.Column(db.String(50), default='pending') # pending, paid, failed
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class Dispute(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    order_id = db.Column(db.Integer, db.ForeignKey('order.id'), nullable=False)
    raised_by = db.Column(db.String(50), nullable=False) # farmer, merchant
    description = db.Column(db.Text, nullable=False)
    status = db.Column(db.String(50), default='open') # open, resolved, closed
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
