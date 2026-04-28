from Agriportal import create_app, db
from Agriportal.models import Farmer, Merchant, Admin, Product, Order, OrderItem, Transaction, Dispute
from werkzeug.security import generate_password_hash
from datetime import datetime, timedelta

app = create_app()

with app.app_context():
    db.drop_all()
    db.create_all()

    # Create Admin User
    admin_user = Admin(name='Super Admin', email='admin@agriportal.com', password=generate_password_hash('adminpass', method='pbkdf2:sha256'), role='Super Admin')
    db.session.add(admin_user)
    db.session.commit()

    # Create Farmers
    farmer1 = Farmer(name='Green Fields Farm', email='farmer1@example.com', phone='1234567890', password=generate_password_hash('farmerpass', method='pbkdf2:sha256'), bank_account='123456789012', razorpay_sub_account_id='acc_example_farmer1')
    farmer2 = Farmer(name='Harvest Haven', email='farmer2@example.com', phone='0987654321', password=generate_password_hash('farmerpass', method='pbkdf2:sha256'), bank_account='987654321098', razorpay_sub_account_id='acc_example_farmer2')
    db.session.add_all([farmer1, farmer2])
    db.session.commit()

    # Create Merchants
    merchant1 = Merchant(name='Fresh Mart', email='merchant1@example.com', phone='1122334455', password=generate_password_hash('merchantpass', method='pbkdf2:sha256'))
    merchant2 = Merchant(name='Veggie Basket', email='merchant2@example.com', phone='5544332211', password=generate_password_hash('merchantpass', method='pbkdf2:sha256'))
    db.session.add_all([merchant1, merchant2])
    db.session.commit()

    # Create Products
    product1 = Product(farmer_id=farmer1.id, name='Organic Tomatoes', description='Freshly grown organic tomatoes', price=50.00, stock=100, image='tomatoes.jpg', approved=True, category='Vegetables')
    product2 = Product(farmer_id=farmer1.id, name='Farm Fresh Eggs', description='Free-range eggs (1 dozen)', price=70.00, stock=50, image='eggs.jpg', approved=True, category='Dairy & Eggs')
    product3 = Product(farmer_id=farmer2.id, name='Sweet Potatoes', description='Naturally sweet and nutritious potatoes', price=40.00, stock=120, image='sweet_potatoes.jpg', approved=True, category='Vegetables')
    product4 = Product(farmer_id=farmer2.id, name='Local Honey', description='Pure, raw honey from local bees', price=250.00, stock=30, image='honey.jpg', approved=False, category='Grains, Food & Oil')
    db.session.add_all([product1, product2, product3, product4])
    db.session.commit()

    # Create a dummy order for analytics
    order1 = Order(merchant_id=merchant1.id, total_amount=170.00, commission_amount=8.50, status='delivered', razorpay_payment_id='pay_dummyorder1', created_at=datetime.utcnow() - timedelta(days=30))
    db.session.add(order1)
    db.session.commit()

    order_item1_1 = OrderItem(order_id=order1.id, product_id=product1.id, quantity=2, price=50.00)
    order_item1_2 = OrderItem(order_id=order1.id, product_id=product2.id, quantity=1, price=70.00)
    db.session.add_all([order_item1_1, order_item1_2])
    db.session.commit()

    transaction1 = Transaction(order_id=order1.id, farmer_id=farmer1.id, merchant_id=merchant1.id, amount=170.00, commission=8.50, payout_status='paid')
    db.session.add(transaction1)
    db.session.commit()

    print("Database seeded successfully!")
