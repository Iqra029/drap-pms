"""Sample Receiver: product registry, sample log, label reader."""
from datetime import date

from flask import Blueprint, flash, jsonify, redirect, render_template, request, url_for
from flask_login import current_user
from sqlalchemy.exc import IntegrityError

from extensions import db
from models import COLD_CHAIN, DOSAGE_FORMS, REGIONS, Manufacturer, Product, SampleLog
from routes import roles_required
from services.ocr import extract_fields, read_text
from services.risk import predict_risk

bp = Blueprint("receiving", __name__, url_prefix="/receiving")

REQUIRED = ["product_name", "general_name", "company_name", "registration_no", "dosage_form",
            "batch_no", "mfg_date", "expiry_date", "quantity", "unit", "cold_chain",
            "region", "sender"]


def validate(form):
    data = {k: form.get(k, "").strip() for k in REQUIRED}
    if not all(data.values()):
        raise ValueError("Please fill in every field.")
    if (data["dosage_form"] not in DOSAGE_FORMS or data["cold_chain"] not in COLD_CHAIN
            or data["region"] not in REGIONS):
        raise ValueError("Please choose values from the lists.")
    try:
        data["mfg_date"] = date.fromisoformat(data["mfg_date"])
        data["expiry_date"] = date.fromisoformat(data["expiry_date"])
        data["quantity"] = int(data["quantity"])
    except ValueError:
        raise ValueError("Check the dates and the quantity.")
    if data["quantity"] < 1:
        raise ValueError("Quantity must be at least 1.")
    if data["mfg_date"] > date.today():
        raise ValueError("Manufacturing date cannot be in the future.")
    if data["expiry_date"] <= data["mfg_date"]:
        raise ValueError("Expiry date must be after manufacturing date.")
    data["registration_no"] = data["registration_no"].upper()
    data["batch_no"] = data["batch_no"].upper()
    return data


def get_or_create_product(data):
    product = Product.query.filter_by(registration_no=data["registration_no"]).first()
    if product:
        if (product.product_name.lower() != data["product_name"].lower()
                or product.manufacturer.name.lower() != data["company_name"].lower()):
            raise ValueError(f"Registration no. {product.registration_no} already belongs to "
                             f"{product.product_name} ({product.manufacturer.name}).")
        return product
    maker = Manufacturer.query.filter_by(name=data["company_name"]).first()
    if not maker:
        maker = Manufacturer(name=data["company_name"])
        db.session.add(maker)
    product = Product(manufacturer=maker, **{k: data[k] for k in
                      ("product_name", "general_name", "registration_no", "dosage_form")})
    db.session.add(product)
    db.session.flush()
    return product


@bp.route("/")
@roles_required("receiver", "manager")
def index():
    samples = SampleLog.query.order_by(SampleLog.id.desc()).all()
    return render_template("receiving_list.html", samples=samples)


@bp.route("/new", methods=["GET", "POST"])
@roles_required("receiver")
def new():
    if request.method == "POST":
        try:
            data = validate(request.form)
            product = get_or_create_product(data)
            if SampleLog.query.filter_by(product_id=product.id, batch_no=data["batch_no"]).first():
                raise ValueError("This batch of this product is already logged.")
            sample = SampleLog(receiver_id=current_user.id, product_id=product.id,
                               **{k: data[k] for k in ("batch_no", "mfg_date", "expiry_date",
                                  "quantity", "unit", "cold_chain", "region", "sender")})
            sample.risk_score = predict_risk(sample, product)
            db.session.add(sample)
            db.session.commit()
            flash(f"{sample.code} saved and sent to the Lab Manager.", "success")
            return redirect(url_for("receiving.index"))
        except ValueError as error:
            db.session.rollback()
            flash(str(error), "danger")
        except IntegrityError:
            db.session.rollback()
            flash("This record already exists.", "danger")
    return render_template("receiving_form.html", form=request.form, forms=DOSAGE_FORMS,
                           cold=COLD_CHAIN, regions=REGIONS)


@bp.route("/read-label", methods=["POST"])
@roles_required("receiver")
def read_label():
    image = request.files.get("image")
    if not image:
        return jsonify(error="Choose a picture first."), 400
    try:
        lines = read_text(image.read())
    except ImportError:
        return jsonify(error="EasyOCR is not installed on this computer."), 503
    except ValueError as error:
        return jsonify(error=str(error)), 400
    return jsonify(fields=extract_fields(lines, Product.query.all()))
