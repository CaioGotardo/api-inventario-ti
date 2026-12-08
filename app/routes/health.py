from flask import Blueprint, jsonify
from sqlalchemy import text

from ..extensions import db

bp = Blueprint("health", __name__)


@bp.get("/health")
def health():
    try:
        db.session.execute(text("SELECT 1"))
        banco = "ok"
    except Exception:
        db.session.rollback()
        banco = "indisponivel"

    status = 200 if banco == "ok" else 503
    return jsonify({"status": "ok" if status == 200 else "erro", "banco_de_dados": banco}), status
