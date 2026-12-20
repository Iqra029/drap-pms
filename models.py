import secrets
from datetime import date, datetime

from flask_login import UserMixin
from werkzeug.security import check_password_hash, generate_password_hash

from extensions import db, login_manager

ROLES = {"receiver": "Sample Receiver", "manager": "Lab Manager", "analyst": "Analyst"}
DOSAGE_FORMS = ["Tablets", "Capsules", "Syrup", "Injection", "Vaccine", "Drops", "Cream"]
COLD_CHAIN = ["Not required", "OK", "Not OK"]
REGIONS = ["Punjab", "Sindh", "KPK", "Balochistan", "Islamabad", "GB/AJK"]


class User(UserMixin, db.Model):
    __tablename__ = "users"
    id = db.Column(db.Integer, primary_key=True)
    full_name = db.Column(db.String(100), nullable=False)
    username = db.Column(db.String(50), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(20), nullable=False)
    approved = db.Column(db.Boolean, default=False, nullable=False)

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

    @property
    def role_name(self):
        return ROLES.get(self.role, self.role)


@login_manager.user_loader
def load_user(user_id):
    return db.session.get(User, int(user_id))


class Manufacturer(db.Model):
    __tablename__ = "manufacturers"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(150), unique=True, nullable=False)


class Product(db.Model):
    __tablename__ = "products"
    id = db.Column(db.Integer, primary_key=True)
    product_name = db.Column(db.String(150), nullable=False)
    general_name = db.Column(db.String(150), nullable=False)
    registration_no = db.Column(db.String(50), unique=True, nullable=False)
    dosage_form = db.Column(db.String(30), nullable=False)
    manufacturer_id = db.Column(db.Integer, db.ForeignKey("manufacturers.id"), nullable=False)
    manufacturer = db.relationship("Manufacturer", backref="products")


class SampleLog(db.Model):
    __tablename__ = "sample_logs"
    # The same batch of a product cannot be logged twice
    __table_args__ = (db.UniqueConstraint("product_id", "batch_no", name="uq_product_batch"),)

    id = db.Column(db.Integer, primary_key=True)
    product_id = db.Column(db.Integer, db.ForeignKey("products.id"), nullable=False)
    batch_no = db.Column(db.String(60), nullable=False)
    mfg_date = db.Column(db.Date, nullable=False)
    expiry_date = db.Column(db.Date, nullable=False)
    quantity = db.Column(db.Integer, nullable=False)
    unit = db.Column(db.String(30), nullable=False)
    cold_chain = db.Column(db.String(20), nullable=False)
    region = db.Column(db.String(30), nullable=False)
    sender = db.Column(db.String(150), nullable=False)
    date_received = db.Column(db.Date, default=date.today, nullable=False)
    receiver_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    analyst_id = db.Column(db.Integer, db.ForeignKey("users.id"))
    due_date = db.Column(db.Date)
    status = db.Column(db.String(20), default="With Lab Manager", nullable=False)
    risk_score = db.Column(db.Float, nullable=False, default=0.0)
    completed_at = db.Column(db.DateTime)
    verify_token = db.Column(db.String(40), unique=True, default=lambda: secrets.token_hex(16))

    product = db.relationship("Product", backref="samples")
    receiver = db.relationship("User", foreign_keys=[receiver_id])
    analyst = db.relationship("User", foreign_keys=[analyst_id])
    tests = db.relationship("TestResult", backref="sample", cascade="all, delete-orphan")

    @property
    def code(self):
        return f"PMS-{self.date_received.year}-{self.id:05d}"

    @property
    def risk_level(self):
        from services.risk import flag_threshold

        if self.risk_score >= 0.5:
            return "High"
        return "Medium" if self.risk_score >= flag_threshold() else "Low"

    @property
    def risk_colour(self):
        return {"High": "danger", "Medium": "warning", "Low": "success"}[self.risk_level]

    @property
    def overall_result(self):
        if not self.tests or any(t.result is None for t in self.tests):
            return None
        return "FAIL" if any(t.result == "FAIL" for t in self.tests) else "PASS"


class TestResult(db.Model):
    __tablename__ = "test_results"
    id = db.Column(db.Integer, primary_key=True)
    sample_id = db.Column(db.Integer, db.ForeignKey("sample_logs.id"), nullable=False)
    test_name = db.Column(db.String(50), nullable=False)
    # Limits are copied at assignment time, so old reports never change
    low_limit = db.Column(db.Float)
    high_limit = db.Column(db.Float)
    expected = db.Column(db.String(30))
    unit = db.Column(db.String(30), default="")
    value = db.Column(db.String(50))
    result = db.Column(db.String(4))  # PASS / FAIL
    remarks = db.Column(db.String(255))
    entered_at = db.Column(db.DateTime)

    @property
    def limit_text(self):
        if self.expected:
            return self.expected
        return f"{self.low_limit:g} to {self.high_limit:g} {self.unit}".strip()

    def record(self, value, remarks=""):
        """Save a value and decide pass or fail. Raises ValueError on bad input."""
        value = value.strip()
        if self.expected:
            choices = QUALITATIVE_CHOICES[self.test_name]
            if value not in choices:
                raise ValueError(f"{self.test_name}: choose one of {', '.join(choices)}")
            passed = value == self.expected
        else:
            number = float(value)
            if not 0 <= number < float("inf"):
                raise ValueError(f"{self.test_name}: enter a valid positive number")
            passed = self.low_limit <= number <= self.high_limit
        self.value = value
        self.result = "PASS" if passed else "FAIL"
        self.remarks = remarks.strip()[:255]
        self.entered_at = datetime.now()


QUALITATIVE_CHOICES = {
    "Sterility": ["No growth", "Growth"],
    "PCR": ["Not detected", "Detected"],
}
