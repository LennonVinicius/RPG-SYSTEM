# F01-C / F02-A — Demonstração web isolada
Data: 2026-12-14. Base ee631b2180fd89f9c115f131ace341c41db4ad3c. Fases ainda abertas.

## Evidência anterior
GitHub Actions run 49364213786: jobs Windows e Ubuntu concluídos com sucesso, incluindo setup, init-db e test. Instalação limpa Python validada nesses runners para o commit ee631b2.

## Entrega
FastAPI serve /demo/master, /demo/display/tv, /demo/display/projector e /demo/view/{kind} com dados exclusivamente fictícios. Biblioteca pesquisável de cinco cenas; preparação de fala e iluminação; publicação independente e ocultação. localStorage por origem/perfil sincroniza janelas pelo evento storage. Não é WebSocket, não sincroniza dispositivos distintos, não autentica e não acessa banco/segredos. Não inserir campanha real. Rotas definitivas permanecem pendentes. Artes esquemáticas, sem IA. O uso de HTML/CSS/JS nativo é provisório porque npm view react version falhou com EAI_AGAIN; nenhuma decisão definitiva de trocar React.

## Testes
Linux, Python 3.13.5, dependências existentes: python -m pytest -q: 11 passed in 0.79s. Dois novos testes HTTP cobrem páginas/assets e rejeição de nomes não autorizados. node --check frontend/demo/app.js: PASS. Tentativa de E2E com Chromium interrompida por ERR_BLOCKED_BY_ADMINISTRATOR ao navegar para localhost; nenhum resultado visual ou de sincronização real homologado.

## Como experimentar
Na branch da PR #1: python scripts/dev.py setup; python scripts/dev.py init-db; python scripts/dev.py start. Abrir http://127.0.0.1:8000/demo/master. Abrir TV e projetor em janelas do mesmo navegador e origem; arrastar às telas físicas se desejado. Selecionar cenário, editar e enviar. Sem LAN, sem dados privados. Testar também recarga, ocultação e acessibilidade. Não considerar F02/F03 concluídas.
