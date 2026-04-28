'''
This file defines the admin blueprint for the Agriportal application.
'''

from flask import Blueprint, render_template, flash, redirect, url_for, request, current_app
from flask_login import login_required, current_user
from Agriportal.models import db, Farmer, Merchant, Product, Order, Transaction, Dispute, Admin
import razorpay
import json
from datetime import datetime, timedelta
import pandas as pd # For Excel export
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas
from io import BytesIO
from flask import send_file
from functools import wraps # Added for role_required decorator
from Agriportal.models import OrderItem # Added for analytics data

admin = Blueprint('admin', __name__)

def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated or not current_user.is_admin:
            flash('Unauthorized access: Admin privilege required.', 'danger')
            return redirect(url_for('auth.login'))
        return f(*args, **kwargs)
    return decorated_function

def role_required(role):
    def wrapper(fn):
        @wraps(fn)
        def decorated_view(*args, **kwargs):
            if not current_user.is_authenticated or not current_user.is_admin or current_user.role != role:
                flash(f'Unauthorized access: {role} privilege required.', 'danger')
                return redirect(url_for('admin.dashboard'))
            return fn(*args, **kwargs)
        return decorated_view
    return wrapper

@admin.route('/dashboard')
@login_required
@admin_required
def dashboard():
    total_sales = db.session.query(db.func.sum(Order.total_amount)).scalar() or 0
    commission_earned = db.session.query(db.func.sum(Order.commission_amount)).scalar() or 0
    active_farmers = Farmer.query.count()
    active_merchants = Merchant.query.count()
    pending_payouts = Transaction.query.filter_by(payout_status='pending').count()
    pending_products = Product.query.filter_by(approved=False).count()
    open_disputes = Dispute.query.filter_by(status='open').count()

    return render_template('admin_dashboard.html',
                           total_sales=total_sales,
                           commission_earned=commission_earned,
                           active_farmers=active_farmers,
                           active_merchants=active_merchants,
                           pending_payouts=pending_payouts,
                           pending_products=pending_products,
                           open_disputes=open_disputes)

@admin.route('/manage_users')
@login_required
@admin_required
def manage_users():
    farmers = Farmer.query.all()
    merchants = Merchant.query.all()
    return render_template('admin_manage_users.html', farmers=farmers, merchants=merchants)

@admin.route('/approve_farmer/<int:farmer_id>', methods=['POST'])
@login_required
@role_required('Super Admin') # Only Super Admin can approve farmers
def approve_farmer(farmer_id):
    farmer = Farmer.query.get_or_404(farmer_id)
    # Logic to approve farmer (e.g., set an 'is_approved' field)
    flash(f'Farmer {farmer.name} approved.', 'success')
    return redirect(url_for('admin.manage_users'))

@admin.route('/manage_products')
@login_required
@admin_required
def manage_products():
    products = Product.query.all()
    return render_template('admin_manage_products.html', products=products)

@admin.route('/approve_product/<int:product_id>', methods=['POST'])
@login_required
@admin_required
def approve_product(product_id):
    product = Product.query.get_or_404(product_id)
    product.approved = True
    try:
        db.session.commit()
        flash(f'Product {product.name} approved.', 'success')
    except Exception as e:
        flash(f'Error approving product: {e}', 'danger')
        db.session.rollback()
    return redirect(url_for('admin.manage_products'))

@admin.route('/reject_product/<int:product_id>', methods=['POST'])
@login_required
@admin_required
def reject_product(product_id):
    product = Product.query.get_or_404(product_id)
    product.approved = False # Or delete the product
    try:
        db.session.commit()
        flash(f'Product {product.name} rejected.', 'success')
    except Exception as e:
        flash(f'Error rejecting product: {e}', 'danger')
        db.session.rollback()
    return redirect(url_for('admin.manage_products'))

@admin.route('/manage_disputes')
@login_required
@admin_required
def manage_disputes():
    disputes = Dispute.query.all()
    return render_template('admin_manage_disputes.html', disputes=disputes)

@admin.route('/resolve_dispute/<int:dispute_id>', methods=['POST'])
@login_required
@admin_required
def resolve_dispute(dispute_id):
    dispute = Dispute.query.get_or_404(dispute_id)
    dispute.status = 'resolved'
    try:
        db.session.commit()
        flash(f'Dispute {dispute.id} resolved.', 'success')
    except Exception as e:
        flash(f'Error resolving dispute: {e}', 'danger')
        db.session.rollback()
    return redirect(url_for('admin.manage_disputes'))

@admin.route('/settlements')
@login_required
@role_required('Finance Admin') # Only Finance Admin can view settlements
def settlements():
    pending_transactions = Transaction.query.filter_by(payout_status='pending').all()
    return render_template('admin_settlements.html', transactions=pending_transactions)

