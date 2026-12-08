import pytest

from app.extensions import db
from app.models import Colaborador, Emprestimo, Equipamento, agora


def test_criar_colaborador_normaliza_email(client):
    resp = client.post(
        "/colaboradores",
        json={"nome": "João Souza", "email": "  Joao.Souza@Empresa.COM ", "setor": "TI"},
    )
    assert resp.status_code == 201
    corpo = resp.get_json()
    assert corpo["email"] == "joao.souza@empresa.com"
    assert corpo["nome"] == "João Souza"
    assert resp.headers["Location"].endswith(f"/colaboradores/{corpo['id']}")


def test_criar_sem_campos_obrigatorios_retorna_400(client):
    resp = client.post("/colaboradores", json={"nome": "Só nome"})
    assert resp.status_code == 400
    assert set(resp.get_json()["erro"]["detalhes"]) == {"email", "setor"}


@pytest.mark.parametrize("email", ["sem-arroba", "a@b", "a b@c.com", "@empresa.com", 42])
def test_email_invalido_retorna_400(client, email):
    resp = client.post("/colaboradores", json={"nome": "X", "email": email, "setor": "TI"})
    assert resp.status_code == 400
    assert "email" in resp.get_json()["erro"]["detalhes"]


def test_email_duplicado_retorna_409_ignorando_maiusculas(client, novo_colaborador):
    novo_colaborador(email="ana@empresa.com")
    resp = client.post(
        "/colaboradores", json={"nome": "Outra Ana", "email": "ANA@empresa.com", "setor": "RH"}
    )
    assert resp.status_code == 409
    assert "e-mail" in resp.get_json()["erro"]["mensagem"]


def test_obter_colaborador(client, novo_colaborador):
    co = novo_colaborador()
    resp = client.get(f"/colaboradores/{co['id']}")
    assert resp.status_code == 200
    assert resp.get_json() == co


def test_obter_inexistente_retorna_404(client):
    assert client.get("/colaboradores/999").status_code == 404


def test_listar_com_filtro_por_setor_e_paginacao(client, novo_colaborador):
    for _ in range(3):
        novo_colaborador(setor="TI")
    novo_colaborador(setor="RH")

    corpo = client.get("/colaboradores?setor=ti&per_page=2").get_json()
    assert corpo["total"] == 3
    assert corpo["paginas"] == 2
    assert len(corpo["itens"]) == 2
    assert all(c["setor"] == "TI" for c in corpo["itens"])

    assert client.get("/colaboradores").get_json()["total"] == 4


def test_listar_com_paginacao_invalida_retorna_400(client):
    assert client.get("/colaboradores?per_page=500").status_code == 400


def test_put_e_patch(client, novo_colaborador):
    co = novo_colaborador()
    resp = client.put(
        f"/colaboradores/{co['id']}",
        json={"nome": "Novo Nome", "email": "novo@empresa.com", "setor": "Jurídico"},
    )
    assert resp.status_code == 200
    assert resp.get_json()["setor"] == "Jurídico"

    resp = client.patch(f"/colaboradores/{co['id']}", json={"setor": "Compras"})
    assert resp.status_code == 200
    corpo = resp.get_json()
    assert corpo["setor"] == "Compras"
    assert corpo["email"] == "novo@empresa.com"


def test_put_incompleto_retorna_400(client, novo_colaborador):
    co = novo_colaborador()
    assert client.put(f"/colaboradores/{co['id']}", json={"setor": "X"}).status_code == 400


def test_patch_com_email_de_outro_retorna_409(client, novo_colaborador):
    a = novo_colaborador()
    b = novo_colaborador()
    resp = client.patch(f"/colaboradores/{b['id']}", json={"email": a["email"]})
    assert resp.status_code == 409


def test_patch_campo_desconhecido_retorna_400(client, novo_colaborador):
    co = novo_colaborador()
    resp = client.patch(f"/colaboradores/{co['id']}", json={"cargo": "Dev"})
    assert resp.status_code == 400


def test_remover_colaborador(client, novo_colaborador):
    co = novo_colaborador()
    assert client.delete(f"/colaboradores/{co['id']}").status_code == 204
    assert client.get(f"/colaboradores/{co['id']}").status_code == 404


def test_remover_inexistente_retorna_404(client):
    assert client.delete("/colaboradores/999").status_code == 404


@pytest.mark.parametrize("devolvido, trecho", [(False, "em aberto"), (True, "histórico")])
def test_remover_colaborador_com_emprestimos_retorna_409(client, novo_colaborador, devolvido, trecho):
    co = novo_colaborador()
    eq = Equipamento(nome="Note", tipo="notebook", patrimonio="PX")
    momento = agora()
    emp = Emprestimo(
        equipamento=eq,
        colaborador=db.session.get(Colaborador, co["id"]),
        data_retirada=momento,
        data_devolucao=momento if devolvido else None,
    )
    db.session.add_all([eq, emp])
    db.session.commit()

    resp = client.delete(f"/colaboradores/{co['id']}")
    assert resp.status_code == 409
    assert trecho in resp.get_json()["erro"]["mensagem"]
