# F03-A — Exibições persistentes (sandbox)
Base 0600008cdf5b232f413b14066861107234ccaea2. F03 parcial; não homologada. CI do commit base: run 49365097217, success.

## Entrega
Rotas /master, /display/tv e /display/projector. Sessões sintéticas, duas saídas independentes, migração 0002_displays, publicação explícita e atômica, revisão por saída, ocultação simultânea, revogação ao encerrar. Backend SQLite é autoridade. Tokens aleatórios de mestre e leitura por saída, hashes no banco, autenticação Bearer, criação somente loopback com Host/Origin locais, campos públicos allowlist e remoção de fala para modos não dialogados. Sem integração com dados reais. Cliente consulta a API aproximadamente a cada segundo, com timeout, tela neutra na perda de conexão e nova consulta quando servidor volta; 401 encerra polling. Tokens de exibição no fragmento de URL, transferidos ao sessionStorage e retirados da URL. Sem WebSocket ainda.

## Experimente (apenas sandbox)
Na branch da PR #1, com Python 3.13:
python scripts/dev.py setup
python scripts/dev.py init-db
python scripts/dev.py start
Abra http://127.0.0.1:8000/master. Crie sessão, abra as duas saídas em janelas independentes, selecione cena e envie a uma saída de cada vez. Rascunho não é enviado até publicação. O encerramento revoga os dois links. Se fechar a aba do mestre e perder sessionStorage, não há recuperação de credenciais nesta versão. Estado publicado permanece no banco até encerrar; não use como backup de campanha.

Para experimento LAN com dados fictícios SOMENTE em rede privada confiável, em vez de start: .venv/bin/python -m uvicorn backend.main:app --host 0.0.0.0 --port 8000 --no-proxy-headers (Windows: .venv\Scripts\python.exe). Controle pelo navegador do próprio servidor em 127.0.0.1. Nos links das telas, trocar 127.0.0.1 pelo IP LAN do servidor, mantendo porta e fragmento. Não expor à internet, não encaminhar portas, não usar dados reais. HTTP sem TLS permite interceptação de tokens. Não há teste com dispositivos físicos, recuperação de credenciais, autenticação completa, expiração, pareamento por PIN/QR, TLS ou endurecimento de LAN. WebSocket e /operator, /tablet, /view/* definitivas pendentes.

## Evidências locais
Python 3.13.5 Linux, dependências existentes. python -m pytest -q => 17 passed in 0.99s. Seis testes novos: saídas independentes e persistentes, isolamento/autorização, ocultação e revogação, validação de payload, loopback/origin, migração anterior com dados preservados. node --check frontend/demo/live.js e frontend/demo/app.js => PASS. Smoke HTTP com dois clientes httpx e Uvicorn em loopback, migração CLI, publicação/consulta e reinício do processo preservando revisão => PASS. Não houve teste E2E visual nesta rodada nem teste LAN físico. Nenhum segredo da campanha, IA ou mudança em main.
