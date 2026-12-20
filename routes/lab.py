"""Lab Manager: review risk, assign tests and analyst."""
from datetime import date

from flask import Blueprint, abort, flash, redirect, render_template, request, url_for

from extensions import db
from models import SampleLog, TestResult, User
from routes import roles_required
from services.risk import explain, load_metrics
from services.test_specs import TEST_SPECS, suggest_tests

bp = Blueprint("lab", __name__, url_prefix="/lab")


@bp.route("/")
@roles_required("manager")
def index():
    waiting = (SampleLog.query.filter_by(status="With Lab Manager")
               .order_by(SampleLog.risk_score.desc()).all())
    others = (SampleLog.query.filter(SampleLog.status != "With Lab Manager")
              .order_by(SampleLog.id.desc()).all())
    return render_template("lab_list.html", waiting=waiting, others=others)


@bp.route("/model")
@roles_required("manager")
def model():
    return render_template("model.html", m=load_metrics())


@bp.route("/assign/<int:sample_id>", methods=["GET", "POST"])
@roles_required("manager")
def assign(sample_id):
    sample = db.session.get(SampleLog, sample_id) or abort(404)
    if sample.status != "With Lab Manager":
        abort(409, "This sample is already assigned.")
    analysts = User.query.filter_by(role="analyst", approved=True).all()

    if request.method == "POST":
        try:
            chosen = [t for t in request.form.getlist("tests") if t in TEST_SPECS]
            analyst = next((a for a in analysts
                            if str(a.id) == request.form.get("analyst_id")), None)
            if not chosen or not analyst:
                raise ValueError("Choose an analyst and at least one test.")
            due = date.fromisoformat(request.form.get("due_date", ""))
            if due < date.today():
                raise ValueError("Due date cannot be in the past.")
            tests = []
            for name in chosen:
                spec = TEST_SPECS[name]
                test = TestResult(test_name=name, unit=spec.get("unit", ""),
                                  expected=spec.get("expected"))
                if not test.expected:
                    test.low_limit = float(request.form[f"low_{name}"])
                    test.high_limit = float(request.form[f"high_{name}"])
                    if not test.low_limit <= test.high_limit:
                        raise ValueError(f"{name}: lower limit is above the upper limit.")
                tests.append(test)
            sample.tests = tests
            sample.analyst_id, sample.due_date, sample.status = analyst.id, due, "With Analyst"
            db.session.commit()
            flash(f"{sample.code} sent to {analyst.full_name}.", "success")
            return redirect(url_for("lab.index"))
        except ValueError as error:
            db.session.rollback()
            flash(str(error) or "Check the form values.", "danger")

    return render_template("assign.html", s=sample, analysts=analysts, specs=TEST_SPECS,
                           suggested=suggest_tests(sample.product.dosage_form, sample.risk_level),
                           today=date.today().isoformat(), why=explain(sample))
