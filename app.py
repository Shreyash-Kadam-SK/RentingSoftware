from flask import Flask, render_template, request, redirect, url_for, flash
from flask_sqlalchemy import SQLAlchemy
from datetime import datetime, date

# -------------------------------------------------------
# CONCEPT: Flask app initialization
# Flask(__name__) creates your web application.
# __name__ tells Flask where to look for files (templates, static).
# -------------------------------------------------------
app = Flask(__name__)

# -------------------------------------------------------
# CONCEPT: Configuration
# SECRET_KEY is used to sign session cookies (required for flash messages)
# SQLALCHEMY_DATABASE_URI tells SQLAlchemy where your database file is.
# sqlite:///toolrent.db means: create a file called toolrent.db in this folder
# -------------------------------------------------------
app.config['SECRET_KEY'] = 'your-secret-key-change-this'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///toolrent.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

# -------------------------------------------------------
# CONCEPT: SQLAlchemy initialization
# db is your database object. You'll use db.session to save/delete data,
# and db.Model to define your tables as Python classes.
# -------------------------------------------------------
db = SQLAlchemy(app)


# ===============================================================
# MODELS (Database Tables as Python Classes)
# ===============================================================

# -------------------------------------------------------
# CONCEPT: ORM Model
# This class = one table in your database.
# Each attribute with db.Column = one column in that table.
# SQLAlchemy reads this class and creates the actual SQL table for you.
# -------------------------------------------------------
class Equipment(db.Model):
    __tablename__ = 'equipment'

    id          = db.Column(db.Integer, primary_key=True)       # auto-incremented unique ID
    name        = db.Column(db.String(100), nullable=False)     # tool name, cannot be empty
    category    = db.Column(db.String(50), nullable=False)      # e.g. "Power Tools"
    total_qty   = db.Column(db.Integer, default=1)              # how many you own
    daily_rate  = db.Column(db.Float, nullable=False)           # rental price per day
    description = db.Column(db.Text, nullable=True)             # optional notes
    created_at  = db.Column(db.DateTime, default=datetime.utcnow)

    # -------------------------------------------------------
    # CONCEPT: Relationship
    # This links Equipment to Booking.
    # One equipment can have MANY bookings (one-to-many).
    # backref='equipment' means from a Booking object, you can do booking.equipment
    # to get the linked Equipment object automatically.
    # cascade='all, delete' means if you delete equipment, its bookings delete too.
    # -------------------------------------------------------
    bookings = db.relationship('Booking', backref='equipment', cascade='all, delete', lazy=True)

    def available_qty(self, start_date, end_date):
        """
        CONCEPT: Business Logic Method
        This method lives inside the model class.
        It checks how many units are already booked in a date range,
        then subtracts from total to give you what's free.
        """
        from sqlalchemy import and_
        conflicting_bookings = Booking.query.filter(
            Booking.equipment_id == self.id,
            Booking.status == 'active',
            Booking.start_date < end_date,
            Booking.end_date > start_date
        ).all()
        booked_qty = sum(b.qty_booked for b in conflicting_bookings)
        return self.total_qty - booked_qty

    def __repr__(self):
        # CONCEPT: __repr__ is just a string representation for debugging
        return f'<Equipment {self.name}>'


class Booking(db.Model):
    __tablename__ = 'bookings'

    id              = db.Column(db.Integer, primary_key=True)
    equipment_id    = db.Column(db.Integer, db.ForeignKey('equipment.id'), nullable=False)
    # -------------------------------------------------------
    # CONCEPT: Foreign Key
    # db.ForeignKey('equipment.id') means this column must match
    # an existing id in the equipment table.
    # This is how two tables are linked together in a relational database.
    # -------------------------------------------------------
    customer_name   = db.Column(db.String(100), nullable=False)
    customer_phone  = db.Column(db.String(20), nullable=True)
    qty_booked      = db.Column(db.Integer, default=1)
    start_date      = db.Column(db.Date, nullable=False)
    end_date        = db.Column(db.Date, nullable=False)
    status          = db.Column(db.String(20), default='active')  # active / returned / cancelled
    created_at      = db.Column(db.DateTime, default=datetime.utcnow)

    @property
    def total_days(self):
        return (self.end_date - self.start_date).days

    @property
    def total_cost(self):
        return self.total_days * self.equipment.daily_rate * self.qty_booked

    def __repr__(self):
        return f'<Booking {self.customer_name} - {self.equipment_id}>'


