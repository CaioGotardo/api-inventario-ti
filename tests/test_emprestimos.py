import pytest


@pytest.fixture
def emprestar(client):
    def _emprestar(equipamento_id, colaborador_id):
        return client.post(
            "/emprestimos",
            json={"equipamento_id": equipamento_id, "colaborador_id": colaborador_id},
        )

    return _emprestar


def test_registrar_emprestimo(client, novo_equipamento, novo_colaborador, emprestar):
    eq = novo_equipamento()
    co = novo_colaborador()

    resp = emprestar(eq["id"], co["id"])
    assert resp.status_code == 201
    corpo = resp.get_json()
    assert corpo["status"] == "aberto"
    assert corpo["equipamento"]["id"] == eq["id"]
    assert corpo["colaborador"]["id"] == co["id"]
    assert corpo["data_retirada"]
    assert corpo["data_devolucao"] is None
    assert resp.headers["Location"].endswith(f"/emprestimos/{corpo['id']}")

    assert client.get(f"/equipamentos/{eq['id']}").get_json()["status"] == "emprestado"


def test_equipamento_ja_emprestado_retorna_409(client, novo_equipamento, novo_colaborador, emprestar):
    eq = novo_equipamento()
    a = novo_colaborador()
    b = novo_colaborador()
    assert emprestar(eq["id"], a["id"]).status_code == 201

    resp = emprestar(eq["id"], b["id"])
    assert resp.status_code == 409
    assert resp.get_json()["erro"]["mensagem"] == "Equipamento já está emprestado."
    assert client.get("/emprestimos").get_json()["total"] == 1


def test_equipamento_em_manutencao_retorna_409(novo_equipamento, novo_colaborador, emprestar):
    eq = novo_equipamento(status="manutencao")
    co = novo_colaborador()
    resp = emprestar(eq["id"], co["id"])
    assert resp.status_code == 409
    assert "manutenção" in resp.get_json()["erro"]["mensagem"]


def test_emprestimo_com_equipamento_inexistente_retorna_404(novo_colaborador, emprestar):
    co = novo_colaborador()
    resp = emprestar(999, co["id"])
    assert resp.status_code == 404
    assert "Equipamento" in resp.get_json()["erro"]["mensagem"]


def test_emprestimo_com_colaborador_inexistente_retorna_404(novo_equipamento, emprestar):
    eq = novo_equipamento()
    resp = emprestar(eq["id"], 999)
    assert resp.status_code == 404
    assert "Colaborador" in resp.get_json()["erro"]["mensagem"]


@pytest.mark.parametrize(
    "dados, campos",
    [
        ({}, {"equipamento_id", "colaborador_id"}),
        ({"equipamento_id": "1", "colaborador_id": 1}, {"equipamento_id"}),
        ({"equipamento_id": 1, "colaborador_id": 0}, {"colaborador_id"}),
        ({"equipamento_id": True, "colaborador_id": 1.5}, {"equipamento_id", "colaborador_id"}),
        ({"equipamento_id": 1, "colaborador_id": 1, "obs": "x"}, {"obs"}),
    ],
)
def test_emprestimo_com_dados_invalidos_retorna_400(client, dados, campos):
    resp = client.post("/emprestimos", json=dados)
    assert resp.status_code == 400
    assert set(resp.get_json()["erro"]["detalhes"]) == campos


def test_devolucao(client, novo_equipamento, novo_colaborador, emprestar):
    eq = novo_equipamento()
    co = novo_colaborador()
    emp = emprestar(eq["id"], co["id"]).get_json()

    resp = client.post(f"/emprestimos/{emp['id']}/devolucao")
    assert resp.status_code == 200
    corpo = resp.get_json()
    assert corpo["status"] == "devolvido"
    assert corpo["data_devolucao"] >= corpo["data_retirada"]
    assert client.get(f"/equipamentos/{eq['id']}").get_json()["status"] == "disponivel"


