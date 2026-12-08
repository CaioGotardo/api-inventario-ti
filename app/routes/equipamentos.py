from flask import Blueprint, jsonify, request, url_for
from sqlalchemy import func, select

from ..errors import ConflictError, ValidationError
from ..extensions import db
from ..models import STATUS_EMPRESTADO, STATUS_EQUIPAMENTO, Equipamento
from ..pagination import paginar
from ..validators import Schema, get_json_body
from .comum import commit_ou_409, obter_ou_404

bp = Blueprint("equipamentos", __name__, url_prefix="/equipamentos")

# "emprestado" é controlado apenas pelo fluxo de empréstimo/devolução.
STATUS_EDITAVEIS = set(STATUS_EQUIPAMENTO) - {STATUS_EMPRESTADO}

schema = Schema(
    nome={"required": True, "max": 120},
    tipo={"required": True, "max": 60},
    patrimonio={"required": True, "max": 50},
    status={"choices": set(STATUS_EQUIPAMENTO)},
)

MSG_PATRIMONIO_DUPLICADO = "Já existe um equipamento com este número de patrimônio."
CONSTRAINTS = {"equipamentos_patrimonio_key": MSG_PATRIMONIO_DUPLICADO}


def _validar(dados, parcial):
    limpos = schema.validate(dados, parcial=parcial)
    if limpos.get("status") == STATUS_EMPRESTADO:
        raise ValidationError(
            {"status": "Não é possível definir 'emprestado' manualmente; use POST /emprestimos."}
        )
    return limpos


def _checar_patrimonio_unico(patrimonio, ignorar_id=None):
    query = select(Equipamento.id).where(Equipamento.patrimonio == patrimonio)
    if ignorar_id is not None:
        query = query.where(Equipamento.id != ignorar_id)
    if db.session.execute(query).first():
        raise ConflictError(MSG_PATRIMONIO_DUPLICADO)


@bp.get("")
def listar():
    query = select(Equipamento).order_by(Equipamento.id)

    status = request.args.get("status")
    if status:
        if status not in STATUS_EQUIPAMENTO:
            raise ValidationError(
                {"status": "Valor inválido. Opções: " + ", ".join(STATUS_EQUIPAMENTO) + "."}
            )
        query = query.where(Equipamento.status == status)

    tipo = request.args.get("tipo")
    if tipo:
        query = query.where(func.lower(Equipamento.tipo) == tipo.strip().lower())

    return jsonify(paginar(query, Equipamento.to_dict))


@bp.post("")
def criar():
    dados = _validar(get_json_body(), parcial=False)
    _checar_patrimonio_unico(dados["patrimonio"])

    equipamento = Equipamento(**dados)
    db.session.add(equipamento)
    commit_ou_409(CONSTRAINTS)

    resp = jsonify(equipamento.to_dict())
    resp.status_code = 201
    resp.headers["Location"] = url_for("equipamentos.obter", equipamento_id=equipamento.id)
    return resp


@bp.get("/<int:equipamento_id>")
def obter(equipamento_id):
    return jsonify(obter_ou_404(Equipamento, equipamento_id, "Equipamento").to_dict())


@bp.route("/<int:equipamento_id>", methods=["PUT", "PATCH"])
def atualizar(equipamento_id):
    equipamento = obter_ou_404(Equipamento, equipamento_id, "Equipamento")
    dados = _validar(get_json_body(), parcial=request.method == "PATCH")

    if "patrimonio" in dados:
        _checar_patrimonio_unico(dados["patrimonio"], ignorar_id=equipamento.id)

    novo_status = dados.get("status")
    if (
        novo_status
        and equipamento.status == STATUS_EMPRESTADO
        and novo_status != STATUS_EMPRESTADO
    ):
        raise ConflictError(
            "Equipamento está emprestado; registre a devolução antes de alterar o status."
        )

    for campo, valor in dados.items():
        setattr(equipamento, campo, valor)
    commit_ou_409(CONSTRAINTS)
    return jsonify(equipamento.to_dict())


@bp.delete("/<int:equipamento_id>")
def remover(equipamento_id):
    equipamento = obter_ou_404(Equipamento, equipamento_id, "Equipamento")
    if equipamento.status == STATUS_EMPRESTADO:
        raise ConflictError("Equipamento está emprestado e não pode ser removido.")
    if equipamento.emprestimos.first() is not None:
        raise ConflictError(
            "Equipamento possui histórico de empréstimos e não pode ser removido."
        )

    db.session.delete(equipamento)
    commit_ou_409()
    return "", 204
