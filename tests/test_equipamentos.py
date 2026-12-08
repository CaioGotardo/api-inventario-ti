import pytest

from app.extensions import db
from app.models import Colaborador, Emprestimo, Equipamento, agora


# ---------- criação ----------

def test_criar_equipamento(client):
    resp = client.post(
        "/equipamentos",
        json={"nome": " Monitor LG ", "tipo": "monitor", "patrimonio": "PAT-100"},
    )
    assert resp.status_code == 201
    corpo = resp.get_json()
    assert corpo["id"] > 0
    assert corpo["nome"] == "Monitor LG"  # espaços removidos
    assert corpo["status"] == "disponivel"
    assert resp.headers["Location"].endswith(f"/equipamentos/{corpo['id']}")


def test_criar_equipamento_em_manutencao(client):
    resp = client.post(
        "/equipamentos",
        json={"nome": "Mouse", "tipo": "periferico", "patrimonio": "P1", "status": "manutencao"},
    )
    assert resp.status_code == 201
    assert resp.get_json()["status"] == "manutencao"


def test_criar_sem_campos_obrigatorios_retorna_400(client):
    resp = client.post("/equipamentos", json={})
    assert resp.status_code == 400
    detalhes = resp.get_json()["erro"]["detalhes"]
    assert set(detalhes) == {"nome", "tipo", "patrimonio"}


@pytest.mark.parametrize(
    "dados, campo",
    [
        ({"nome": 123, "tipo": "x", "patrimonio": "P"}, "nome"),
        ({"nome": "   ", "tipo": "x", "patrimonio": "P"}, "nome"),
        ({"nome": "a" * 121, "tipo": "x", "patrimonio": "P"}, "nome"),
        ({"nome": "N", "tipo": "x", "patrimonio": "P", "status": "quebrado"}, "status"),
        ({"nome": "N", "tipo": "x", "patrimonio": "P", "status": "emprestado"}, "status"),
        ({"nome": "N", "tipo": "x", "patrimonio": "P", "cor": "azul"}, "cor"),
    ],
)
def test_criar_com_dados_invalidos_retorna_400(client, dados, campo):
    resp = client.post("/equipamentos", json=dados)
    assert resp.status_code == 400
    assert campo in resp.get_json()["erro"]["detalhes"]


def test_criar_com_json_malformado_retorna_400(client):
    resp = client.post("/equipamentos", data="{nome:", content_type="application/json")
    assert resp.status_code == 400
    assert resp.get_json()["erro"]["mensagem"] == "JSON malformado."


def test_criar_sem_content_type_json_retorna_400(client):
    resp = client.post("/equipamentos", data="nome=x")
    assert resp.status_code == 400
    assert resp.is_json


def test_criar_com_corpo_lista_retorna_400(client):
    resp = client.post("/equipamentos", json=[1, 2])
    assert resp.status_code == 400


def test_patrimonio_duplicado_retorna_409(client, novo_equipamento):
    novo_equipamento(patrimonio="PAT-DUP")
    resp = client.post(
        "/equipamentos", json={"nome": "Outro", "tipo": "notebook", "patrimonio": "PAT-DUP"}
    )
    assert resp.status_code == 409
    assert "patrimônio" in resp.get_json()["erro"]["mensagem"]


# ---------- leitura e listagem ----------

def test_obter_equipamento(client, novo_equipamento):
    eq = novo_equipamento()
    resp = client.get(f"/equipamentos/{eq['id']}")
    assert resp.status_code == 200
    assert resp.get_json() == eq


def test_obter_inexistente_retorna_404(client):
    resp = client.get("/equipamentos/999")
    assert resp.status_code == 404
    assert resp.get_json()["erro"]["codigo"] == 404


def test_listar_com_paginacao(client, novo_equipamento):
    for _ in range(5):
        novo_equipamento()

    resp = client.get("/equipamentos?page=2&per_page=2")
    assert resp.status_code == 200
    corpo = resp.get_json()
    assert corpo["total"] == 5
    assert corpo["paginas"] == 3
    assert corpo["pagina"] == 2
    assert corpo["por_pagina"] == 2
    assert [e["patrimonio"] for e in corpo["itens"]] == ["PAT-0003", "PAT-0004"]


def test_listar_pagina_alem_do_fim_retorna_lista_vazia(client, novo_equipamento):
    novo_equipamento()
    corpo = client.get("/equipamentos?page=10").get_json()
    assert corpo["itens"] == []
    assert corpo["total"] == 1


