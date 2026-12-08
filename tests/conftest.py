import pytest
from sqlalchemy import text

from app import create_app
from app.config import TestConfig
from app.extensions import db


@pytest.fixture(scope="session")
def app():
    app = create_app(TestConfig)
    with app.app_context():
        db.drop_all()
        db.create_all()
        yield app
        db.session.remove()
        db.drop_all()


@pytest.fixture(autouse=True)
def _limpa_banco(app):
    """Deixa todas as tabelas vazias entre um teste e outro."""
    yield
    db.session.remove()
    tabelas = ", ".join(t.name for t in db.metadata.sorted_tables)
    if tabelas:
        db.session.execute(text(f"TRUNCATE {tabelas} RESTART IDENTITY CASCADE"))
        db.session.commit()


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def novo_equipamento(client):
    """Cria um equipamento via API e devolve o JSON da resposta."""
    contador = {"n": 0}

    def _criar(**campos):
        contador["n"] += 1
        dados = {
            "nome": "Notebook Dell",
            "tipo": "notebook",
            "patrimonio": f"PAT-{contador['n']:04d}",
            **campos,
        }
        resp = client.post("/equipamentos", json=dados)
        assert resp.status_code == 201, resp.get_json()
        return resp.get_json()

    return _criar


@pytest.fixture
def novo_colaborador(client):
    """Cria um colaborador via API e devolve o JSON da resposta."""
    contador = {"n": 0}

    def _criar(**campos):
        contador["n"] += 1
        dados = {
            "nome": "Maria Silva",
            "email": f"pessoa{contador['n']}@empresa.com",
            "setor": "Financeiro",
            **campos,
        }
        resp = client.post("/colaboradores", json=dados)
        assert resp.status_code == 201, resp.get_json()
        return resp.get_json()

    return _criar
