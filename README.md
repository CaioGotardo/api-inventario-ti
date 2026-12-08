# API de Inventário e Empréstimo de Equipamentos de TI

API REST para cadastrar equipamentos e colaboradores e controlar empréstimos e devoluções.

**Stack:** Python 3.9+, Flask 3, Flask-SQLAlchemy, Flask-Migrate (Alembic), PostgreSQL 16 (via Docker Compose), python-dotenv e pytest.

---

## Como rodar (macOS)

Pré-requisitos: **Python 3.9+** e **Docker Desktop** aberto.

```bash
# 1. Variáveis de ambiente
cp .env.example .env

# 2. Banco de dados (cria os bancos "inventario" e "inventario_test")
docker compose up -d --wait

# 3. Ambiente Python
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# 4. Migrations
flask db upgrade

# 5. Subir a API em http://localhost:8000
flask run
```

> **Portas:** a API usa a **8000** porque, no macOS, a 5000 costuma estar ocupada pelo
> Receptor AirPlay. O Postgres é exposto na **5433** para não conflitar com um
> Postgres local na 5432. Ambas podem ser mudadas no `.env`
> (`FLASK_RUN_PORT`, `POSTGRES_PORT` + as URLs de banco).

### Testes

Os testes rodam contra o PostgreSQL real, no banco separado `inventario_test`
(as tabelas são criadas no início e limpas entre cada teste):

```bash
pytest -v
```

### Migrations

```bash
flask db migrate -m "descrição da mudança"   # gera uma nova migration a partir dos modelos
flask db upgrade                             # aplica
flask db downgrade                           # desfaz a última
```

### Parar / resetar o banco

```bash
docker compose down        # para o container (mantém os dados)
docker compose down -v     # para e APAGA o volume com os dados
```

---

## Modelo de dados

| Tabela | Campos |
|---|---|
| `equipamentos` | `id`, `nome`, `tipo`, `patrimonio` (único), `status` (`disponivel` \| `emprestado` \| `manutencao`), `criado_em` |
| `colaboradores` | `id`, `nome`, `email` (único, salvo em minúsculas), `setor`, `criado_em` |
| `emprestimos` | `id`, `equipamento_id`, `colaborador_id`, `data_retirada`, `data_devolucao` (nula enquanto aberto) |

Regras importantes:

- Um equipamento só pode ter **um empréstimo aberto** por vez. Isso é verificado na
  aplicação (com trava da linha do equipamento) **e** garantido no banco por um índice
  único parcial (`equipamento_id WHERE data_devolucao IS NULL`), então nem requisições
  simultâneas conseguem burlar a regra.
- O status `emprestado` é controlado **apenas** pelo fluxo de empréstimo/devolução.
  Não dá para definir esse status manualmente, nem tirar um equipamento desse status
  sem registrar a devolução.
- Equipamentos em `manutencao` não podem ser emprestados.
- Equipamentos e colaboradores com empréstimos (abertos ou no histórico) não podem ser
  removidos, para preservar o histórico.
- Datas são retornadas em ISO 8601 com fuso horário (UTC).

---

## Endpoints

| Método | Rota | Descrição |
|---|---|---|
| GET | `/health` | Status da API e do banco (200 ou 503) |
| GET | `/equipamentos` | Lista (filtros: `status`, `tipo`; paginação) |
| POST | `/equipamentos` | Cria |
| GET | `/equipamentos/<id>` | Detalha |
| PUT | `/equipamentos/<id>` | Atualiza tudo (`nome`, `tipo`, `patrimonio` obrigatórios) |
| PATCH | `/equipamentos/<id>` | Atualiza parcialmente |
| DELETE | `/equipamentos/<id>` | Remove (204) |
| GET | `/colaboradores` | Lista (filtro: `setor`; paginação) |
| POST | `/colaboradores` | Cria |
| GET/PUT/PATCH/DELETE | `/colaboradores/<id>` | Detalha / atualiza / remove |
| GET | `/emprestimos` | Lista (filtros: `status=aberto\|devolvido`, `equipamento_id`, `colaborador_id`; paginação) |
| POST | `/emprestimos` | Registra empréstimo |
| GET | `/emprestimos/<id>` | Detalha |
| POST | `/emprestimos/<id>/devolucao` | Registra devolução |

### Paginação

Todas as listagens aceitam `?page=` (padrão 1) e `?per_page=` (padrão 20, máximo 100) e
respondem neste formato:

```json
{
  "itens": [ ... ],
  "pagina": 1,
  "por_pagina": 20,
  "total": 42,
  "paginas": 3
}
```

