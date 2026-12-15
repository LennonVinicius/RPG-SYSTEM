# Roadmap

- [x] Inicializar repositório.
- [x] Estrutura inicial e documentação publicadas (estrutura, não funcionalidade).
- [x] Plano diretor e especificação dos prompts publicados; aguardam revisão e implementação.
- [ ] Validar UX do controlador e exibições com protótipo.
- [ ] Fundação Python e testes.
- [ ] Rotas, pareamento e sincronização segura.
- [ ] Laboratório local de texto, voz e transcrição.
- [ ] NPC experimental com memória e percepção.
- [ ] Motor de ações livres e regras oficiais validadas.
- [ ] Mapas, combate e posicionamento de miniaturas.
- [ ] Lojas, ambiente, áudio e documentos.
- [ ] Campanhas, modo sem spoilers e persistência.
- [ ] Testar três configurações físicas e desempenho real.

Nenhum modelo ou regra está homologado. Revisar referências open source e licenças antes de incorporar código.

## Documentos de execução
- [Plano diretor: fases F00–F18 e critérios de aceite](master-plan.md)
- [Prompts, contratos de IA e casos adversariais](ai-prompts.md)
- [Biblioteca de cenas prontas](scene-library.md)
- [Rotas e exibições](routes.md)

O checklist resumido acima não substitui os critérios detalhados do plano diretor. Publicação de documentação não equivale a aprovação ou entrega funcional.

## Estado verificável da branch de desenvolvimento
Base de validação confirmada: 3a927a7; CI 49463731856 aprovada. Missões alternativas, recompensas, proezas de cura/condição/ataque, transformação, deslocamento especial e chefes com fases têm implementação inicial e CI aprovada. Acompanhamento sonoro contextual em validação. Não implica homologação de mesa. PR #1 permanece em rascunho. Fases do plano diretor ainda não integralmente homologadas.

| Fase | Núcleo disponível | Restante principal |
|---|---|---|
| F00–F01 | Estrutura, FastAPI, SQLite, migrações, backup, testes CI | Licenças e instalação no PC real |
| F02–F03 | Direção, exibições, pareamento, snapshots e central /studio em validação | UX real, operador, tablet e sincronização WS/LAN |
| F04–F05 | Cenas, artes, áudio, inventário, locais, visitas e relógio | Mapas/estoques por local, pacotes, undo, export/import |
| F06 | Adaptadores Ollama, Piper, Faster Whisper e laboratório | Benchmark físico, instalação e fallback completo |
| F07–F08 | Perfis, fichas, proezas, equipamentos, ações livres manuais | Manual oficial, rolagens e regras aplicadas |
| F09–F11 | Percepções, memória contextual, emoções, relações, necessidades, rumores e falas preparadas | Benchmark de IA e áudio real, teste visual |
| F12–F13 | Mapas por áreas, combate, comércio e composição | Calibração, impressão, integração de turnos, arte e áudio |
| F14–F15 | Relógio, agendas, viagens, eventos temporais, objetivos percebidos, iniciativas contextuais e encontros de chegada | Integração completa, editores, efeitos, Bíblia privada e homologação |
| F16 | Documentos reveláveis e impressão HTML A4 | Fichas, mapas, cartas, escala e PDF |
| F17–F18 | Dados sintéticos e testes automatizados | Conteúdo privado, quatro fichas aprovadas e homologação física completa |

## Prioridade de integração para primeira mesa jogável
1. Consolidar central e navegação; confirmar CI e teste visual.
2. Validar manual RetroPunk e casos de combate/ações, sem inventar regras.
3. Operador sem spoilers com permissões explícitas e separação do mestre.
4. Fichas e mapas imprimíveis, fluxo de mesa manual completo.
5. Homologar IA/voz local como opcionais e preservar modo sem API.
6. Conteúdo da campanha fora do Git público; testes de cinco horas nas três configurações; decisão GO/NO-GO.

### Complementos recentes (implementação inicial)
- Ações livres: seleção, decomposição, fila persistente, revisão e dependências, com arbitragem humana para efeitos não suportados.
- Mundo vivo: iniciativas subjetivas, rotinas discretas, memória por perspectiva e gatilhos específicos; não aprofundar microgerenciamento.
- Missões: caminhos alternativos e recompensas preparadas por personagem, resgatáveis após conclusão; CI das entregas recentes não confirmada.
- Priorizar fechamento de uma fatia jogável completa: testes integrados de sessão, importação privada sem spoilers, UX e regras oficiais; não confundir quantidade de componentes com homologação.
