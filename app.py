import os
import secrets
from datetime import datetime, date
from functools import wraps

from flask import Flask, render_template, request, redirect, url_for, flash, session, abort
from flask_sqlalchemy import SQLAlchemy
from flask_wtf.csrf import CSRFProtect
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "change-this-before-deploying")
db_url = os.environ.get("DATABASE_URL", "sqlite:///fedx_tracker.db")
if db_url.startswith("postgres://"):
    db_url = db_url.replace("postgres://", "postgresql://", 1)
app.config["SQLALCHEMY_DATABASE_URI"] = db_url
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
db = SQLAlchemy(app)
csrf = CSRFProtect(app)

STATUSES = [
    "Shipment Registered",
    "Package Picked Up",
    "In Transit",
    "Arrived at Sorting Facility",
    "Out for Delivery",
    "Delivered",
]

class Admin(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)

class Shipment(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    tracking_number = db.Column(db.String(32), unique=True, nullable=False, index=True)
    sender = db.Column(db.String(120), nullable=False)
    recipient = db.Column(db.String(120), nullable=False)
    origin = db.Column(db.String(160), nullable=False)
    destination = db.Column(db.String(160), nullable=False)
    current_location = db.Column(db.String(160), nullable=False)
    status = db.Column(db.String(60), nullable=False, default=STATUSES[0])
    estimated_delivery = db.Column(db.Date, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)
    events = db.relationship("TrackingEvent", backref="shipment", lazy=True,
                             cascade="all, delete-orphan", order_by="TrackingEvent.created_at.desc()")

class TrackingEvent(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    shipment_id = db.Column(db.Integer, db.ForeignKey("shipment.id"), nullable=False)
    status = db.Column(db.String(60), nullable=False)
    location = db.Column(db.String(160), nullable=False)
    note = db.Column(db.String(300), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

def admin_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not session.get("admin_id"):
            return redirect(url_for("login", next=request.path))
        return fn(*args, **kwargs)
    return wrapper

def make_tracking_number():
    while True:
        candidate = "FX" + datetime.utcnow().strftime("%y%m%d") + secrets.token_hex(3).upper()
        if not Shipment.query.filter_by(tracking_number=candidate).first():
            return candidate

def add_event(shipment, status, location, note=""):
    shipment.status = status
    shipment.current_location = location
    shipment.updated_at = datetime.utcnow()
    db.session.add(TrackingEvent(
        shipment_id=shipment.id, status=status, location=location, note=note.strip()
    ))

@app.context_processor
def inject_globals():
    return {"statuses": STATUSES, "year": datetime.utcnow().year}

@app.route("/")
def home():
    return render_template("home.html")

@app.route("/track", methods=["POST"])
def track():
    number = request.form.get("tracking_number", "").strip().upper()
    if not number:
        flash("Enter a tracking number to continue.", "error")
        return redirect(url_for("home"))
    return redirect(url_for("tracking_result", tracking_number=number))

@app.route("/track/<tracking_number>")
def tracking_result(tracking_number):
    shipment = Shipment.query.filter_by(tracking_number=tracking_number.upper()).first()
    if shipment is None:
        return render_template("not_found.html", tracking_number=tracking_number.upper()), 404
    return render_template("tracking.html", shipment=shipment)

@app.route("/admin/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        admin = Admin.query.filter_by(username=username).first()
        if admin and check_password_hash(admin.password_hash, password):
            session.clear()
            session["admin_id"] = admin.id
            session["admin_username"] = admin.username
            return redirect(url_for("dashboard"))
        flash("Invalid username or password.", "error")
    return render_template("login.html")

@app.route("/admin/logout", methods=["POST"])
@admin_required
def logout():
    session.clear()
    flash("You have been signed out.", "success")
    return redirect(url_for("home"))

@app.route("/admin")
@admin_required
def dashboard():
    shipments = Shipment.query.order_by(Shipment.created_at.desc()).all()
    return render_template("dashboard.html", shipments=shipments)

@app.route("/admin/shipments/new", methods=["GET", "POST"])
@admin_required
def new_shipment():
    if request.method == "POST":
        sender = request.form.get("sender", "").strip()
        recipient = request.form.get("recipient", "").strip()
        origin = request.form.get("origin", "").strip()
        destination = request.form.get("destination", "").strip()
        location = request.form.get("current_location", "").strip() or origin
        estimated = request.form.get("estimated_delivery", "").strip()
        if not all([sender, recipient, origin, destination]):
            flash("Please complete all required shipment fields.", "error")
            return render_template("new_shipment.html")
        try:
            estimated_date = date.fromisoformat(estimated) if estimated else None
        except ValueError:
            estimated_date = None
        shipment = Shipment(
            tracking_number=make_tracking_number(), sender=sender, recipient=recipient,
            origin=origin, destination=destination, current_location=location,
            status=STATUSES[0], estimated_delivery=estimated_date
        )
        db.session.add(shipment)
        db.session.flush()
        add_event(shipment, STATUSES[0], location, "Shipment record created.")
        db.session.commit()
        flash(f"Shipment created. Tracking number: {shipment.tracking_number}", "success")
        return redirect(url_for("edit_shipment", shipment_id=shipment.id))
    return render_template("new_shipment.html")

@app.route("/admin/shipments/<int:shipment_id>", methods=["GET", "POST"])
@admin_required
def edit_shipment(shipment_id):
    shipment = Shipment.query.get_or_404(shipment_id)
    if request.method == "POST":
        status = request.form.get("status", "")
        location = request.form.get("current_location", "").strip()
        note = request.form.get("note", "").strip()
        estimated = request.form.get("estimated_delivery", "").strip()
        if status not in STATUSES or not location:
            flash("Choose a valid status and enter the current location.", "error")
            return render_template("edit_shipment.html", shipment=shipment)
        try:
            shipment.estimated_delivery = date.fromisoformat(estimated) if estimated else None
        except ValueError:
            flash("Please enter a valid estimated delivery date.", "error")
            return render_template("edit_shipment.html", shipment=shipment)
        add_event(shipment, status, location, note)
        db.session.commit()
        flash("Tracking information updated.", "success")
        return redirect(url_for("edit_shipment", shipment_id=shipment.id))
    return render_template("edit_shipment.html", shipment=shipment)

@app.route("/admin/shipments/<int:shipment_id>/delete", methods=["POST"])
@admin_required
def delete_shipment(shipment_id):
    shipment = Shipment.query.get_or_404(shipment_id)
    db.session.delete(shipment)
    db.session.commit()
    flash("Shipment deleted.", "success")
    return redirect(url_for("dashboard"))

with app.app_context():
    db.create_all()
    admin_username = os.environ.get("ADMIN_USERNAME")
    admin_password = os.environ.get("ADMIN_PASSWORD")
    if admin_username and admin_password and not Admin.query.filter_by(username=admin_username).first():
        db.session.add(Admin(username=admin_username,
                             password_hash=generate_password_hash(admin_password)))
        db.session.commit()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)), debug=False)
