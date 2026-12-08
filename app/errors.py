"""Erros da API e handlers que garantem respostas sempre em JSON."""
import logging

from flask import jsonify
from werkzeug.exceptions import HTTPException

logger = logging.getLogger(__name__)

MENSAGENS_PADRAO = {
    400: "Requisição inválida.",
    404: "Recurso não encontrado.",
    405: "Método não permitido para esta rota.",
    409: "Conflito com o estado atual do recurso.",
    415: "O corpo da requisição deve ser JSON (Content-Type: application/json).",
    500: "Erro interno do servidor.",
    503: "Serviço indisponível.",
}


class APIError(Exception):
    """Erro de negócio/validação que vira uma resposta JSON."""

    def __init__(self, status, mensagem=None, detalhes=None):
        super().__init__(mensagem)
        self.status = status
        self.mensagem = mensagem or MENSAGENS_PADRAO.get(status, "Erro.")
        self.detalhes = detalhes


class ValidationError(APIError):
    def __init__(self, detalhes, mensagem="Dados inválidos."):
        super().__init__(400, mensagem, detalhes)


class NotFoundError(APIError):
    def __init__(self, mensagem="Recurso não encontrado."):
        super().__init__(404, mensagem)


class ConflictError(APIError):
    def __init__(self, mensagem, detalhes=None):
        super().__init__(409, mensagem, detalhes)


def error_response(status, mensagem, detalhes=None):
    corpo = {"erro": {"codigo": status, "mensagem": mensagem}}
    if detalhes:
        corpo["erro"]["detalhes"] = detalhes
    return jsonify(corpo), status


def register_error_handlers(app):
    @app.errorhandler(APIError)
    def handle_api_error(err):
        return error_response(err.status, err.mensagem, err.detalhes)

    @app.errorhandler(HTTPException)
    def handle_http_exception(err):
        mensagem = MENSAGENS_PADRAO.get(err.code, err.description)
        return error_response(err.code, mensagem)

    @app.errorhandler(Exception)
    def handle_unexpected(err):
        logger.exception("Erro não tratado: %s", err)
        return error_response(500, MENSAGENS_PADRAO[500])
