# Bíblia do Mestre — matriz técnica sem spoilers

Fonte revisada: Bíblia do Mestre V1.46 fornecida pelo proprietário (1.197 páginas). A revisão temática usou o índice e as seções de navegação, mundo vivo, NPCs, direção sonora, catálogos, aquisição, chefes, economia e continuidade. Nenhuma história, arte da Bíblia, adversário secreto ou conteúdo narrativo foi importado para este repositório. A revisão posterior anunciada pelo proprietário sobre economia regional reforça este modelo, mas a versão 1.47 não foi examinada integralmente nesta entrega.

## Entrega

- Entrada Jogar: cartas por campanha, nova sessão e retomada de sessões não encerradas daquela campanha.
- Campanhas: capa recortada; Organizar removido da tela inicial. Biblioteca compartilhada continua acessível pela configuração da campanha.
- Caderno de planejamento persistido em SQLite, acesso por credencial de mestre local, controle de revisão para não sobrescrever uma edição concorrente. O armazenamento local anterior é lido somente na inicialização se o banco ainda estiver vazio.
- Recorte reutilizável em capas, heróis, NPCs e expressões, cenas/mapas e demais recursos. PNG/JPG/WebP, com ampliação, arraste e prévia; salva apenas imagem derivada comprimida (original não é preservado). Capa e retratos em 3:4, cenário/mapa 16:9 e itens 1:1.
- Código por categoria, por campanha, começando em CM-00001, NPC-00001, OBJ-00001 etc.; editar mantém código, duplicar gera outro. ID interno de referência permanece distinto do código de exibição.
- Ficha do herói: saúde, PH, experiência, cinco atributos e painéis de registro. Valores não definidos permanecem em branco.
- Cenas: artes separadas, música de fundo em loop, entrada/saída, cor/intensidade LED, elenco de entrada, vínculos com objetos, criaturas e outras cenas.
- Biblioteca privada de áudio no SQLite com deduplicação por hash, arquivos de até 24 MiB e total de 256 MiB. Importação JSON inclui metadados e referências, não bytes de som. Backup completo SQLite inclui áudio. Não há serviço externo nem streaming de plataformas.
- No ensaio de apresentação: ativação manual do áudio habilita transições de cena (saída anterior, entrada nova, depois loop); a publicação da TV inclui apenas nome/retrato dos NPCs explicitamente selecionados, sem as fichas privadas. O mapa segue publicação independente.
- LED: cadastro e visualização do preset, sem emitir comandos físicos (hardware a definir).
- NPCs: página de ficha, retratos e expressões, perfil de voz, saúde/atributos, personalidade, conhecimentos, reações, rotina diária validada sem sobreposição, vínculos/objetivos/marcos, comércio e estoque com referências de itens e preços em ambos os sentidos.
- Objetos: estado, interações, condições, efeitos, localização, itens, economia. Criaturas: ficha, habitat, sinais, ataques, fraquezas, fases, alternativas e recompensas.
- Outros catálogos têm campos por categoria (não apenas uma descrição genérica).

## Mapa de funcionalidades e implementação real

| Área (páginas da Bíblia V1.46) | Caderno de cadastro | Motor Python já existente | Próxima integração |
|---|---|---|---|
| Navegação, rotas, portais e mapas (574–580; 835–887) | Cenas, conexões, riscos/tempo, transporte/portais | `world/journey`, `maps/tracker`, `director/travel`, `maps/floor_art` | Validar áreas geométricas, distâncias, revelação e destinos |
| NPCs e mundo vivo (598–609; 693–775; 837–862) | Identidade, saúde, atributos, rotina, necessidades, relações, metas e comércio | `characters/studio`, `world/clock`, `memory/needs`, `memory/social`, `memory/goals`, `world/dialogue` | Publicar fichas, perfis, vínculos e horários para um mundo real; sem simular conhecimento indevido |
| Som e cenas (630–639) | Três papéis de áudio, LED e NPCs iniciais | `voice/soundscape`, `voice/cues`, `director/contextual_art` | Manifesto de mídia autorizado por visita, política de transição, controlador LED |
| Encontros, criaturas e chefes (652–658; 901–909) | Ficha, ataques e fases, terreno, soluções alternativas | `combat/tracker`, `director/guided_combat`, `director/bosses`, `rules/attack` | Vincular participantes, ações e fases às definições reais sem forçar encontro |
| Catálogos, armas, proezas, magias e aquisição (610–623; 781–799; 910–916) | Tipos, custo, requisito, efeito, raridade, carga e evolução | `inventory/equipment`, `campaigns/rewards`, `rules` | Modelar definições de regras revisadas, custo de PH, limites de uso, recompensa e evolução |
| Economia, negócios e propriedades (624–629; 813–820) | Moedas, mercados, estoque de NPC, preços regionais, caixa, projetos e propriedades | `commerce`, `director/shops`, `world/sandbox` | Ligar cotações e estoque por mercado/visita; comércio transacional e reputação |
| Exploração, descanso, coleta e ofícios (573–590; 800–812; 917–934) | Atividades de pesca/mineração/coleta e receitas | `world/actions`, `world/clock`, `memory/needs` | Ações, insumos, tempo, custos e consequência sem assumir sistema de proficiência |
| Missões, eventos, documentos e escolhas (640–651; 659–692; 821–834) | Objetivos, marcos, gatilhos, documentos e recompensas | `campaigns/quests`, `events/story`, `documents/handouts` | Princípios de consentimento, revelação por evidência e registro de escolhas; sem exposição de arquivos privados |
| Companheiros, facções, reputação e laços (547–573; 800–821) | Ficha, vínculos, necessidade, grupo e relações | `memory/social`, `world/dialogue`, `memory/goals` | Progressão, consequências e disponibilidade; não impor protagonismo |
| Sessões e continuidade | Sessões de preparação persistidas e retomáveis | `campaigns/sessions`, `director/recovery` | Unificar identificadores e converter o caderno em pacotes de campanha importáveis validados |

## Limites definidos

A bancada de planejamento está no próprio servidor SQLite, mas **ainda não gera nem atualiza o mundo de execução automaticamente**. Os campos são cadastro estruturado/planejamento, não regras executadas; o motor anterior permanece intacto com seu estúdio e sessão real. Não importar a Bíblia automaticamente nem exibir segredos em TV/projetor. A publicação de apresentação é entre abas do mesmo navegador, não uma fronteira de autorização multiusuário. A segurança do controller pressupõe execução loopback e acesso confiável ao computador.

Não foi criado um sistema novo de proficiência ou ferraria. Atividades e mercados serão definidos por disponibilidade local, valor, tempo, risco e decisões da mesa. O perfil de LED espera identificação do controlador. Nenhuma ligação a aparelhos físicos foi testada.

## Atualizar instalação anterior
No terminal que está rodando o RPG, Ctrl+C. Na pasta correta:
```bash
(
set -e
cd "$HOME/bebox-rpg-integracao"
git pull --ff-only
(cd frontend/game && npm ci && npm run build)
.venv/bin/python scripts/dev.py init-db
.venv/bin/python -m uvicorn backend.main:app --host 127.0.0.1 --port 8765
)
```
O comando init-db aplica as migrações pendentes; não recria nem apaga o banco. Caso precise de nova instalação Python com uv, crie `.venv` via `uv venv --python 3.13 .venv` e instale com `uv pip install --python .venv/bin/python -r requirements-dev.txt -c constraints-py313.txt`.
