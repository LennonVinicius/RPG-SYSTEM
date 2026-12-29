# Bebox RPG — revisão de UX/UI da mesa

## Problema observado

O painel antigo de estados era um formulário de duas colunas com rótulos espalhados, seletor de ator distante da ação, campos pequenos e ausência de retratos e cards de duração. O inventário também misturava filtragem, operações avançadas e seleção. A parte inferior podia ganhar scroll e esconder a confirmação. O mapa perdia área útil e os avisos persistentes ocupavam mais uma linha.

## Referências e aplicação (estudo, não cópia visual)

- [Larian — Community Update #15](https://baldursgate3.game/news/community-update-15-absolute-frenzy_49): separar ações em grupos, ocultar ferramentas contextuais, mostrar ordem dos turnos e ficha de forma acessível. Aplicação: trilho de retratos e turno, funções detalhadas em janela própria.
- [Octopath Traveler II — estudo da interface de combate](https://vulkk.com/2023/02/24/how-combat-works-in-octopath-traveler-2-beginners-guide/): ordem de ações, status e comandos separados. Aplicação: turno atual, sequência, escolha do alvo e resolução; sem importar mecânicas, layout, arte ou componentes do jogo.
- [Final Fantasy XV — organização do menu](https://finalfantasy.fandom.com/wiki/Menu_%28Final_Fantasy_XV%29): equipamentos, itens e outros sistemas agrupados por função. Aplicação: bolsa, equipamentos e receitas com seleção e inspeção; foco no dono da bolsa.
- [Game Accessibility Guidelines — Basic](https://gameaccessibilityguidelines.com/basic/): alvos de clique espaçados, contraste, texto legível e informação não dependente unicamente de cor. Aplicação: nome e retrato em seleção, rótulo do turno, estados com duração escrita, foco por teclado, janelas com Escape.
- [NN/g — Progressive Disclosure](https://www.nngroup.com/articles/progressive-disclosure/): priorizar opções frequentes, revelar controles avançados sob demanda. Aplicação: adicionar estado, dados físicos de ataque/reação, cadastro de itens e oficina ficam em janelas de tarefa.

## Linguagem visual original

Paleta Bebox: fundo tinta azul-petróleo escura, painéis em ardósia, marfim para texto, âmbar para destaque e ação primária, verde claro para PV e roxo suave para estados. Imagens já existentes da campanha, retratos e miniaturas de cenas. Bordas mais discretas, sem ornamentação repetida; tipografia de título em serifada, conteúdo em sans-serif. Um único destaque por tarefa. Estado selecionado também usa contorno, texto, ou marcador; cor não é o único sinal.

## Hierarquia e fluxo

- Topo: publicação, telas, áudio, iniciar tudo, menu da sessão (mesmas operações).
- Esquerda: cenas pesquisáveis com miniaturas; recolhida em combate/comércio.
- Centro: imagem/mapa ocupa o espaço restante. O painel inferior é recolhível e serve a decisões rápidas, não a extensos formulários; mantém ações da sessão no rodapé.
- Direita: retrato, nome, PV/PH e contagem de estados; marcador de turno.
- Combate: resumo do turno e ordem na mesma linha, alvos identificados, ação do turno; dados físicos em janela de tarefa, dados extras quando relevantes. Sem rolagem automática.
- Estados: seleção por retrato, lista de efeitos, duração explícita. Adicionar abre janela com alvo, nome, escolha de duração e contador. Remover/expirar usa o motor existente. Não altera modificadores ou custos automaticamente.
- Inventário: lista compacta, busca/filtro, quantidade, detalhes e ações. Gerenciamento e fabricação em janelas de tarefa. Em comércio, ofertas ao lado da bolsa — mesma cobrança e mesmo estoque.
- Feedback: avisos temporários não ocupam área vertical da mesa. Erros de aplicação/rolagem aparecem no contexto da tarefa, sem confirmação enganosa. Não altera TV/projetor ou persistência.

## Validação e limites

Build TypeScript/Vite e ensaios Chromium com banco temporário, viewport 1366×768 e teste da ação principal a 1280×720. Exercitar ciclo de ataque, efeito de duração própria e até fim de combate, remoção, rotação e atualização do projetor, compra, fabricação e equipamento. A interface mantém scroll quando o volume de itens/participantes excede o espaço; não encolhe texto para caber tudo. O notebook não teve teste de usuário presencial nem hardware LED/áudio; nenhum dado/recurso novo da campanha foi importado. Esta revisão é do HUD da sessão, não da totalidade dos formulários de cadastro da campanha ou do operador avançado.

Teste de navegador reproduzível (opcional, Playwright + Chromium instalados em ambiente de teste, servidor iniciado com banco de ensaio descartável):
```bash
python scripts/check_hud_ui.py --base-url http://127.0.0.1:8765
```
Use `--browser /caminho/chromium` para um executável local e `--screenshots /tmp/hud` para capturas de inspeção. Não executar contra uma sessão real.
