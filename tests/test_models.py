"""Garantias de integridade aplicadas pelo próprio banco."""
import pytest
from sqlalchemy.exc import IntegrityError

from app.extensions import db
from app.models import Colaborador, Emprestimo, Equipamento, agora


@pytest.fixture
def equip_e_colab(app):
    eq = Equipamento(nome="Notebook", tipo="notebook", patrimonio="PAT-1")
    co = Colaborador(nome="Ana", email="ana@empresa.com", setor="TI")
    db.session.add_all([eq, co])
    db.session.commit()
    return eq, co


def test_indice_parcial_impede_dois_emprestimos_abertos(equip_e_colab):
    eq, co = equip_e_colab
    db.session.add(Emprestimo(equipamento=eq, colaborador=co))
    db.session.commit()

    db.session.add(Emprestimo(equipamento=eq, colaborador=co))
    with pytest.raises(IntegrityError):
        db.session.commit()
    db.session.rollback()


def test_indice_parcial_permite_novo_emprestimo_apos_devolucao(equip_e_colab):
    eq, co = equip_e_colab
    primeiro = Emprestimo(equipamento=eq, colaborador=co)
    db.session.add(primeiro)
    db.session.commit()
    primeiro.data_devolucao = agora()
    db.session.commit()

    db.session.add(Emprestimo(equipamento=eq, colaborador=co))
    db.session.commit()
    assert eq.emprestimos.count() == 2


def test_status_invalido_bloqueado_pelo_banco(app):
    db.session.add(Equipamento(nome="X", tipo="y", patrimonio="P", status="quebrado"))
    with pytest.raises(IntegrityError):
        db.session.commit()
    db.session.rollback()
