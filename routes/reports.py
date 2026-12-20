from flask import Blueprint, abort, current_app, render_template, send_file
from flask_login import current_user, login_required

from extensions import db
from models import SampleLog
from services.pdf_report import build_pdf

bp = Blueprint("reports", __name__)


def completed_sample(sample_id):
    sample = db.session.get(SampleLog, sample_id) or abort(404)
    if current_user.role == "analyst" and sample.analyst_id != current_user.id:
        abort(403)
    if sample.status != "Completed":
        abort(409, "The report is available after testing is finished.")
    return sample


@bp.route("/report/<int:sample_id>")
@login_required
def view(sample_id):
    return render_template("report.html", s=completed_sample(sample_id))


@bp.route("/report/<int:sample_id>/pdf")
@login_required
def pdf(sample_id):
    sample = completed_sample(sample_id)
    url = f"{current_app.config['BASE_URL'].rstrip('/')}/verify/{sample.verify_token}"
    return send_file(build_pdf(sample, url), mimetype="application/pdf",
                     as_attachment=True, download_name=f"{sample.code}.pdf")


@bp.route("/verify/<token>")
def verify(token):
    """Public page opened by the QR code."""
    sample = SampleLog.query.filter_by(verify_token=token, status="Completed").first_or_404()
    return render_template("verify.html", s=sample)