# ===============================================================
# ROUTES (URLs → Python Functions)
# ===============================================================

# -------------------------------------------------------
# CONCEPT: Route
# @app.route('/') is a "decorator" — it tells Flask:
# "when someone visits this URL, run the function below it."
# methods=['GET', 'POST'] means this URL accepts both GET and POST requests.
# GET  = user is just visiting the page
# POST = user submitted a form
# -------------------------------------------------------

@app.route('/')
def dashboard():
    """Home page — shows summary stats"""
    total_equipment = Equipment.query.count()
    active_bookings = Booking.query.filter_by(status='active').count()
    due_today = Booking.query.filter_by(status='active', end_date=date.today()).count()
    recent_bookings = Booking.query.order_by(Booking.created_at.desc()).limit(5).all()

    return render_template('dashboard.html',
        total_equipment=total_equipment,
        active_bookings=active_bookings,
        due_today=due_today,
        recent_bookings=recent_bookings
    )


# --- EQUIPMENT ROUTES ---

@app.route('/equipment')
def equipment_list():
    """Show all equipment"""
    # -------------------------------------------------------
    # CONCEPT: Querying the database
    # Equipment.query.all() translates to: SELECT * FROM equipment
    # SQLAlchemy returns a Python list of Equipment objects.
    # -------------------------------------------------------
    search = request.args.get('search', '')  # GET parameter from URL ?search=drill
    if search:
        items = Equipment.query.filter(Equipment.name.ilike(f'%{search}%')).all()
    else:
        items = Equipment.query.order_by(Equipment.name).all()
    return render_template('equipment/list.html', items=items, search=search)


@app.route('/equipment/add', methods=['GET', 'POST'])
def equipment_add():
    """Add new equipment"""
    if request.method == 'POST':
        # -------------------------------------------------------
        # CONCEPT: request.form
        # When a user submits an HTML form, the data is in request.form.
        # It's a dictionary: request.form['field_name']
        # -------------------------------------------------------
        name        = request.form['name'].strip()
        category    = request.form['category'].strip()
        total_qty   = int(request.form['total_qty'])
        daily_rate  = float(request.form['daily_rate'])
        description = request.form.get('description', '').strip()

        new_item = Equipment(
            name=name,
            category=category,
            total_qty=total_qty,
            daily_rate=daily_rate,
            description=description
        )

        # -------------------------------------------------------
        # CONCEPT: db.session
        # Think of session as a "staging area."
        # db.session.add(obj)   → stage this object to be saved
        # db.session.commit()   → actually write it to the database
        # db.session.rollback() → undo everything if something fails
        # -------------------------------------------------------
        db.session.add(new_item)
        db.session.commit()

        flash(f'"{name}" added successfully!', 'success')
        return redirect(url_for('equipment_list'))

    categories = ['Power Tools', 'Hand Tools', 'Measuring Tools', 'Safety Equipment', 'Other']
    return render_template('equipment/add.html', categories=categories)


@app.route('/equipment/edit/<int:item_id>', methods=['GET', 'POST'])
def equipment_edit(item_id):
    """Edit existing equipment"""
    # -------------------------------------------------------
    # CONCEPT: URL parameters
    # <int:item_id> captures a number from the URL.
    # /equipment/edit/3 → item_id = 3
    # get_or_404 fetches the record, or returns a 404 error page if not found.
    # -------------------------------------------------------
    item = Equipment.query.get_or_404(item_id)

    if request.method == 'POST':
        item.name        = request.form['name'].strip()
        item.category    = request.form['category'].strip()
        item.total_qty   = int(request.form['total_qty'])
        item.daily_rate  = float(request.form['daily_rate'])
        item.description = request.form.get('description', '').strip()

        db.session.commit()  # no need to add() — item is already tracked
        flash(f'"{item.name}" updated successfully!', 'success')
        return redirect(url_for('equipment_list'))

    categories = ['Power Tools', 'Hand Tools', 'Measuring Tools', 'Safety Equipment', 'Other']
    return render_template('equipment/edit.html', item=item, categories=categories)


