# Composição de elementos

Na mesa do mestre, selecione um mapa ou cena e abra **Elementos**. A biblioteca
mostra recursos visuais e personagens já cadastrados na campanha. Pesquise ou
filtre por categoria; arraste uma ficha até a posição pretendida ou use + para
inserir ao centro. Arraste o elemento posicionado para mover; também é possível
selecioná-lo e usar as teclas de seta. O painel permite tamanho, rotação,
visibilidade, ordem de sobreposição e remoção. Inserções repetidas são instâncias
independentes, limitadas a 60 por palco.

- Mapa: coordenadas relativas à imagem original, acompanhando a câmera e
  permanecendo atrás da névoa de guerra. Tamanho inicial próximo de uma célula.
- Cena: coordenadas relativas ao quadro 16:9. Personagens posicionados à mão
  substituem a apresentação automática do mesmo personagem na prévia, sem
  duplicá-lo ao publicar. Os dois modos são independentes.
- A composição é salva na sessão; "Salvar como padrão" guarda a configuração
  no recurso da campanha para sessões futuras. A publicação é explícita, por
  saída. Elementos ocultos não são enviados no snapshot público.
- A imagem usa a arte já cadastrada; se não houver arte, mostra um marcador com
  iniciais. Recomenda-se PNG/WebP transparente, sem margens. O sistema não
  segmenta imagens automaticamente. A composição não movimenta peças físicas
  nem atribui colisão. Portas e paredes UVTT continuam independentes.
- A publicação ainda usa o armazenamento local compartilhado pelo navegador.
  Imagens de elementos são deduplicadas por recurso; muitos retratos grandes
  podem exceder o limite de armazenamento. Nesse caso o erro de publicação é
  exibido e a saída anterior permanece.
