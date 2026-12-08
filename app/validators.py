"""Validação simples de payloads JSON, sem dependências externas."""
import re

from flask import request

from .errors import APIError, ValidationError

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def get_json_body():
    """Retorna o corpo JSON como dict ou lança 400."""
    if not request.is_json:
        raise APIError(400, "O corpo da requisição deve ser JSON (Content-Type: application/json).")
    dados = request.get_json(silent=True)
    if dados is None:
        raise APIError(400, "JSON malformado.")
    if not isinstance(dados, dict):
        raise APIError(400, "O corpo da requisição deve ser um objeto JSON.")
    return dados


class Schema:
    """Descreve campos de texto e valida um payload.

    campos: {nome: {"max": int, "required": bool, "choices": set, "email": bool}}
    """

    def __init__(self, **campos):
        self.campos = campos

    def validate(self, dados, parcial=False):
        erros = {}
        limpos = {}

        desconhecidos = set(dados) - set(self.campos)
        for campo in sorted(desconhecidos):
            erros[campo] = "Campo não permitido."

        for nome, regras in self.campos.items():
            if nome not in dados:
                if regras.get("required") and not parcial:
                    erros[nome] = "Campo obrigatório."
                continue

            valor = dados[nome]
            if not isinstance(valor, str):
                erros[nome] = "Deve ser um texto."
                continue

            valor = valor.strip()
            if not valor:
                erros[nome] = "Não pode ser vazio."
                continue

            maximo = regras.get("max")
            if maximo and len(valor) > maximo:
                erros[nome] = f"Deve ter no máximo {maximo} caracteres."
                continue

            if regras.get("email"):
                valor = valor.lower()
                if not EMAIL_RE.match(valor):
                    erros[nome] = "E-mail inválido."
                    continue

            choices = regras.get("choices")
            if choices and valor not in choices:
                erros[nome] = "Valor inválido. Opções: " + ", ".join(sorted(choices)) + "."
                continue

            limpos[nome] = valor

        if parcial and not dados:
            erros["_"] = "Informe ao menos um campo para atualizar."

        if erros:
            raise ValidationError(erros)
        return limpos


def parse_id(dados, campo):
    """Lê um id inteiro positivo de um payload."""
    valor = dados.get(campo)
    if valor is None:
        return None, "Campo obrigatório."
    if isinstance(valor, bool) or not isinstance(valor, int) or valor < 1:
        return None, "Deve ser um inteiro positivo."
    return valor, None
