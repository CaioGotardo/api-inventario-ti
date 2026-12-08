import os

from dotenv import load_dotenv

load_dotenv()

_DEFAULT_DB = "postgresql+psycopg2://inventario:inventario@localhost:5433/inventario"
_DEFAULT_TEST_DB = "postgresql+psycopg2://inventario:inventario@localhost:5433/inventario_test"


class Config:
    SQLALCHEMY_DATABASE_URI = os.getenv("DATABASE_URL", _DEFAULT_DB)
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {"pool_pre_ping": True}
    JSON_SORT_KEYS = False

    PAGINACAO_PADRAO = 20
    PAGINACAO_MAXIMA = 100


class TestConfig(Config):
    TESTING = True
    SQLALCHEMY_DATABASE_URI = os.getenv("TEST_DATABASE_URL", _DEFAULT_TEST_DB)
