from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required, login_user, logout_user

from extensions import db
from models import ROLES, User
from routes import roles_required

bp = Blueprint("auth", __name__)

HOME = {"receiver": "receiving.index", "manager": "lab.index", "analyst": "analyst.index"}


@bp.route("/")
@login_required
def home():
    return redirect(url_for(HOME[current_user.role]))


@bp.route("/signup", methods=["GET", "POST"])
def signup():
    if request.method == "POST":
        name = request.form.get("full_name", "").strip()
        username = request.form.get("username", "").strip().lower()
        password = request.form.get("password", "")
        role = request.form.get("role", "")
        if not name or not username or role not in ROLES:
            flash("Please fill in every field.", "danger")
        elif len(password) < 8:
            flash("Password must be at least 8 characters.", "danger")
        elif User.query.filter_by(username=username).first():
            flash("That username is already taken.", "danger")
        else:
            user = User(full_name=name, username=username, role=role)
            user.set_password(password)
            db.session.add(user)
            db.session.commit()
            flash("Account created. A Lab Manager must approve it before you can log in.", "success")
            return redirect(url_for("auth.login"))
    return render_template("signup.html", roles=ROLES)


@bp.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip().lower()
        user = User.query.filter_by(username=username).first()
        if not user or not user.check_password(request.form.get("password", "")):
            flash("Wrong username or password.", "danger")
        elif not user.approved:
            flash("Your account is waiting for approval.", "warning")
        else:
            login_user(user)
            return redirect(url_for("auth.home"))
    return render_template("login.html")


@bp.route("/logout", methods=["POST"])
@login_required
def logout():
    logout_user()
    return redirect(url_for("auth.login"))


@bp.route("/users")
@roles_required("manager")
def users():
    return render_template("users.html", users=User.query.order_by(User.approved, User.full_name).all())


@bp.route("/users/<int:user_id>/approve", methods=["POST"])
@roles_required("manager")
def approve(user_id):
    user = db.session.get(User, user_id) or abort(404)
    user.approved = True
    db.session.commit()
    flash(f"{user.full_name} approved.", "success")
    return redirect(url_for("auth.users"))
