'''
This file defines the merchant blueprint for the Agriportal application.
'''

from flask import Blueprint, render_template, flash, redirect, url_for, request, current_app, session
from flask_login import login_required, current_user
from Agriportal.models import db, Product, Merchant, Order, OrderItem, Transaction, Dispute, Farmer
import razorpay
import json
from datetime import datetime
from flask_mail import Message
from Agriportal import mail

merchant = Blueprint('merchant', __name__)

@merchant.route('/dashboard')
@login_required
def dashboard():
    if not current_user.is_merchant:
        flash('Unauthorized access.', 'danger')
        return redirect(url_for('auth.login'))
    
    query = request.args.get('query', '')
    category = request.args.get('category', '')
    min_price = request.args.get('min_price', type=float)
    max_price = request.args.get('max_price', type=float)

    products_query = Product.query.filter_by(approved=True)

    if query:
        products_query = products_query.filter(Product.name.ilike(f'%{query}%') | Product.description.ilike(f'%{query}%'))
    if category:
        products_query = products_query.filter_by(category=category) 
    if min_price is not None:
        products_query = products_query.filter(Product.price >= min_price)
    if max_price is not None:
        products_query = products_query.filter(Product.price <= max_price)

    products = products_query.all()
    categories = db.session.query(Product.category).distinct().all()
    categories = [cat[0] for cat in categories if cat[0]]

    return render_template('merchant_dashboard.html', products=products, query=query, 
                           selected_category=category, min_price=min_price, max_price=max_price,
                           categories=categories)

@merchant.route('/product/<int:product_id>')
@login_required
def view_product(product_id):
    if not current_user.is_merchant:
        flash('Unauthorized access.', 'danger')
        return redirect(url_for('auth.login'))
    product = Product.query.get_or_404(product_id)
    return render_template('product_detail.html', product=product)

@merchant.route('/add_to_cart/<int:product_id>', methods=['POST'])
@login_required
def add_to_cart(product_id):
    if not current_user.is_merchant:
        flash('Unauthorized access.', 'danger')
        return redirect(url_for('auth.login'))
    
    product = Product.query.get_or_404(product_id)
    quantity = int(request.form.get('quantity', 1))

    if quantity > product.stock:
        flash(f'Not enough stock for {product.name}. Available: {product.stock}', 'danger')
        return redirect(url_for('merchant.dashboard'))

    if 'cart' not in session:
        session['cart'] = []

    found_item = False
    for item in session['cart']:
        if item['product_id'] == product_id:
            item['quantity'] += quantity
            found_item = True
            break
    if not found_item:
        session['cart'].append({'product_id': product_id, 'quantity': quantity})

    flash(f'{quantity} of {product.name} added to cart.', 'success')
    return redirect(url_for('merchant.dashboard')) 

@merchant.route('/cart')
@login_required
def view_cart():
    if not current_user.is_merchant:
        flash('Unauthorized access.', 'danger')
        return redirect(url_for('auth.login'))

    cart_items_display = []
    total_amount = 0
    if 'cart' in session and session['cart']:
        for item in session['cart']:
            product = Product.query.get(item['product_id'])
            if product:
                cart_items_display.append({'product': product, 'quantity': item['quantity']})
                total_amount += product.price * item['quantity']
    return render_template('cart.html', cart_items=cart_items_display, total_amount=total_amount)

@merchant.route('/update_cart/<int:product_id>', methods=['POST'])
@login_required
def update_cart(product_id):
    if not current_user.is_merchant:
        flash('Unauthorized access.', 'danger')
        return redirect(url_for('auth.login'))
    
    if 'cart' not in session:
        session['cart'] = []

    new_quantity = int(request.form.get('quantity', 0))
    product = Product.query.get_or_404(product_id)

    for item in session['cart']:
        if item['product_id'] == product_id:
            if new_quantity == 0:
                session['cart'].remove(item)
                flash(f'{product.name} removed from cart.', 'success')
            elif new_quantity > product.stock:
                flash(f'Not enough stock for {product.name}. Available: {product.stock}', 'danger')
            else:
                item['quantity'] = new_quantity
                flash(f'{product.name} quantity updated.', 'success')
            break
    
    return redirect(url_for('merchant.view_cart'))