@admin.route('/payout/<int:transaction_id>', methods=['POST'])
@login_required
@role_required('Finance Admin') # Only Finance Admin can process payouts
def payout(transaction_id):
    transaction = Transaction.query.get_or_404(transaction_id)
    if transaction.payout_status == 'paid':
        flash('This transaction has already been paid.', 'info')
        return redirect(url_for('admin.settlements'))

    farmer = Farmer.query.get(transaction.farmer_id)
    if not farmer or not farmer.razorpay_sub_account_id:
        flash('Farmer sub-account ID not found.', 'danger')
        return redirect(url_for('admin.settlements'))

    client = razorpay.Client(auth=(current_app.config['RAZORPAY_KEY_ID'], current_app.config['RAZORPAY_KEY_SECRET']))
    client.set_app_details("Agriportal", "1.0")

    try:
        payout_amount = int((transaction.amount - transaction.commission) * 100) # in paise
        
        transfer = client.transfer.create({
            "account": farmer.razorpay_sub_account_id,
            "amount": payout_amount,
            "currency": "INR",
            "notes": {
                "farmer_id": farmer.id,
                "transaction_id": transaction.id
            }
        })
        
        transaction.payout_status = 'paid'
        db.session.commit()
        flash(f'Payout of ₹{(payout_amount / 100):.2f} processed for farmer {farmer.name}.', 'success')

    except Exception as e:
        flash(f'Error processing payout: {e}', 'danger')
        db.session.rollback()

    return redirect(url_for('admin.settlements'))

@admin.route('/analytics')
@login_required
@admin_required
def analytics():
    # Total Sales by Month
    monthly_sales = db.session.query(db.func.strftime('%Y-%m', Order.created_at), db.func.sum(Order.total_amount)).group_by(1).order_by(1).all()
    total_sales_labels = [row[0] for row in monthly_sales]
    total_sales_data = [row[1] for row in monthly_sales]

    # Commission Trends by Month
    monthly_commission = db.session.query(db.func.strftime('%Y-%m', Order.created_at), db.func.sum(Order.commission_amount)).group_by(1).order_by(1).all()
    commission_trends_labels = [row[0] for row in monthly_commission]
    commission_trends_data = [row[1] for row in monthly_commission]

    # Top Farmers by Sales
    top_farmers = db.session.query(Farmer.name, db.func.sum(Transaction.amount - Transaction.commission)).join(Transaction).filter(Transaction.payout_status == 'paid').group_by(Farmer.name).order_by(db.func.sum(Transaction.amount - Transaction.commission).desc()).limit(5).all()
    top_farmers_labels = [row[0] for row in top_farmers]
    top_farmers_data = [row[1] for row in top_farmers]

    # Top Products by Quantity Sold
    top_products = db.session.query(Product.name, db.func.sum(OrderItem.quantity)).join(OrderItem).group_by(Product.name).order_by(db.func.sum(OrderItem.quantity).desc()).limit(5).all()
    top_products_labels = [row[0] for row in top_products]
    top_products_data = [row[1] for row in top_products]

    # Sales by Region (Placeholder - requires location data for users/products)
    # For now, let's use dummy data or derive from existing data if possible (e.g., farmer locations)
    region_sales_data = {'labels': ['North', 'South', 'East', 'West'], 'data': [7000, 5000, 3000, 4500]}

    return render_template('admin_analytics.html',
                           total_sales_data=json.dumps({'labels': total_sales_labels, 'data': total_sales_data}),
                           commission_trends_data=json.dumps({'labels': commission_trends_labels, 'data': commission_trends_data}),
                           top_farmers_data=json.dumps({'labels': top_farmers_labels, 'data': top_farmers_data}),
                           top_products_data=json.dumps({'labels': top_products_labels, 'data': top_products_data}),
                           region_sales_data=json.dumps(region_sales_data))

@admin.route('/export_sales_excel')
@login_required
@admin_required
def export_sales_excel():
    orders = Order.query.all()
    data = [{
        'Order ID': order.id,
        'Merchant': order.buyer.name,
        'Total Amount': order.total_amount,
        'Commission Amount': order.commission_amount,
        'Status': order.status,
        'Payment ID': order.razorpay_payment_id,
        'Date': order.created_at.strftime('%Y-%m-%d %H:%M')
    } for order in orders]

    df = pd.DataFrame(data)
    output = BytesIO()
    writer = pd.ExcelWriter(output, engine='xlsxwriter')
    df.to_excel(writer, index=False, sheet_name='Sales Report')
    writer.save()
    output.seek(0)

    return send_file(output, as_attachment=True, download_name='sales_report.xlsx',
                     mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')

@admin.route('/export_sales_pdf')
@login_required
@admin_required
def export_sales_pdf():
    orders = Order.query.all()
    
    buffer = BytesIO()
    p = canvas.Canvas(buffer, pagesize=letter)
    width, height = letter

    p.drawString(100, height - 50, "Sales Report")
    p.drawString(100, height - 70, f"Date: {datetime.now().strftime('%Y-%m-%d %H:%M')}")

    y_position = height - 120
    for order in orders:
        p.drawString(100, y_position, f"Order ID: {order.id}")
        p.drawString(200, y_position, f"Merchant: {order.buyer.name}")
        p.drawString(350, y_position, f"Amount: ₹{order.total_amount:.2f}")
        p.drawString(450, y_position, f"Status: {order.status}")
        y_position -= 20
        if y_position < 50:
            p.showPage()
            y_position = height - 50

    p.save()
    buffer.seek(0)

    return send_file(buffer, as_attachment=True, download_name='sales_report.pdf', mimetype='application/pdf')