@app.route('/equipment/delete/<int:item_id>', methods=['POST'])
def equipment_delete(item_id):
    """Delete equipment"""
    item = Equipment.query.get_or_404(item_id)
    name = item.name
    db.session.delete(item)
    db.session.commit()
    flash(f'"{name}" deleted.', 'info')
    return redirect(url_for('equipment_list'))


# --- BOOKING ROUTES ---

@app.route('/bookings')
def bookings_list():
    """Show all bookings"""
    status_filter = request.args.get('status', 'all')
    if status_filter == 'all':
        bookings = Booking.query.order_by(Booking.created_at.desc()).all()
    else:
        bookings = Booking.query.filter_by(status=status_filter).order_by(Booking.created_at.desc()).all()
    return render_template('bookings/list.html', bookings=bookings, status_filter=status_filter)


@app.route('/bookings/new', methods=['GET', 'POST'])
def booking_new():
    """Create a new booking"""
    equipment_list = Equipment.query.order_by(Equipment.name).all()

    if request.method == 'POST':
        equipment_id  = int(request.form['equipment_id'])
        customer_name = request.form['customer_name'].strip()
        customer_phone= request.form.get('customer_phone', '').strip()
        qty_booked    = int(request.form['qty_booked'])
        start_date    = datetime.strptime(request.form['start_date'], '%Y-%m-%d').date()
        end_date      = datetime.strptime(request.form['end_date'], '%Y-%m-%d').date()

        # -------------------------------------------------------
        # CONCEPT: Validation
        # Always validate before saving. Check dates make sense,
        # and check availability before confirming a booking.
        # -------------------------------------------------------
        if end_date <= start_date:
            flash('End date must be after start date.', 'error')
            return render_template('bookings/new.html', equipment_list=equipment_list)

        item = Equipment.query.get(equipment_id)
        available = item.available_qty(start_date, end_date)

        if qty_booked > available:
            flash(f'Only {available} unit(s) available for those dates.', 'error')
            return render_template('bookings/new.html', equipment_list=equipment_list)

        booking = Booking(
            equipment_id=equipment_id,
            customer_name=customer_name,
            customer_phone=customer_phone,
            qty_booked=qty_booked,
            start_date=start_date,
            end_date=end_date
        )
        db.session.add(booking)
        db.session.commit()
        flash(f'Booking created for {customer_name}!', 'success')
        return redirect(url_for('bookings_list'))

    return render_template('bookings/new.html', equipment_list=equipment_list)


@app.route('/bookings/return/<int:booking_id>', methods=['POST'])
def booking_return(booking_id):
    """Mark a booking as returned"""
    booking = Booking.query.get_or_404(booking_id)
    booking.status = 'returned'
    db.session.commit()
    flash(f'Booking marked as returned.', 'success')
    return redirect(url_for('bookings_list'))


@app.route('/bookings/cancel/<int:booking_id>', methods=['POST'])
def booking_cancel(booking_id):
    """Cancel a booking"""
    booking = Booking.query.get_or_404(booking_id)
    booking.status = 'cancelled'
    db.session.commit()
    flash('Booking cancelled.', 'info')
    return redirect(url_for('bookings_list'))


# ===============================================================
# APP ENTRY POINT
# ===============================================================
if __name__ == '__main__':
    # -------------------------------------------------------
    # CONCEPT: App context
    # db.create_all() creates all tables defined above IF they don't exist.
    # with app.app_context() gives Flask the context needed to talk to the DB.
    # debug=True means Flask will auto-reload when you save changes,
    # and show detailed error pages. NEVER use debug=True in production.
    # -------------------------------------------------------
    with app.app_context():
        db.create_all()
    app.run(debug=True)