@merchant.route('/checkout', methods=['GET', 'POST'])
@login_required
def checkout():
    if not current_user.is_merchant:
        flash('Unauthorized access.', 'danger')
        return redirect(url_for('auth.login'))
    
    cart_items_display = []
    total_amount = 0
    if 'cart' in session and session['cart']:
        for item in session['cart']:
            product = Product.query.get(item['product_id'])
            if product:
                cart_items_display.append({'product': product, 'quantity': item['quantity']})
                total_amount += product.price * item['quantity']

    if not cart_items_display:
        flash('Your cart is empty. Please add products before checking out.', 'warning')
        return redirect(url_for('merchant.dashboard'))

    if request.method == 'POST':
        client = razorpay.Client(auth=(current_app.config['RAZORPAY_KEY_ID'], current_app.config['RAZORPAY_KEY_SECRET']))
        client.set_app_details("Agriportal", "1.0")

        order_receipt_id = f"order_{current_user.id}_{datetime.now().strftime('%Y%m%d%H%M%S')}"
        razorpay_order = client.order.create({
            'amount': int(total_amount * 100),  # Amount in paise
            'currency': 'INR',
            'receipt': order_receipt_id,
            'payment_capture': '1'
        })
        
        session['razorpay_order_id'] = razorpay_order['id']
        session['current_order_total'] = total_amount
        session['order_items'] = session['cart'] 
        session.pop('cart', None) 

        return render_template('checkout.html',
                               cart_items=cart_items_display,
                               total_amount=total_amount,
                               razorpay_order_id=razorpay_order['id'],
                               razorpay_key_id=current_app.config['RAZORPAY_KEY_ID'],
                               merchant_name="Agriportal",
                               merchant_email=current_user.email,
                               merchant_phone=current_user.phone)

    return render_template('checkout.html', cart_items=cart_items_display, total_amount=total_amount)

@merchant.route('/payment_success', methods=['POST'])
@login_required
def payment_success():
    if not current_user.is_merchant:
        flash('Unauthorized access.', 'danger')
        return redirect(url_for('auth.login'))

    payment_id = request.form.get('razorpay_payment_id')
    razorpay_order_id = request.form.get('razorpay_order_id')
    signature = request.form.get('razorpay_signature')

    expected_order_id = session.pop('razorpay_order_id', None)
    total_amount = session.pop('current_order_total', None)
    order_items_data = session.pop('order_items', None)

    if not (payment_id and razorpay_order_id and signature and expected_order_id and total_amount is not None and order_items_data):
        flash('Payment verification failed due to missing information.', 'danger')
        return redirect(url_for('merchant.dashboard'))

    client = razorpay.Client(auth=(current_app.config['RAZORPAY_KEY_ID'], current_app.config['RAZORPAY_KEY_SECRET']))
    try:
        client.utility.verify_payment_signature({
            'razorpay_order_id': razorpay_order_id,
            'razorpay_payment_id': payment_id,
            'razorpay_signature': signature
        })

        payment_info = client.payment.fetch(payment_id)
        actual_amount_paid = float(payment_info['amount']) / 100

        if actual_amount_paid != total_amount:
            flash('Payment amount mismatch. Please contact support.', 'danger')
            return redirect(url_for('merchant.dashboard'))

        commission_rate = 0.05 # Global commission rate
        commission_amount = total_amount * commission_rate

        new_order = Order(
            merchant_id=current_user.id,
            total_amount=total_amount,
            commission_amount=commission_amount,
            status='pending',
            razorpay_payment_id=payment_id
        )
        db.session.add(new_order)
        db.session.commit()

        for item_data in order_items_data:
            product = Product.query.get(item_data['product_id'])
            if product and product.stock >= item_data['quantity']:
                order_item = OrderItem(
                    order_id=new_order.id,
                    product_id=product.id,
                    quantity=item_data['quantity'],
                    price=product.price
                )
                db.session.add(order_item)
                product.stock -= item_data['quantity'] # Update stock

                # Trigger low stock alert if stock falls below a threshold (e.g., 10)
                if product.stock <= 10:
                    farmer_details = Farmer.query.get(product.farmer_id)
                    if farmer_details and farmer_details.email:
                        send_low_stock_alert(product.name, product.stock, farmer_details.email)

            else:
                flash(f'Not enough stock for {product.name}. Order cannot be fully processed.', 'danger')
                db.session.rollback()
                return redirect(url_for('merchant.dashboard'))
        db.session.commit()

        farmer_earnings = {}
        for item_data in order_items_data:
            product = Product.query.get(item_data['product_id'])
            if product:
                farmer_id = product.farmer_id
                earning = (item_data['quantity'] * product.price) * (1 - commission_rate)
                farmer_earnings[farmer_id] = farmer_earnings.get(farmer_id, 0) + earning
        
        for farmer_id, earning in farmer_earnings.items():
            transaction = Transaction(
                order_id=new_order.id,
                farmer_id=farmer_id,
                merchant_id=current_user.id,
                amount=total_amount, # Total amount of the order
                commission=commission_amount, # Total commission for the order
                payout_status='pending' 
            )
            db.session.add(transaction)
        db.session.commit()

        flash('Payment successful and order placed!', 'success')
        return redirect(url_for('merchant.order_success'))

    except Exception as e:
        flash(f'Payment verification failed: {e}', 'danger')
        db.session.rollback()
        return redirect(url_for('merchant.dashboard'))