def test_listar_filtra_por_status_e_tipo(client, novo_equipamento):
    novo_equipamento(tipo="notebook")
    novo_equipamento(tipo="monitor", status="manutencao")
    novo_equipamento(tipo="Notebook", status="manutencao")

    corpo = client.get("/equipamentos?status=manutencao").get_json()
    assert corpo["total"] == 2
    assert all(e["status"] == "manutencao" for e in corpo["itens"])

    corpo = client.get("/equipamentos?status=manutencao&tipo=notebook").get_json()
    assert corpo["total"] == 1


@pytest.mark.parametrize(
    "query, campo",
    [
        ("status=quebrado", "status"),
        ("page=0", "page"),
        ("page=abc", "page"),
        ("per_page=101", "per_page"),
        ("per_page=-1", "per_page"),
    ],
)
def test_listar_com_parametros_invalidos_retorna_400(client, query, campo):
    resp = client.get(f"/equipamentos?{query}")
    assert resp.status_code == 400
    assert campo in resp.get_json()["erro"]["detalhes"]


# ---------- atualização ----------

def test_put_substitui_campos(client, novo_equipamento):
    eq = novo_equipamento()
    resp = client.put(
        f"/equipamentos/{eq['id']}",
        json={"nome": "Novo", "tipo": "desktop", "patrimonio": "PAT-NOVO", "status": "manutencao"},
    )
    assert resp.status_code == 200
    corpo = resp.get_json()
    assert (corpo["nome"], corpo["tipo"], corpo["patrimonio"], corpo["status"]) == (
        "Novo", "desktop", "PAT-NOVO", "manutencao",
    )


def test_put_incompleto_retorna_400(client, novo_equipamento):
    eq = novo_equipamento()
    resp = client.put(f"/equipamentos/{eq['id']}", json={"nome": "Só nome"})
    assert resp.status_code == 400


def test_patch_altera_apenas_campos_enviados(client, novo_equipamento):
    eq = novo_equipamento()
    resp = client.patch(f"/equipamentos/{eq['id']}", json={"status": "manutencao"})
    assert resp.status_code == 200
    corpo = resp.get_json()
    assert corpo["status"] == "manutencao"
    assert corpo["nome"] == eq["nome"]


def test_patch_vazio_retorna_400(client, novo_equipamento):
    eq = novo_equipamento()
    assert client.patch(f"/equipamentos/{eq['id']}", json={}).status_code == 400


def test_patch_mantendo_o_proprio_patrimonio_e_permitido(client, novo_equipamento):
    eq = novo_equipamento()
    resp = client.patch(f"/equipamentos/{eq['id']}", json={"patrimonio": eq["patrimonio"]})
    assert resp.status_code == 200


def test_patch_com_patrimonio_de_outro_retorna_409(client, novo_equipamento):
    a = novo_equipamento()
    b = novo_equipamento()
    resp = client.patch(f"/equipamentos/{b['id']}", json={"patrimonio": a["patrimonio"]})
    assert resp.status_code == 409


def test_atualizar_inexistente_retorna_404(client):
    assert client.patch("/equipamentos/999", json={"nome": "x"}).status_code == 404


def _emprestar_direto(equipamento_id, devolvido=False):
    """Cria um empréstimo direto no banco (o endpoint é testado em outro arquivo)."""
    eq = db.session.get(Equipamento, equipamento_id)
    co = Colaborador(nome="Teste", email=f"t{equipamento_id}@x.com", setor="TI")
    momento = agora()
    emp = Emprestimo(equipamento=eq, colaborador=co, data_retirada=momento)
    if devolvido:
        emp.data_devolucao = momento
    else:
        eq.status = "emprestado"
    db.session.add_all([co, emp])
    db.session.commit()


def test_nao_altera_status_de_equipamento_emprestado(client, novo_equipamento):
    eq = novo_equipamento()
    _emprestar_direto(eq["id"])
    resp = client.patch(f"/equipamentos/{eq['id']}", json={"status": "manutencao"})
    assert resp.status_code == 409


# ---------- remoção ----------

def test_remover_equipamento(client, novo_equipamento):
    eq = novo_equipamento()
    resp = client.delete(f"/equipamentos/{eq['id']}")
    assert resp.status_code == 204
    assert client.get(f"/equipamentos/{eq['id']}").status_code == 404


def test_remover_inexistente_retorna_404(client):
    assert client.delete("/equipamentos/999").status_code == 404


def test_remover_equipamento_emprestado_retorna_409(client, novo_equipamento):
    eq = novo_equipamento()
    _emprestar_direto(eq["id"])
    assert client.delete(f"/equipamentos/{eq['id']}").status_code == 409


def test_remover_equipamento_com_historico_retorna_409(client, novo_equipamento):
    eq = novo_equipamento()
    _emprestar_direto(eq["id"], devolvido=True)
    resp = client.delete(f"/equipamentos/{eq['id']}")
    assert resp.status_code == 409
    assert "histórico" in resp.get_json()["erro"]["mensagem"]
