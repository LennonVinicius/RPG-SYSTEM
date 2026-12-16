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

## V1.47 — mesa física, consumíveis e efeitos (revisão dirigida)

Consulta da versão de 1.212 páginas: pp.410–411, 422–428, 618 e 1174 (não leitura integral). As propostas autorais não homologadas continuam propostas; não exportar conteúdo narrativo ou importar estoque presumido. A grade visual não substitui as áreas narrativas do RPG nem presume distância em metros.

### Entrega: mesa tática
- A prévia ocupa o espaço restante; o painel de ações tem altura natural limitada a 43% da região central; a interface e os comandos inferiores foram compactados. Mapa sem recorte; grade quadrada sobre a área real da imagem, colunas ajustáveis (4–36), coordenadas e contraste. O mapa esquemático usa a mesma grade.
- Ajustar mesa: arraste os HUDs, escolha herói e gire em passos de 90°, ajuste posição X/Y, escala e visibilidade; padrão para quatro assentos. Configuração local por sessão/cena. Projetor recebe a configuração ao vivo no mesmo perfil do navegador, e recebe exclusivamente nome, retrato público, PV/PH, condições e indicação de turno, sem segredos ou ficha. TV permanece sem barras de vida. Miniaturas são físicas; ainda não há detecção automática nem medição de distância por quadrícula.
- Estados e efeitos: novo controle usa `/combat/timed-condition` e `/combat/command`; duração por turnos próprios ou fim do combate, remoção e expiração reais pelo backend. Não é aplicação automática de modificadores, nem transação de consumível; o mestre registra o efeito já arbitrado (a ficha privada e o projetor sincronizam após comando). Não confundir condição permanente com efeito temporário.

### Modelo do motor a implementar (ordem recomendada)
| Prioridade | Entidade/processo | Requisitos e critérios |
|---|---|---|
| P0 | Definição versionada de efeito | Origem (proeza, magia, munição, bebida, objeto), alvo, gatilho, modificador contextual na ação/reação, duração (turno próprio, cena, até uso, descanso ou tratamento), cancelamento, exclusão/empilhamento, público/privado. Não tratar qualquer estado como bônus numérico. |
| P0 | Aplicação/expiração | Evento transacional com revisão de ator/mundo, idempotência, origem e duração; primeiro resolver teste físico e custos, depois efeitos; impedir efeito duplicado; refletir em HUD e ficha. Separar registro manual já entregue da resolução automática pendente. |
| P0 | Consumível / unidade | ID único, definição/versão, titular/portador, localização, quantidade, identificação pública, estado de produção/aquisição/uso; estoque e cobrança atômicos. Não materializar doses a partir de catálogo nem repor automaticamente. |
| P0 | Poção mágica (p.411,618) | Escola/foco/nível, preparador e Teimosia registrada. Preparar: Cozinhar com a Teimosia do mago, dificuldade nível+1, custo apenas com sucesso; uso: Teimosia registrada, dificuldade nível, reação pertinente, custo próprio em sucesso. SM dedicados não são reutilizados; PH e consumo em falha conforme regra/acordo; registrar destino do suporte/insumo. |
| P0 | Doses e proezas específicas (p.427,1174) | Bebida comum não é dose encantada; dose + PH + movimento + limite por cena, bônus/penalidade de ataque/reação e três turnos próprios para a proposta de Pontaria; bloquear se não homologada. Munições especiais possuem estoque separado, espaços, custos e efeitos; não importar números candidatos como fatos. |
| P1 | Receitas, fabricação, desmontagem | Conhecimento, ingrediente específico, bancada/cena segura, produção por evento, capacidade, origem, custos, perda/recuperação sem duplicação. Sem sistema de proficiência novo. |
| P1 | Formas e equipamentos | Perfil alternativo, custos de transformação, preservação dos recursos, estados e equipamentos; proezas e modificadores pertinentes ao contexto, sem empilhamento indevido. Integrar motor de formas/guia existente em vez de duplicá-lo. |
| P1 | Recuperação, XP/PH, aprendizagem | Recuperação por regra, progressão baseada em eventos, registro de concessões e razões; não converter lucro, tentativa ou catálogo diretamente em XP. |
| P1 | Economia, mercados e contratos | Estoques finitos por local, custo/valor regional, preço de compra/venda, propriedade, consignação, demanda e caixa, contratos/receitas realistas por fato registrado. |
| P2 | Mundo persistente e IA | NPCs com rotina, memória, relações, conhecimento limitado, ações livres, missão/facção, rumor e consequência; efeitos da IA precisam de confirmação mecânica e publicação sem segredos. |

Referências de UX (não regras importadas): Foundry VTT Scenes e Tokens (grade/alinhamento, rotação), Baldur's Gate 3 Potions/Elixirs (efeitos temporários, categorias e substituição), Daggerheart SRD Consumables (gatilhos e uso único), Ordem Paranormal RPG de Cellbit e coautores (sistema de mesa próprio). Manter a regra do RPG escolhido e as decisões formalmente homologadas.

### Entrega: inventário e oficina de fabricação

- Na mesa do mestre, a aba Inventário oferece Bolsa, Equipamentos e Receitas; pesquisa, categorias, quantidade real, moedas e detalhes sob seleção. O comércio continua usando as ofertas e o estoque reais. Cadastro de item/receita, aquisição e capacidade ficam no menu Gerenciar; testes e confirmações em diálogo, sem ampliar permanentemente o HUD.
- Migração 0036: definições de classificação/efeito, limites opcionais por portador e receitas conhecidas por ator. A capacidade só é aplicada se configurada; itens sem definição usam um espaço por unidade, moedas zero. Cadastro não cria estoque. O mestre pode registrar uma aquisição externa já adjudicada, mas transferências entre portadores devem usar a operação de entrega.
- Fabricação fora de combate, em cena segura confirmada: receita conhecida, ingredientes existentes, teste físico opcional com parada em caso de falha e política de ingredientes registrada na receita. Retirada de materiais e entrega ao inventário do próprio fabricante na mesma transação, com verificação de capacidade e idempotência. O exemplo de ensaio deve ser ativado explicitamente uma vez no mundo de demonstração.
- Consumíveis simples homologados pelo mestre: cura de PV limitada ao máximo, ou condição de combate com duração até o fim do combate ou por turnos próprios. Consumo e mudança de estado atômicos. O projetor usa os estados reais, enquanto a TV não apresenta as barras. Não há custo de ação/PH automático, teste de uso mágico, alteração automática de dados por buffs, nem aplicação das receitas de Chester. Esses casos dependem de integração específica com as regras; não presumir números não aprovados.
- Equipamentos únicos reutilizam o motor de slots e propriedade atual. Criação de equipamento único é operação distinta da fabricação de itens empilháveis.
- Os cadastros de campanha e os mundos de execução ainda não se convertem automaticamente. Esta entrega funciona no mundo persistente utilizado pela mesa; não importa automaticamente os itens da Bíblia.
- Teste: abrir sessão, preparar exemplo de execução (se necessário), selecionar Inventário > Gerenciar > Preparar oficina de ensaio. Em Receitas, abrir o tônico, lançar os dados físicos de exemplo 5 e 4, confirmar cena segura e fabricar. Conferir materiais debitados e o tônico na bolsa do fabricante. Testar o estado temporário da infusão em combate no projetor e sua expiração. Não executar o kit em uma campanha real.
