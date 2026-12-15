# F07-A / F10-A — Character Studio e contexto inicial
Base 2dbd8ff3fcd4515b942c62a202190e4eb7b79815. CI anterior 49368561347 concluída com sucesso. Implementação parcial; não homologada.

## Entrega
Migração 0004_characters, três NPCs sintéticos, editor /studio/characters, cadastro/edição com revisão, pesquisa, duplicação sem conhecimentos e notas reservadas, persistência no catálogo local compartilhado. Ficha com identidade, espécie, ocupação, descrição pública, personalidade, estilo de fala, objetivos, conhecimentos autorizados, expressões cadastradas, descrição vocal e notas do mestre. Todos os mestres locais com sessão válida acessam o catálogo; não é isolamento de campanhas. Não inserir dados reais nem segredos. Não são instâncias vivas do mundo, nem fichas de regras.

Prompt executável versionado em backend/intelligence/prompts/npc_actor/v001.txt. Construtor de mensagens separa instruções fixas de contexto JSON, usa lista explícita de campos e não lê outros personagens, notas reservadas, dados de voz ou estado objetivo. Prévia privada somente leitura, não invoca IA nem publica fala. O conteúdo cadastrado como autorizado deve ser revisado pelo mestre. Isso não prova resistência do modelo a prompt injection; ainda falta validar respostas e autorização semântica. Nenhuma chamada externa, nenhuma geração de áudio.

## Testes
Linux Python 3.13.5 com dependências existentes: python -m pytest -q => 23 passed in 1.48s. Três testes novos verificam persistência, cópia, revisão, isolamento de contexto por personagem, ausência de sentinelas reservadas, requisição não mutável, credencial de exibição negada, validação e rotas. node --check frontend/demo/characters.js e frontend/demo/live.js => PASS. Sem teste de browser ou hardware alvo.

## Uso
Atualizar branch da PR #1, executar python scripts/dev.py init-db e python scripts/dev.py start. Criar sessão em /master, abrir Character Studio, editar/salvar um NPC e preparar contexto. Fichas e mensagens ficam em ambiente de teste. Próximo: adaptador Ollama local com JSON Schema, limites, validação, mock de falhas e laboratório. Ainda faltam F06, F05, F09 e demais dependências; F07/F10 não podem ser encerradas. Vincular NPCs às cenas, perfis vocais reais, arte, personagens jogadores, conhecimento dinâmico e regras são pendências.
