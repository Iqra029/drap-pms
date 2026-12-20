"""Analyst: enter results; pass or fail is decided automatically."""
from datetime import datetime

from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from flask_login import current_user

from extensions import db
from models import QUALITATIVE_CHOICES, SampleLog
from routes import roles_required
from services.risk import explain

bp = Blueprint("analyst", __name__, url_prefix="/analyst")


@bp.route("/")
@roles_required("analyst")
def index():
    mine = SampleLog.query.filter_by(analyst_id=current_user.id)
    pending = (mine.filter_by(status="With Analyst")
               .order_by(SampleLog.risk_score.desc(), SampleLog.due_date).all())
    done = mine.filter_by(status="Completed").order_by(SampleLog.completed_at.desc()).all()
    return render_template("analyst_list.html", pending=pending, done=done)


@bp.route("/test/<int:sample_id>", methods=["GET", "POST"])
@roles_required("analyst")
def test(sample_id):
    sample = db.session.get(SampleLog, sample_id) or abort(404)
    if sample.analyst_id != current_user.id:
        abort(403)
    if sample.status != "With Analyst":
        abort(409, "Results are already submitted and locked.")

    if request.method == "POST":
        try:
            for t in sample.tests:
                t.record(request.form.get(f"value_{t.id}", ""),
                         request.form.get(f"remarks_{t.id}", ""))
            sample.status, sample.completed_at = "Completed", datetime.now()
            db.session.commit()
            flash(f"{sample.code} completed. Overall result: {sample.overall_result}.",
                  "success" if sample.overall_result == "PASS" else "danger")
            return redirect(url_for("reports.view", sample_id=sample.id))
        except ValueError as error:
            db.session.rollback()
            flash(f"Please check your values. {error}", "danger")

    return render_template("test_form.html", s=sample, choices=QUALITATIVE_CHOICES, form=request.form, why=explain(sample))
