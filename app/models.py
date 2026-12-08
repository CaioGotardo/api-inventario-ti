from datetime import datetime, timezone

from sqlalchemy import CheckConstraint, Index, text

from .extensions import db

STATUS_DISPONIVEL = "disponivel"
STATUS_EMPRESTADO = "emprestado"
STATUS_MANUTENCAO = "manutencao"
STATUS_EQUIPAMENTO = (STATUS_DISPONIVEL, STATUS_EMPRESTADO, STATUS_MANUTENCAO)


def agora():
    return datetime.now(timezone.utc)


def _iso(valor):
    return valor.isoformat() if valor else None


class Equipamento(db.Model):
    __tablename__ = "equipamentos"
    __table_args__ = (
        CheckConstraint(
            "status IN ('disponivel', 'emprestado', 'manutencao')",
            name="ck_equipamentos_status",
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    nome = db.Column(db.String(120), nullable=False)
    tipo = db.Column(db.String(60), nullable=False, index=True)
    patrimonio = db.Column(db.String(50), nullable=False, unique=True)
    status = db.Column(
        db.String(20), nullable=False, default=STATUS_DISPONIVEL,
        server_default=STATUS_DISPONIVEL, index=True,
    )
    criado_em = db.Column(db.DateTime(timezone=True), nullable=False, default=agora)

    emprestimos = db.relationship("Emprestimo", back_populates="equipamento", lazy="dynamic")

    def resumo(self):
        return {"id": self.id, "nome": self.nome, "patrimonio": self.patrimonio}

    def to_dict(self):
        return {
            "id": self.id,
            "nome": self.nome,
            "tipo": self.tipo,
            "patrimonio": self.patrimonio,
            "status": self.status,
            "criado_em": _iso(self.criado_em),
        }


class Colaborador(db.Model):
    __tablename__ = "colaboradores"

    id = db.Column(db.Integer, primary_key=True)
    nome = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(254), nullable=False, unique=True)
    setor = db.Column(db.String(80), nullable=False, index=True)
    criado_em = db.Column(db.DateTime(timezone=True), nullable=False, default=agora)

    emprestimos = db.relationship("Emprestimo", back_populates="colaborador", lazy="dynamic")

    def resumo(self):
        return {"id": self.id, "nome": self.nome, "email": self.email}

    def to_dict(self):
        return {
            "id": self.id,
            "nome": self.nome,
            "email": self.email,
            "setor": self.setor,
            "criado_em": _iso(self.criado_em),
        }


class Emprestimo(db.Model):
    __tablename__ = "emprestimos"
    __table_args__ = (
        # Garante no banco que um equipamento tem no máximo um empréstimo aberto.
        Index(
            "uq_emprestimos_equipamento_aberto",
            "equipamento_id",
            unique=True,
            postgresql_where=text("data_devolucao IS NULL"),
        ),
        CheckConstraint(
            "data_devolucao IS NULL OR data_devolucao >= data_retirada",
            name="ck_emprestimos_datas",
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    equipamento_id = db.Column(
        db.Integer, db.ForeignKey("equipamentos.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    colaborador_id = db.Column(
        db.Integer, db.ForeignKey("colaboradores.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    data_retirada = db.Column(db.DateTime(timezone=True), nullable=False, default=agora)
    data_devolucao = db.Column(db.DateTime(timezone=True), nullable=True)

    equipamento = db.relationship("Equipamento", back_populates="emprestimos")
    colaborador = db.relationship("Colaborador", back_populates="emprestimos")

    @property
    def aberto(self):
        return self.data_devolucao is None

    def to_dict(self):
        return {
            "id": self.id,
            "status": "aberto" if self.aberto else "devolvido",
            "equipamento": self.equipamento.resumo(),
            "colaborador": self.colaborador.resumo(),
            "data_retirada": _iso(self.data_retirada),
            "data_devolucao": _iso(self.data_devolucao),
        }