### Erros

Todo erro é JSON, no formato:

```json
{
  "erro": {
    "codigo": 400,
    "mensagem": "Dados inválidos.",
    "detalhes": { "email": "E-mail inválido.", "setor": "Campo obrigatório." }
  }
}
```

| Código | Quando |
|---|---|
| 400 | JSON malformado ou ausente, campo obrigatório faltando, tipo errado, campo desconhecido, valor fora das opções, paginação/filtro inválido |
| 404 | Recurso ou rota inexistente |
| 405 | Método não suportado na rota |
| 409 | Patrimônio/e-mail duplicado, equipamento já emprestado ou em manutenção, devolução repetida, remoção de registro com empréstimos |

---

## Exemplos com curl

```bash
BASE=http://localhost:8000
```

**Health check**

```bash
curl -s $BASE/health
# {"status":"ok","banco_de_dados":"ok"}
```

**Criar equipamento**

```bash
curl -s -X POST $BASE/equipamentos \
  -H "Content-Type: application/json" \
  -d '{"nome": "Notebook Dell Latitude 5440", "tipo": "notebook", "patrimonio": "PAT-0001"}'
# 201 {"id":1,"nome":"Notebook Dell Latitude 5440","tipo":"notebook","patrimonio":"PAT-0001","status":"disponivel","criado_em":"..."}
```

**Criar colaborador**

```bash
curl -s -X POST $BASE/colaboradores \
  -H "Content-Type: application/json" \
  -d '{"nome": "Ana Lima", "email": "ana.lima@empresa.com", "setor": "Financeiro"}'
```

**Listar equipamentos disponíveis, 10 por página**

```bash
curl -s "$BASE/equipamentos?status=disponivel&per_page=10&page=1"
```

**Listar colaboradores de um setor**

```bash
curl -s "$BASE/colaboradores?setor=Financeiro"
```

**Atualizar parcialmente (colocar em manutenção)**

```bash
curl -s -X PATCH $BASE/equipamentos/1 \
  -H "Content-Type: application/json" \
  -d '{"status": "manutencao"}'
```

**Registrar empréstimo**

```bash
curl -s -X POST $BASE/emprestimos \
  -H "Content-Type: application/json" \
  -d '{"equipamento_id": 1, "colaborador_id": 1}'
# 201 {"id":1,"status":"aberto","equipamento":{...},"colaborador":{...},"data_retirada":"...","data_devolucao":null}
```

**Tentar emprestar o mesmo equipamento de novo → 409**

```bash
curl -s -X POST $BASE/emprestimos \
  -H "Content-Type: application/json" \
  -d '{"equipamento_id": 1, "colaborador_id": 2}'
# 409 {"erro":{"codigo":409,"mensagem":"Equipamento já está emprestado."}}
```

**Listar empréstimos em aberto de um colaborador**

```bash
curl -s "$BASE/emprestimos?status=aberto&colaborador_id=1"
```

**Registrar devolução**

```bash
curl -s -X POST $BASE/emprestimos/1/devolucao
# 200 {"id":1,"status":"devolvido",...,"data_devolucao":"..."}
```

**Erro de validação → 400**

```bash
curl -s -X POST $BASE/colaboradores \
  -H "Content-Type: application/json" \
  -d '{"nome": "Sem email"}'
# 400 {"erro":{"codigo":400,"mensagem":"Dados inválidos.","detalhes":{"email":"Campo obrigatório.","setor":"Campo obrigatório."}}}
```

**Remover**

```bash
curl -s -o /dev/null -w "%{http_code}\n" -X DELETE $BASE/colaboradores/2
# 204
```

> Dica: use `curl -i` para ver o código de status e os cabeçalhos (como `Location`
> nas criações), ou adicione `| python3 -m json.tool` para formatar o JSON.

---

## Estrutura

```
app/
├── __init__.py        # create_app(): config, extensões, blueprints, handlers de erro
├── config.py          # Config e TestConfig (lidas do .env)
├── extensions.py      # db (SQLAlchemy) e migrate
├── models.py          # Equipamento, Colaborador, Emprestimo
├── errors.py          # APIError e handlers que respondem sempre em JSON
├── validators.py      # validação dos payloads
├── pagination.py      # ?page / ?per_page
└── routes/            # health, equipamentos, colaboradores, emprestimos
migrations/            # Alembic (Flask-Migrate)
tests/                 # pytest
docker/                # script de init do Postgres (cria o banco de testes)
docker-compose.yml
wsgi.py
```
