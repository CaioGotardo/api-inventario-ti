from flask import Blueprint, jsonify, request, url_for
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from ..errors import ConflictError, NotFoundError, ValidationError
from ..extensions import db
from ..models import (
    STATUS_DISPONIVEL,
    STATUS_EMPRESTADO,
    STATUS_MANUTENCAO,
    Colaborador,
    Emprestimo,
    Equipamento,
    agora,
)
from ..pagination import paginar
from ..validators import get_json_body, parse_id
from .comum import commit_ou_409, obter_ou_404

bp = Blueprint("emprestimos", __name__, url_prefix="/emprestimos")

MSG_JA_EMPRESTADO = "Equipamento já está emprestado."
CONSTRAINTS = {"uq_emprestimos_equipamento_aberto": MSG_JA_EMPRESTADO}
CAMPOS_CRIACAO = {"equipamento_id", "colaborador_id"}
STATUS_EMPRESTIMO = ("aberto", "devolvido")


def _query_base():
    return select(Emprestimo).options(
        selectinload(Emprestimo.equipamento), selectinload(Emprestimo.colaborador)
    )


def _filtro_id(nome):
    bruto = request.args.get(nome)
    if not bruto:
        return None
    try:
        valor = int(bruto)
    except ValueError:
        raise ValidationError({nome: "Deve ser um inteiro."})
    if valor < 1:
        raise ValidationError({nome: "Deve ser maior ou igual a 1."})
    return valor


@bp.get("")
def listar():
    query = _query_base().order_by(Emprestimo.data_retirada.desc(), Emprestimo.id.desc())

    status = request.args.get("status")
    if status:
        if status not in STATUS_EMPRESTIMO:
            raise ValidationError({"status": "Valor inválido. Opções: aberto, devolvido."})
        if status == "aberto":
            query = query.where(Emprestimo.data_devolucao.is_(None))
        else:
            query = query.where(Emprestimo.data_devolucao.is_not(None))

    equipamento_id = _filtro_id("equipamento_id")
    if equipamento_id:
        query = query.where(Emprestimo.equipamento_id == equipamento_id)

    colaborador_id = _filtro_id("colaborador_id")
    if colaborador_id:
        query = query.where(Emprestimo.colaborador_id == colaborador_id)

    return jsonify(paginar(query, Emprestimo.to_dict))


@bp.post("")
def registrar():
    dados = get_json_body()

    erros = {campo: "Campo não permitido." for campo in sorted(set(dados) - CAMPOS_CRIACAO)}
    equipamento_id, erro = parse_id(dados, "equipamento_id")
    if erro:
        erros["equipamento_id"] = erro
    colaborador_id, erro = parse_id(dados, "colaborador_id")
    if erro:
        erros["colaborador_id"] = erro
    if erros:
        raise ValidationError(erros)

    # Trava a linha do equipamento até o commit: duas requisições simultâneas
    # para o mesmo equipamento são serializadas e a segunda recebe 409.
    equipamento = db.session.execute(
        select(Equipamento).where(Equipamento.id == equipamento_id).with_for_update()
    ).scalar_one_or_none()
    if equipamento is None:
        raise NotFoundError(f"Equipamento {equipamento_id} não encontrado.")
    colaborador = obter_ou_404(Colaborador, colaborador_id, "Colaborador")

    if equipamento.status == STATUS_EMPRESTADO:
        raise ConflictError(MSG_JA_EMPRESTADO)
    if equipamento.status == STATUS_MANUTENCAO:
        raise ConflictError("Equipamento está em manutenção e não pode ser emprestado.")

    emprestimo = Emprestimo(equipamento=equipamento, colaborador=colaborador, data_retirada=agora())
    equipamento.status = STATUS_EMPRESTADO
    db.session.add(emprestimo)
    commit_ou_409(CONSTRAINTS)

    resp = jsonify(emprestimo.to_dict())
    resp.status_code = 201
    resp.headers["Location"] = url_for("emprestimos.obter", emprestimo_id=emprestimo.id)
    return resp


@bp.get("/<int:emprestimo_id>")
def obter(emprestimo_id):
    return jsonify(obter_ou_404(Emprestimo, emprestimo_id, "Empréstimo").to_dict())


@bp.post("/<int:emprestimo_id>/devolucao")
def devolver(emprestimo_id):
    emprestimo = db.session.execute(
        select(Emprestimo).where(Emprestimo.id == emprestimo_id).with_for_update()
    ).scalar_one_or_none()
    if emprestimo is None:
        raise NotFoundError(f"Empréstimo {emprestimo_id} não encontrado.")
    if not emprestimo.aberto:
        raise ConflictError("Este empréstimo já foi devolvido.")

    emprestimo.data_devolucao = agora()
    emprestimo.equipamento.status = STATUS_DISPONIVEL
    commit_ou_409()
    return jsonify(emprestimo.to_dict())