def test_devolucao_repetida_retorna_409(client, novo_equipamento, novo_colaborador, emprestar):
    emp = emprestar(novo_equipamento()["id"], novo_colaborador()["id"]).get_json()
    assert client.post(f"/emprestimos/{emp['id']}/devolucao").status_code == 200
    resp = client.post(f"/emprestimos/{emp['id']}/devolucao")
    assert resp.status_code == 409


def test_devolucao_inexistente_retorna_404(client):
    assert client.post("/emprestimos/999/devolucao").status_code == 404


def test_reemprestar_apos_devolucao(client, novo_equipamento, novo_colaborador, emprestar):
    eq = novo_equipamento()
    a = novo_colaborador()
    b = novo_colaborador()
    emp = emprestar(eq["id"], a["id"]).get_json()
    client.post(f"/emprestimos/{emp['id']}/devolucao")

    resp = emprestar(eq["id"], b["id"])
    assert resp.status_code == 201
    assert resp.get_json()["colaborador"]["id"] == b["id"]


def test_obter_emprestimo(client, novo_equipamento, novo_colaborador, emprestar):
    emp = emprestar(novo_equipamento()["id"], novo_colaborador()["id"]).get_json()
    resp = client.get(f"/emprestimos/{emp['id']}")
    assert resp.status_code == 200
    assert resp.get_json() == emp
    assert client.get("/emprestimos/999").status_code == 404


def test_listar_com_filtros_e_paginacao(client, novo_equipamento, novo_colaborador, emprestar):
    ana = novo_colaborador()
    beto = novo_colaborador()
    equipamentos = [novo_equipamento() for _ in range(3)]

    e1 = emprestar(equipamentos[0]["id"], ana["id"]).get_json()
    emprestar(equipamentos[1]["id"], ana["id"])
    emprestar(equipamentos[2]["id"], beto["id"])
    client.post(f"/emprestimos/{e1['id']}/devolucao")

    assert client.get("/emprestimos").get_json()["total"] == 3
    assert client.get("/emprestimos?status=aberto").get_json()["total"] == 2

    devolvidos = client.get("/emprestimos?status=devolvido").get_json()
    assert [e["id"] for e in devolvidos["itens"]] == [e1["id"]]

    assert client.get(f"/emprestimos?colaborador_id={ana['id']}").get_json()["total"] == 2
    assert (
        client.get(f"/emprestimos?equipamento_id={equipamentos[2]['id']}").get_json()["total"] == 1
    )

    pagina = client.get("/emprestimos?per_page=2&page=2").get_json()
    assert pagina["paginas"] == 2
    assert len(pagina["itens"]) == 1


@pytest.mark.parametrize("query", ["status=perdido", "colaborador_id=abc", "equipamento_id=0"])
def test_listar_com_filtro_invalido_retorna_400(client, query):
    assert client.get(f"/emprestimos?{query}").status_code == 400


def test_nao_remove_equipamento_emprestado_pela_api(client, novo_equipamento, novo_colaborador, emprestar):
    eq = novo_equipamento()
    emprestar(eq["id"], novo_colaborador()["id"])
    assert client.delete(f"/equipamentos/{eq['id']}").status_code == 409


def test_emprestimos_simultaneos_do_mesmo_equipamento(app, novo_equipamento, novo_colaborador):
    """10 requisições concorrentes: exatamente uma vence, as demais recebem 409."""
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier

    eq = novo_equipamento()
    colaboradores = [novo_colaborador() for _ in range(10)]
    barreira = Barrier(len(colaboradores))

    def tentar(co):
        cliente = app.test_client()
        barreira.wait()
        return cliente.post(
            "/emprestimos", json={"equipamento_id": eq["id"], "colaborador_id": co["id"]}
        ).status_code

    with ThreadPoolExecutor(max_workers=len(colaboradores)) as pool:
        codigos = list(pool.map(tentar, colaboradores))

    assert sorted(codigos) == [201] + [409] * 9
