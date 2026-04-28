'''
This file defines the farmer blueprint for the Agriportal application.
'''

from flask import Blueprint, render_template, flash, redirect, url_for, request, current_app
from flask_login import login_required, current_user
from Agriportal.models import db, Product, Farmer, Order, OrderItem, Transaction
from werkzeug.utils import secure_filename
import os
from flask_mail import Message
from Agriportal import mail

farmer = Blueprint('farmer', __name__)

@farmer.route('/dashboard')
@login_required
def dashboard():
    if not current_user.is_farmer:
        flash('Unauthorized access.', 'danger')
        return redirect(url_for('auth.login'))
    
    products = Product.query.filter_by(farmer_id=current_user.id).all()
    return render_template('farmer_dashboard.html', products=products)

@farmer.route('/add_product', methods=['GET', 'POST'])
@login_required
def add_product():
    if not current_user.is_farmer:
        flash('Unauthorized access.', 'danger')
        return redirect(url_for('auth.login'))
    
    if request.method == 'POST':
        name = request.form.get('name')
        description = request.form.get('description')
        price = float(request.form.get('price'))
        stock = int(request.form.get('stock'))
        category = request.form.get('category') # New field
        image = request.files.get('image')

        image_filename = None
        if image and image.filename:
            filename = secure_filename(image.filename)
            image_path = os.path.join(current_app.root_path, 'static/images', filename)
            image.save(image_path)
            image_filename = filename

        new_product = Product(
            farmer_id=current_user.id,
            name=name,
            description=description,
            price=price,
            stock=stock,
            image=image_filename,
            category=category # New field
        )

        try:
            db.session.add(new_product)
            db.session.commit()
            flash('Product added successfully! Waiting for admin approval.', 'success')
            return redirect(url_for('farmer.dashboard'))
        except Exception as e:
            flash(f'Error adding product: {e}', 'danger')
            db.session.rollback()

    return render_template('add_product.html')

@farmer.route('/edit_product/<int:product_id>', methods=['GET', 'POST'])
@login_required
def edit_product(product_id):
    if not current_user.is_farmer:
        flash('Unauthorized access.', 'danger')
        return redirect(url_for('auth.login'))

    product = Product.query.get_or_404(product_id)
    if product.farmer_id != current_user.id:
        flash('Unauthorized access.', 'danger')
        return redirect(url_for('farmer.dashboard'))

    if request.method == 'POST':
        product.name = request.form.get('name')
        product.description = request.form.get('description')
        product.price = float(request.form.get('price'))
        product.stock = int(request.form.get('stock'))
        product.category = request.form.get('category') # New field
        
        image = request.files.get('image')
        if image and image.filename:
            filename = secure_filename(image.filename)
            image_path = os.path.join(current_app.root_path, 'static/images', filename)
            image.save(image_path)
            product.image = filename

        try:
            db.session.commit()
            flash('Product updated successfully!', 'success')
            return redirect(url_for('farmer.dashboard'))
        except Exception as e:
            flash(f'Error updating product: {e}', 'danger')
            db.session.rollback()

    return render_template('edit_product.html', product=product)

@farmer.route('/delete_product/<int:product_id>', methods=['POST'])
@login_required
def delete_product(product_id):
    if not current_user.is_farmer:
        flash('Unauthorized access.', 'danger')
        return redirect(url_for('auth.login'))

    product = Product.query.get_or_404(product_id)
    if product.farmer_id != current_user.id:
        flash('Unauthorized access.', 'danger')
        return redirect(url_for('farmer.dashboard'))

    try:
        # Delete image file if exists
        if product.image:
            image_path = os.path.join(current_app.root_path, 'static/images', product.image)
            if os.path.exists(image_path):
                os.remove(image_path)

        db.session.delete(product)
        db.session.commit()
        flash('Product deleted successfully!', 'success')
    except Exception as e:
        flash(f'Error deleting product: {e}', 'danger')
        db.session.rollback()

    return redirect(url_for('farmer.dashboard'))

@farmer.route('/sales_earnings')
@login_required
def sales_earnings():
    if not current_user.is_farmer:
        flash('Unauthorized access.', 'danger')
        return redirect(url_for('auth.login'))

    orders = Order.query.join(OrderItem).join(Product).filter(Product.farmer_id == current_user.id).all()
    total_sales = sum(order.total_amount for order in orders)
    total_earnings = sum(t.amount - t.commission for t in Transaction.query.filter_by(farmer_id=current_user.id, payout_status='paid').all())
    pending_payouts = sum(t.amount - t.commission for t in Transaction.query.filter_by(farmer_id=current_user.id, payout_status='pending').all())

    return render_template('farmer_sales_earnings.html', 
                           total_sales=total_sales,
                           total_earnings=total_earnings,
                           pending_payouts=pending_payouts,
                           orders=orders)

def send_low_stock_alert(product_name, current_stock, farmer_email):
    msg = Message('Low Stock Alert!', sender=current_app.config['MAIL_USERNAME'], recipients=[farmer_email])
    msg.body = f'Your product {product_name} is running low on stock. Current stock: {current_stock}. Please replenish soon!'
    mail.send(msg)

# Example of how to integrate low stock alert (e.g., after an order is placed)
# This would ideally be triggered by an event listener or a daily cron job
# For demonstration purposes, we can add a check when a product stock changes
