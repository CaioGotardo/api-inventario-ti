def test_health_ok(client):
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.get_json() == {"status": "ok", "banco_de_dados": "ok"}


def test_rota_inexistente_retorna_404_em_json(client):
    resp = client.get("/nao-existe")
    assert resp.status_code == 404
    assert resp.is_json
    erro = resp.get_json()["erro"]
    assert erro["codigo"] == 404
    assert erro["mensagem"]


def test_metodo_nao_permitido_retorna_405_em_json(client):
    resp = client.delete("/health")
    assert resp.status_code == 405
    assert resp.get_json()["erro"]["codigo"] == 405
