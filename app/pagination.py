from flask import current_app, request

from .errors import ValidationError
from .extensions import db


def _inteiro_positivo(nome, padrao):
    bruto = request.args.get(nome)
    if bruto is None or bruto == "":
        return padrao
    try:
        valor = int(bruto)
    except ValueError:
        raise ValidationError({nome: "Deve ser um inteiro."})
    if valor < 1:
        raise ValidationError({nome: "Deve ser maior ou igual a 1."})
    return valor


def paginar(query, serializer):
    """Aplica ?page=&per_page= a um select() e devolve o envelope padrão."""
    pagina = _inteiro_positivo("page", 1)
    por_pagina = _inteiro_positivo("per_page", current_app.config["PAGINACAO_PADRAO"])
    maximo = current_app.config["PAGINACAO_MAXIMA"]
    if por_pagina > maximo:
        raise ValidationError({"per_page": f"Deve ser no máximo {maximo}."})

    resultado = db.paginate(query, page=pagina, per_page=por_pagina, error_out=False)
    return {
        "itens": [serializer(item) for item in resultado.items],
        "pagina": pagina,
        "por_pagina": por_pagina,
        "total": resultado.total,
        "paginas": resultado.pages,
    }
