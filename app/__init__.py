from flask import Flask

from .config import Config
from .errors import register_error_handlers
from .extensions import db, migrate


def create_app(config_class=Config):
    app = Flask(__name__)
    app.config.from_object(config_class)
    app.json.sort_keys = False
    app.json.ensure_ascii = False

    db.init_app(app)
    migrate.init_app(app, db)

    from . import models  # noqa: F401  (registra os modelos para o Flask-Migrate)
    from .routes import colaboradores, emprestimos, equipamentos, health

    app.register_blueprint(health.bp)
    app.register_blueprint(equipamentos.bp)
    app.register_blueprint(colaboradores.bp)
    app.register_blueprint(emprestimos.bp)

    register_error_handlers(app)
    return app
