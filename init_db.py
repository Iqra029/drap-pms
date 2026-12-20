"""Run once: creates the database, the tables and the first Lab Manager."""
from getpass import getpass

import pymysql

from config import Config
from extensions import db
from models import User
from run import create_app

connection = pymysql.connect(host=Config.DB_HOST, port=Config.DB_PORT,
                             user=Config.DB_USER, password=Config.DB_PASSWORD)
with connection.cursor() as cursor:
    cursor.execute(f"CREATE DATABASE IF NOT EXISTS `{Config.DB_NAME}` CHARACTER SET utf8mb4")
connection.close()

with create_app().app_context():
    db.create_all()
    if not User.query.filter_by(role="manager", approved=True).first():
        print("Create the first Lab Manager account")
        username = input("Username: ").strip().lower()
        password = getpass("Password (8+ characters): ")
        if not username or len(password) < 8:
            raise SystemExit("Username is required and password needs 8+ characters.")
        user = User(full_name="Lab Manager", username=username, role="manager", approved=True)
        user.set_password(password)
        db.session.add(user)
        db.session.commit()
    print("Database is ready.")
