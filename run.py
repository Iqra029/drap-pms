from flask import Flask

from config import Config
from extensions import csrf, db, login_manager


def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)
    db.init_app(app)
    csrf.init_app(app)
    login_manager.init_app(app)

    from routes import analyst, auth, lab, receiving, reports
    for module in (auth, receiving, lab, analyst, reports):
        app.register_blueprint(module.bp)
    return app


if __name__ == "__main__":
    create_app().run(debug=False)
