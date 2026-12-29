# Bebox RPG: palco e mesa física — estudo e implementação

O Bebox é uma central local para uma mesa presencial, não outro VTT completo.
A TV vertical é o palco narrativo; o projetor horizontal é o tabuleiro para
miniaturas reais; o notebook é a mesa privada. Jogadores não precisam operar
o software. Não precisamos de OBS para distribuir essas duas rotas locais.

## Referências consultadas (documentação oficial)
| Referência | Ferramentas relevantes | Decisão Bebox |
|---|---|---|
| [Table Slayer](https://tableslayer.com/) | Mapas animados, troca de cenas, névoa, clima e horário para jogo presencial com saída HDMI | Modelo de escopo: importação de vídeos, efeitos locais, névoa manual, telas separadas. Implementação própria, sem copiar código, interface ou mídia. |
| [Arkenforge](https://arkenforge.com/play-in-person/) | Tela independente, grade física de uma polegada, iluminação, mapas animados, detecção de miniaturas com hardware | Calibrar usando a largura real da imagem exibida e tamanho real do quadrado. Não exigir sensor de miniaturas. |
| [Alchemy](https://help.alchemyrpg.com/en/articles/9821311-creating-a-scene) | Visual ambiental, movimento, música e som ambiental, música de encontro, mapas táticos, notas | Separar arte de TV e mapa; clima e vídeo independentes; preservar áudio já cadastrado. |
| [Foundry](https://foundryvtt.com/article/scenes/) | Grade, luminosidade, exploração, configurações de cena, ambiente | Camadas independentes de mídia, iluminação, clima, grade e névoa. Deixar paredes e visão automática para depois. |
| [Owlbear Rodeo](https://docs.owlbear.rodeo/docs/scenes/) / [alinhamento](https://docs.owlbear.rodeo/docs/aligning-a-map/) | Troca de mapas, alinhamento e ferramentas simples de mesa | Poucos controles, modo viagem sem grade e HUD, modo miniaturas com grade. |
| [Quest Portal](https://www.questportal.com/changelogs/fog-it-up) / [variantes](https://www.questportal.com/changelogs/add-some-variants) | Visão do mestre versus dos jogadores, variantes do mapa | Prévia privada translúcida, opção de prévia pública, atmosfera sem trocar o mapa. |
| [Glyph Master](https://glyph-master.com/) | Preparar e disparar cenas com telas, som, luz e vídeo | Preservar Iniciar tudo como ação primária. |
| [OBS](https://obsproject.com/kb/power-of-projectors) | Saídas fullscreen de cena/fonte | As rotas locais já atendem; OBS é opcional para composição ou transmissão avançada. |

Não foi localizada documentação verificável para a ferramenta com o nome
"RPX Chronik"; nenhuma funcionalidade foi atribuída a ela sem confirmação.

## Entrega
- Cadastro de cena: imagem, vídeo MP4/WebM, perfis independentes de TV e mapa;
  mídia visual mutada para preservar o mixer de áudio existente.
- Mapa com proporção original (novas imagens), grade calibrável com frações
  de coluna, modos viagem / miniaturas / HUD.
- Névoa de 64×64 células normalizadas: esconder/revelar, pincel, desfazer
  último traço/limpeza, visão pública, sincronização no mapa publicado.
- Locais vinculados a cenas: posicionar pelo clique; privado por padrão;
  revelar manualmente; não mostrar ponto público em célula oculta; clicar
  no ponto no notebook prepara o destino, sem publicar; salvar na cena
  mantém os destinos para futuras sessões.
- Atmosfera: dia/entardecer/noite por filtro, chuva/neve/neblina/brasas
  por efeitos visuais originais, intensidade, pausa. Sem dependência
  de shaders/WebGL, geração online ou pacotes adicionais.
- TV sem título por padrão para imersão (pode ativar); lojas, combate
  e NPCs existentes preservados. Botão Ampliar palco recolhe HUD
  apenas no notebook, reversível.
- Estado ao vivo por sessão/cena, no armazenamento local do navegador,
  sincronizado entre janelas da mesma origem usando o mecanismo já adotado.
  Cadastro inicial, opções ambientais e locais salvos vão para SQLite.

## Procedimento de ensaio
1. Abra a sessão a partir de /game, selecione a cena, abra TV e mapa no menu
   Telas e áudio, mova janelas para os respectivos monitores (estender telas).
2. Passe cada janela para tela cheia. Clique Iniciar tudo no notebook.
3. No notebook selecione Mapa, Ampliar palco e Névoa / escala. Em Exibição
   escolha Miniaturas físicas. Em Escala física meça a largura da imagem
   projetada, não a parede ou resolução. Informe o tamanho real da base
   desejada (2,54 cm é apenas a sugestão inicial). Calibrar. Se mover o
   projetor ou mudar o encaixe, recalibre.
4. Em Névoa, oculte tudo e arraste o pincel Revelar. Desfazer desfaz uma
   pincelada. O efeito entra imediatamente no mapa já publicado; selecionar
   outra cena não muda a saída até publicação.
5. Em Locais, escolha cena de destino, clique no mapa, revele quando
   necessário, salve os locais na cena. Clique no marcador no notebook
   para pré-visualizar o destino (depois Iniciar tudo para publicar).
6. Atmosfera altera apenas a saída correspondente à aba Cena/Mapa e
   à cena publicada. A TV não exibe vida dos heróis.
7. Para vídeo, configure a cena em Ambiente e saídas, selecione um arquivo
   próprio/autorizado MP4 ou WebM de até 64 MiB. Salve. Use H.264 ou VP8/VP9
   compatível com seu Chromium; preferir 720p, 24/30 fps e arquivos curtos.
   O vídeo é em loop silencioso; imagem de reserva em caso de falha.
8. No backup, preserve junto do SQLite a pasta <nome-do-banco>.videos
   (512 MiB total). Exportar JSON ou backup-db não inclui os vídeos nem
   o estado de layout/névoa do localStorage. Não exponha o servidor à rede.
   A névoa só protege a apresentação visual, não o acesso aos arquivos
   do navegador local. Não há exclusão automática de mídia sem referência.

## Próximos incrementos (não entregues)
- Rotas curvas com pontos intermediários, camadas e mapas de vários andares;
  alinhamento fino da grade original e calibração com deslocamento físico.
- Luzes locais e sombras por paredes opcionais, objetos de mapa animados
  separados, chuva direcional, transições sincronizadas por relógio e efeitos visuais pontuais
  acionados pelo mestre. Não supor que o PC consegue todos os efeitos ao mesmo
  tempo: medir no hardware real, reduzir vídeo/efeitos se necessário.
- Crossfade sonoro e múltiplos efeitos manuais sobrepostos, coleção de presets
  e controle LED com feedback quando hardware disponível.
- Persistência servidor de fog/layout e pacote de backup de vídeo/arte; 
  preparar conteúdo da campanha real com assets autorizados, sem depender
  do mapa esquemático de demonstração.

## P1 — navegação, rotas, transições e mixer

### Estudo de organização
- [Foundry — navegação de cenas](https://foundryvtt.com/article/tutorial-two/):
  zoom com roda, deslocamento por arraste e organização de cenas. Adaptado
  com câmera privada e publicação explícita, condição essencial para a mesa física.
- [Foundry — cenas](https://foundryvtt.com/article/scenes/): preparar e ativar
  são ações distintas; a navegação do mestre nunca publica automaticamente.
- [Alchemy — orientação do mestre](https://help.alchemyrpg.com/en/articles/9714185-gamemaster-orientation):
  prévia de cena e volumes de música e ambiente independentes.
- [Arkenforge — áudio imersivo](https://arkenforge.com/immersive-audio/):
  distinguir trilha, ambiente e efeitos rápidos; controlar volume por grupo.
- [Nielsen Norman Group — Progressive Disclosure](https://www.nngroup.com/articles/progressive-disclosure/):
  comandos frequentes visíveis, ferramentas específicas agrupadas quando
  solicitadas. Aplicado com barra de câmera flutuante, abas de mapa e mixer
  não modal. Não foi copiada a interface de nenhum produto nem mídia externa.

### Operação e decisões
1. Em Ambiente e saídas, configure **Mapa superior** para associar um local
   a outro mapa. A lista de cenas navega um nível por vez; a busca localiza
   cenas em todos os níveis. O cadastro evita referências circulares.
2. No Mapa, rode a roda do mouse ou use -/+ para zoom de 100–400%.
   Arraste com botão direito, ou ative Mover para arrastar com botão esquerdo.
   O percentual retorna ao enquadramento padrão. A câmera do mestre é privada;
   Enviar visão atualiza apenas a câmera do mapa correspondente.
3. Com grade calibrada e ativa, o projetor fica em 100% e o comando de enviar
   zoom é desabilitado. Assim a ampliação de exploração não altera a escala
   real de miniaturas. Recalibre se mudar a projeção física.
4. Em Névoa / escala → Locais, posicione destinos; em Rotas, ligue dois
   marcadores por linha tracejada. A rota começa privada e só aparece
   publicamente se ela e seus dois extremos estiverem revelados. A névoa
   cobre a parte visual ainda não explorada. Salvar locais ou rotas grava
   a geometria na cena. Remover um local remove rotas ligadas a ele.
   Não há algoritmo de percurso em estradas: segmentos são intencionais.
5. Escolha Corte direto, Escurecer ou Cortina no cadastro (padrão salvo)
   ou no menu Telas (substituição para a publicação corrente). O efeito é
   de 720 ms, sem duplicar vídeos, com saída/entrada pelo preto. A última
   publicação prevalece, e a preferência de movimento reduzido opta por corte.
6. Vincule música, som ambiente e efeitos favoritos a uma cena. Clique
   Mixer: painel lateral flutuante, não modal, com volume geral, três
   volumes independentes, mute por grupo, botão Parar tudo e disparo de
   efeitos rápidos. Os loops tocam simultaneamente e as vinhetas de entrada
   e saída usam um canal separado, controlado pelo volume de efeitos.
   O efeito manual substitui outro efeito manual; os loops nunca são
   interrompidos ao disparar um efeito. Som apenas no notebook.
7. Os volumes e câmera pública persistem no navegador por sessão; câmera
   privada reinicia ao trocar cena. Hierarquia, rotas, marcadores e presets
   de áudio/transição persistem no cadastro SQLite. O backup do navegador
   continua separado. Nenhuma faixa comercial é adicionada.
8. HUD, inventário, comércio e combate permanecem intactos. Ampliar palco
   continua disponível em Cena e Mapa. Controles de câmera não aparecem
   em TV/projetor. As telas públicas continuam sem interface do mestre.

### Testes P1
`scripts/check_scene_p1.py` testa no Chromium uma campanha descartável em
1280×720: zoom privado e publicação, arraste, bloqueio da escala calibrada,
rotas secretas e reveladas, névoa, três canais HTMLAudioElement simultâneos,
mute e parada, navegação hierárquica, transições fade/cortina. O script
gera apenas uma faixa WAV silenciosa de teste. Nunca execute numa base real.
A revisão visual é feita com telas reais do Chromium e os testes
`check_scene_stage.py` e `check_hud_ui.py` verificam a regressão dos fluxos P0.
Ainda é necessário medir desempenho real no computador e projetor do usuário.
