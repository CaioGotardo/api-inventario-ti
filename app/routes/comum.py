"""Utilidades compartilhadas pelas rotas."""
from sqlalchemy.exc import IntegrityError

from ..errors import ConflictError, NotFoundError
from ..extensions import db


def obter_ou_404(modelo, id_, rotulo):
    obj = db.session.get(modelo, id_)
    if obj is None:
        raise NotFoundError(f"{rotulo} {id_} não encontrado.")
    return obj


def commit_ou_409(mensagens_por_constraint=None):
    """Faz commit; se o banco recusar por integridade, responde 409.

    Funciona como rede de segurança para corridas entre a verificação feita
    na aplicação e o commit (ex.: dois cadastros simultâneos com o mesmo e-mail).
    """
    try:
        db.session.commit()
    except IntegrityError as err:
        db.session.rollback()
        constraint = getattr(getattr(err.orig, "diag", None), "constraint_name", None)
        mensagem = (mensagens_por_constraint or {}).get(
            constraint, "Operação viola uma restrição de integridade."
        )
        raise ConflictError(mensagem)
