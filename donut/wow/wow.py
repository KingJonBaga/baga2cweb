from flask import Flask, render_template, request, redirect, url_for, session, flash
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime

app = Flask(__name__)
app.secret_key = "creamy_d_secret"
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///donutshop.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)

# =======================
# Database Models
# =======================
class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(100), unique=True, nullable=False)
    password = db.Column(db.String(200), nullable=False)
    orders = db.relationship('Order', backref='user', lazy=True)

class Order(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    flavor = db.Column(db.String(200))
    price = db.Column(db.Float)
    qty = db.Column(db.Integer)
    total = db.Column(db.Float)
    name = db.Column(db.String(100))
    phone = db.Column(db.String(50))
    pickup = db.Column(db.String(20))  # pickup or delivery
    delivery_address = db.Column(db.String(255), nullable=True)
    pickup_time = db.Column(db.String(50), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'))

# =======================
# Basic Routes
# =======================
@app.route('/')
def home():
    return render_template('index.html')

@app.route('/about')
def about():
    return render_template('about.html')

@app.route('/menu')
def menu():
    return render_template('menu.html')

@app.route('/contact')
def contact():
    return render_template('contact.html')

# =======================
# Authentication
# =======================
@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']

        if User.query.filter_by(username=username).first():
            flash("Username already exists!", "warning")
            return redirect(url_for('register'))

        hashed_pw = generate_password_hash(password)
        user = User(username=username, password=hashed_pw)
        db.session.add(user)
        db.session.commit()

        flash("Registered successfully! Please log in.", "success")
        return redirect(url_for('login'))
    return render_template('register.html')


@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        user = User.query.filter_by(username=username).first()

        if user and check_password_hash(user.password, password):
            session['user_id'] = user.id
            session['username'] = user.username
            session['cart'] = []
            flash("Login successful!", "success")
            return redirect(url_for('menu'))
        flash("Invalid username or password.", "danger")
    return render_template('login.html')


@app.route('/logout')
def logout():
    session.clear()
    flash("Logged out successfully!", "info")
    return redirect(url_for('home'))

# =======================
# Cart System
# =======================
@app.route('/add_to_cart', methods=['POST'])
def add_to_cart():
    if 'user_id' not in session:
        return "<script>alert('Please log in before adding to cart!'); window.location='/login';</script>"

    flavor = request.form.get('flavor')
    price = float(request.form.get('price', 0))
    qty = int(request.form.get('qty', 1))

    if 'cart' not in session:
        session['cart'] = []

    cart = session['cart']

    for item in cart:
        if item['flavor'] == flavor:
            item['qty'] += qty
            break
    else:
        cart.append({'flavor': flavor, 'price': price, 'qty': qty})

    session['cart'] = cart
    flash(f"Added {qty} × {flavor} to cart!", "success")
    return redirect(url_for('menu'))


@app.route('/cart')
def cart():
    cart_items = session.get('cart', [])
    total = sum(item['price'] * item['qty'] for item in cart_items)
    return render_template('cart.html', cart_items=cart_items, total=total)


@app.route('/remove_from_cart/<int:index>', methods=['POST'])
def remove_from_cart(index):
    cart = session.get('cart', [])
    if 0 <= index < len(cart):
        removed = cart.pop(index)
        flash(f"Removed {removed['flavor']} from cart.", "info")
    session['cart'] = cart
    return redirect(url_for('cart'))

# =======================
# Checkout
# =======================
@app.route('/checkout', methods=['GET', 'POST'])
def checkout():
    if 'user_id' not in session:
        return "<script>alert('Please log in before checkout!'); window.location='/login';</script>"

    cart_items = session.get('cart', [])
    if not cart_items:
        flash("Your cart is empty!", "warning")
        return redirect(url_for('menu'))

    total = sum(item['price'] * item['qty'] for item in cart_items)

    if request.method == 'POST':
        name = request.form.get('name')
        phone = request.form.get('phone')
        pickup = request.form.get('pickup')
        delivery_address = request.form.get('delivery_address') if pickup == 'delivery' else None
        pickup_time = request.form.get('pickup_time') if pickup == 'pickup' else None

        # Save all items as separate order entries
        for item in cart_items:
            new_order = Order(
                flavor=item['flavor'],
                price=item['price'],
                qty=item['qty'],
                total=item['price'] * item['qty'],
                name=name,
                phone=phone,
                pickup=pickup,
                delivery_address=delivery_address,
                pickup_time=pickup_time,
                user_id=session['user_id']
            )
            db.session.add(new_order)

        db.session.commit()
        session['cart'] = []
        flash("Your order has been placed successfully!", "success")
        return redirect(url_for('my_orders'))

    return render_template('checkout.html', cart_items=cart_items, total=total)

# =======================
# My Orders
# =======================
@app.route('/my_orders')
def my_orders():
    if 'user_id' not in session:
        return "<script>alert('Please log in first!'); window.location='/login';</script>"
    orders = Order.query.filter_by(user_id=session['user_id']).order_by(Order.created_at.desc()).all()
    return render_template('my_orders.html', orders=orders, username=session.get('username'))

# =======================
# Cancel Order
# =======================
@app.route('/cancel_order/<int:order_id>', methods=['POST'])
def cancel_order(order_id):
    if 'user_id' not in session:
        return "<script>alert('Please log in first.'); window.location='/login';</script>"

    order = Order.query.get_or_404(order_id)
    if order.user_id != session['user_id']:
        flash("You can only cancel your own orders!", "danger")
        return redirect(url_for('my_orders'))

    db.session.delete(order)
    db.session.commit()
    flash("Order canceled successfully!", "info")
    return redirect(url_for('my_orders'))

# =======================
# Initialize Database
# =======================
with app.app_context():
    db.create_all()

# =======================
# Run App
# =======================
if __name__ == '__main__':
    app.run(debug=True)