@merchant.route('/order_success')
@login_required
def order_success():
    if not current_user.is_merchant:
        flash('Unauthorized access.', 'danger')
        return redirect(url_for('auth.login'))
    return render_template('order_success.html')

@merchant.route('/my_orders')
@login_required
def my_orders():
    if not current_user.is_merchant:
        flash('Unauthorized access.', 'danger')
        return redirect(url_for('auth.login'))
    orders = Order.query.filter_by(merchant_id=current_user.id).order_by(Order.created_at.desc()).all()
    return render_template('merchant_orders.html', orders=orders)

@merchant.route('/order_details/<int:order_id>')
@login_required
def order_details(order_id):
    if not current_user.is_merchant:
        flash('Unauthorized access.', 'danger')
        return redirect(url_for('auth.login'))
    order = Order.query.get_or_404(order_id)
    if order.merchant_id != current_user.id:
        flash('Unauthorized access.', 'danger')
        return redirect(url_for('merchant.my_orders'))
    return render_template('merchant_order_details.html', order=order)

@merchant.route('/raise_dispute/<int:order_id>', methods=['GET', 'POST'])
@login_required
def raise_dispute(order_id):
    if not current_user.is_merchant:
        flash('Unauthorized access.', 'danger')
        return redirect(url_for('auth.login'))
    order = Order.query.get_or_404(order_id)
    if order.merchant_id != current_user.id:
        flash('Unauthorized access.', 'danger')
        return redirect(url_for('merchant.my_orders'))

    if request.method == 'POST':
        description = request.form.get('description')
        new_dispute = Dispute(
            order_id=order.id,
            raised_by='merchant',
            description=description,
            status='open'
        )
        try:
            db.session.add(new_dispute)
            db.session.commit()
            flash('Dispute raised successfully! Admin will review it shortly.', 'success')
            return redirect(url_for('merchant.order_details', order_id=order.id))
        except Exception as e:
            flash(f'Error raising dispute: {e}', 'danger')
            db.session.rollback()

    return render_template('raise_dispute.html', order=order)

@merchant.route('/add_to_wishlist/<int:product_id>', methods=['POST'])
@login_required
def add_to_wishlist(product_id):
    if not current_user.is_merchant:
        flash('Unauthorized access.', 'danger')
        return redirect(url_for('auth.login'))

    if 'wishlist' not in session:
        session['wishlist'] = []

    if product_id not in session['wishlist']:
        session['wishlist'].append(product_id)
        flash('Product added to wishlist!', 'success')
    else:
        flash('Product already in wishlist.', 'info')
    
    return redirect(url_for('merchant.dashboard'))

@merchant.route('/wishlist')
@login_required
def view_wishlist():
    if not current_user.is_merchant:
        flash('Unauthorized access.', 'danger')
        return redirect(url_for('auth.login'))
    
    wishlist_products = []
    if 'wishlist' in session:
        for product_id in session['wishlist']:
            product = Product.query.get(product_id)
            if product:
                wishlist_products.append(product)
    return render_template('merchant_wishlist.html', products=wishlist_products)

@merchant.route('/remove_from_wishlist/<int:product_id>', methods=['POST'])
@login_required
def remove_from_wishlist(product_id):
    if not current_user.is_merchant:
        flash('Unauthorized access.', 'danger')
        return redirect(url_for('auth.login'))
    
    if 'wishlist' in session and product_id in session['wishlist']:
        session['wishlist'].remove(product_id)
        flash('Product removed from wishlist.', 'success')
    
    return redirect(url_for('merchant.view_wishlist'))
