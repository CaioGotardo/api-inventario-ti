from flask import Blueprint, jsonify, request, url_for
from sqlalchemy import func, select

from ..errors import ConflictError
from ..extensions import db
from ..models import Colaborador, Emprestimo
from ..pagination import paginar
from ..validators import Schema, get_json_body
from .comum import commit_ou_409, obter_ou_404

bp = Blueprint("colaboradores", __name__, url_prefix="/colaboradores")

schema = Schema(
    nome={"required": True, "max": 120},
    email={"required": True, "max": 254, "email": True},
    setor={"required": True, "max": 80},
)

MSG_EMAIL_DUPLICADO = "Já existe um colaborador com este e-mail."
CONSTRAINTS = {"colaboradores_email_key": MSG_EMAIL_DUPLICADO}


def _checar_email_unico(email, ignorar_id=None):
    query = select(Colaborador.id).where(Colaborador.email == email)
    if ignorar_id is not None:
        query = query.where(Colaborador.id != ignorar_id)
    if db.session.execute(query).first():
        raise ConflictError(MSG_EMAIL_DUPLICADO)


@bp.get("")
def listar():
    query = select(Colaborador).order_by(Colaborador.id)

    setor = request.args.get("setor")
    if setor:
        query = query.where(func.lower(Colaborador.setor) == setor.strip().lower())

    return jsonify(paginar(query, Colaborador.to_dict))


@bp.post("")
def criar():
    dados = schema.validate(get_json_body())
    _checar_email_unico(dados["email"])

    colaborador = Colaborador(**dados)
    db.session.add(colaborador)
    commit_ou_409(CONSTRAINTS)

    resp = jsonify(colaborador.to_dict())
    resp.status_code = 201
    resp.headers["Location"] = url_for("colaboradores.obter", colaborador_id=colaborador.id)
    return resp


@bp.get("/<int:colaborador_id>")
def obter(colaborador_id):
    return jsonify(obter_ou_404(Colaborador, colaborador_id, "Colaborador").to_dict())


@bp.route("/<int:colaborador_id>", methods=["PUT", "PATCH"])
def atualizar(colaborador_id):
    colaborador = obter_ou_404(Colaborador, colaborador_id, "Colaborador")
    dados = schema.validate(get_json_body(), parcial=request.method == "PATCH")

    if "email" in dados:
        _checar_email_unico(dados["email"], ignorar_id=colaborador.id)

    for campo, valor in dados.items():
        setattr(colaborador, campo, valor)
    commit_ou_409(CONSTRAINTS)
    return jsonify(colaborador.to_dict())


@bp.delete("/<int:colaborador_id>")
def remover(colaborador_id):
    colaborador = obter_ou_404(Colaborador, colaborador_id, "Colaborador")
    if colaborador.emprestimos.filter(Emprestimo.data_devolucao.is_(None)).first():
        raise ConflictError("Colaborador possui empréstimo em aberto e não pode ser removido.")
    if colaborador.emprestimos.first() is not None:
        raise ConflictError(
            "Colaborador possui histórico de empréstimos e não pode ser removido."
        )

    db.session.delete(colaborador)
    commit_ou_409()
    return "", 204
