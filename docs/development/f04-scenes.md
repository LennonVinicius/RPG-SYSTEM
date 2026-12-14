# F04-A — Catálogo persistente de cenas (sandbox)
Base 9d76f502914656f7c68e96d15efdb71cb35d2ae9. CI anterior: run 49367129002, success.

Migração 0003_scene_library cria 12 modelos fictícios. Editor /studio/scenes acessível pelo mestre local com sessão ativa. Cadastro, edição com revisão, duplicação independente, pesquisa no cliente e publicação da versão salva por saída. Publicação congela dados públicos: alteração posterior do modelo não modifica a tela automaticamente. Catálogo local compartilhado entre sessões de teste; nenhum segredo ou dado de campanha. Nome, região, tipo, arte provisória, nome do NPC, fala pública e itens descritivos. Não são fichas de NPC ou estoque transacional. A arte usa os cinco presets existentes. O modo de apresentação pode ser selecionado independentemente da arte. O painel /master mantém o catálogo demonstrativo antigo e oferece link ao editor.

## Validação
Linux Python 3.13.5, dependências previamente instaladas: python -m pytest -q => 20 passed in 1.12s. Três novos testes de integração cobrem sementes, criação, edição, duplicação, persistência após encerrar sessão, conflito de revisão, exibição congelada, independência entre telas, filtragem de fala/itens, permissão do leitor, validação e páginas. node --check dos três JS => PASS. Testes HTTP via TestClient, sem homologação de navegador ou LAN nesta rodada.

## Pendências
F04 parcial: importação de assets reais, áudio, mapas, exportação, favoritos, modelos de locais e visitas persistentes, NPCs cadastrados, economia e eventos. Editor sem prévia artística e sem exclusão nesta rodada. Controle local e HTTP experimental; não usar segredos. F03 e F01/F02 mantêm pendências anteriores.
