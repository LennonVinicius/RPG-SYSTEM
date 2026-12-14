# F01 — Fundação Python (parte A)

Status: implementação parcial; não homologada. Base: 62425219794f898e779e7c859ad9a8bb9708578b.

## Entrega
FastAPI com ciclo de vida do engine SQLAlchemy, SQLite com foreign_keys e busy_timeout, configuração BEBOX_DATABASE (padrão data/bebox.sqlite3), CLI explícita de migração Alembic, tabela app_metadata e endpoints /health/live e /health/ready. Sem regras, autenticação, dados privados ou IA. Não expor na rede: iniciar em 127.0.0.1. Readiness compara revisões Alembic, não é auditoria integral de integridade. Nenhum banco real de campanha criado ou alterado.

## Execução (Python 3.13 recomendado)
Na raiz do repositório, Windows PowerShell:
```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m backend.cli init-db
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```
Linux: python3.13 -m venv .venv; usar .venv/bin/python nos demais comandos.
Abrir http://127.0.0.1:8000/health/ready ou /docs. A raiz ainda não tem interface gráfica.

## Evidências locais
Em cópia local dos arquivos de implementação e teste, Python 3.13.5, Linux, dependências já instaladas nas versões diretas declaradas: python -m pytest -q => 4 passed em 0,61 s. Migração por CLI e Uvicorn real em loopback com DB temporário: GET /health/ready => HTTP 200 {"status":"ready"}. Testes cobrem banco ausente, reinício da aplicação com dados, repetição da migração, foreign_keys e banco inválido sem mensagem sensível na resposta.
Ambiente compartilhado apresentou conflito pip check de dependência alheia ao projeto (moviepy/Pillow). Sem acesso de rede no ambiente de teste, instalação limpa, lock transitivo, Windows e CI ainda não verificados. Não alegar homologação F01 completa.

## Pendências
- Lock transitivo reproduzível e instalação limpa em Windows/Linux.
- Fundação frontend Node e lockfile; scripts completos de setup/start/test.
- Configuração/logging sanitizado abrangente, revisão de migrações e CI.
- Testes de reinício real com persistência, falhas e backup.
- Aprovação de UX F02, rotas/sessões/autenticação F03 e laboratório F06.
