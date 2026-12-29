# Dungeon Alchemist → Bebox RPG

O Dungeon Alchemist é o editor de mapas locais. Bebox é o diretor das três telas,
sem dependência do editor durante a partida.

## Exportar e importar
1. No Dungeon Alchemist, abra a janela de exportação e selecione Universal VTT.
   Salve o arquivo `.dd2vtt` (também aceitamos `.uvtt` e `.df2vtt`).
2. Use perspectiva top-down ortográfica, sem grade desenhada na imagem e sem
   margens extras. O mapa deve ter a mesma extensão da grade declarada no arquivo.
3. Em Campanhas → Cenas e mapas → editar/criar → Ambiente e saídas, selecione
   Importar Universal VTT. A imagem, resolução e geometria são reconhecidas.
   Salve a cena. Um novo import substitui a imagem e desvincula o vídeo anterior
   para que ele não encubra o mapa novo. Uma imagem comum substitui a geometria.
4. Para um mapa animado, exporte um MP4/WebM separado com o MESMO recorte e
   proporção, sem grade e sem áudio. Cadastre no campo Vídeo do mapa. Limite
   atual de vídeo: 64 MB. O importador UVTT não incorpora animações.
5. Na mesa do mestre, selecione o mapa e publique. A grade inicia conforme
   as colunas exportadas. Em Ferramentas → Névoa / escala → Escala física,
   informe a largura real da projeção e tamanho da célula em cm.

## Exploração presencial
- Ferramentas → Névoa / escala → Ambientes VTT. A aba só aparece em mapas VTT.
- Ocultar tudo prepara a névoa. Paredes, objetos e marcadores ficam na prévia
  privada. Alterne passagens pelo clique no marcador. A abertura não modifica
  a textura estática do mapa; apenas muda a fronteira lógica.
- Selecionar ambiente → clique no mapa → confira a prévia e a porcentagem
  conectada → Confirmar revelação. Desfazer restaura a névoa anterior.
- A projeção continua usando a névoa de 64×64 células. A região conectada é
  calculada pelas paredes e passagens fechadas; objetos decorativos de visão
  não dividem salas. Portas abertas permitem a propagação. A precisão é
  aproximada; mapas com brechas podem revelar áreas grandes. Para controle
  fino, use a névoa manual. Não há rastreamento de miniaturas ou LOS em tempo real.
- Portas e janelas são passagens genéricas, porque UVTT não define distinção
  universal. Luzes são importadas e preservadas, mas ainda não recalculadas
  dinamicamente; iluminação já desenhada na imagem continua visível.
- Os dados de geometria ficam no cadastro privado do mestre; o estado de
  passagens, névoa e escala da sessão fica no armazenamento local do navegador.
  A saída pública não desenha os marcadores nem recebe a geometria no snapshot.
  Não é separação de segurança entre usuários do mesmo perfil de navegador.

## Compatibilidade e limites
- Formatos UVTT 0.2 / 0.3 e versões numéricas até 1.0 com imagem PNG, WebP ou JPG.
- Origem não zero é subtraída das coordenadas; posições normalizadas na imagem.
- Entrada até 90 MiB, imagem até 64 MiB, 100 MP, 16384 px por lado; até 500
  células por eixo. Arquivos com divergência entre imagem e grade (>2 px),
  geometria fora dos limites ou dados inválidos são recusados com mensagem.
- A imagem original é armazenada em `<banco>.maps`, não em base64 no cadastro.
  Inclua a pasta no backup. Exporte um novo arquivo se houver bordas extras
  ou recorte que desalinhe os dados.
- Teste em navegador com fixture sintética UVTT e origem deslocada:
  `python scripts/check_uvtt.py --base-url http://127.0.0.1:8765` em banco descartável.
  Validar também um arquivo realmente exportado pela versão instalada do Dungeon Alchemist.
- Referência de formato: https://arkenforge.com/universal-vtt-files/
