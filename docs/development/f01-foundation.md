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

## Parte B — 2026-12-14
Base: 44a97b153e7b1c4f1488b18fc243e137b58aa2a9. F01 permanece parcial.
- SQLite: controle explícito BEGIN e rollback de DDL; readiness confere tabela inicial além da revisão.
- Backup por API nativa SQLite, fonte somente leitura, quick_check, arquivo temporário e publicação sem sobrescrita via hard link. Sistemas de arquivos sem suporte a hard link falham de forma segura; Windows ainda não validado. Backup é somente banco, não assets. Não substituir banco ativo; recuperação testada abrindo uma cópia separada.
- scripts/dev.py: setup, init-db, test, start (loopback) e backup-db. Exemplo com Python 3.13 na raiz: python scripts/dev.py setup; python scripts/dev.py init-db; python scripts/dev.py test; python scripts/dev.py start. Backup: python scripts/dev.py backup-db backups/sessao-01.sqlite3. Usar py -3.13 no Windows se necessário.
- constraints-py313.txt: versões observadas da cadeia transitiva Linux, acrescidas de colorama condicional para Windows. Não é lockfile com hashes nem instalação limpa validada.
- Evidência local em Linux, Python 3.13.5, dependências já instaladas: python -m pytest -q => 9 passed in 0.69s. Cinco testes novos: rollback DDL, tabela ausente, backup WAL com dados confirmados e abertura da cópia, destino existente e limpeza após fonte inválida. Smoke separado: CLI init-db, dois processos Uvicorn sucessivos (HTTP 200 ready), CLI backup-db e leitura de registro persistido => PASS. Banco temporário sintético.
- npm view react version falhou com EAI_AGAIN (DNS); não gerar lockfile fictício. Instalação limpa Python/Node, frontend, Windows, CI e recuperação integral de campanha com assets continuam pendentes. Não expor na rede antes da F03. Não houve alterações em dados de usuários.
