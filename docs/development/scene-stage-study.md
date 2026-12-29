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
- Editor de mundo persistente com rotas desenhadas entre locais, camadas por
  reino/região/cidade e mapas de vários andares; navegação por zoom/pan
  com calibração recalculada; alinhamento fino da grade original.
- Luzes locais e sombras por paredes opcionais, objetos de mapa animados
  separados, chuva direcional, transições configuráveis e efeitos pontuais
  acionados pelo mestre. Não supor que o PC consegue todos os efeitos ao mesmo
  tempo: medir no hardware real, reduzir vídeo/efeitos se necessário.
- Um mixer de som ambiente + música + efeitos independentes, coleção de
  presets de ambiente, controle LED com feedback quando hardware disponível.
- Persistência servidor de fog/layout e pacote de backup de vídeo/arte; 
  preparar conteúdo da campanha real com assets autorizados, sem depender
  do mapa esquemático de demonstração.
