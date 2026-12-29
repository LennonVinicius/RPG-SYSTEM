# Bebox RPG — padrão de produção de artes v1

Proposta inicial para geração experimental; medir a resolução e proporção nativas da TV e do projetor antes de gerar todo o acervo. Padrão inicial 16:9 / Full HD. Não deformar ou recortar automaticamente mapas antigos: mapas são importados integralmente; apenas a TV usa recorte 16:9. A TV usa preenchimento (cover); a prévia tática conserva a proporção e a geometria da grade. Se o projetor for 16:10 ou 4:3, usar resolução/proporção correspondente em uma etapa de calibração em vez de esticar a arte.

| Arte | Original sugerido | Uso / formato |
|---|---|---|
| Cenário TV | 3840×2160 ou 1920×1080 | 16:9, WebP/JPG ou PNG de origem; sem HUD/texto/personagens incorporados |
| Mapa de mundo | 4096–8192 px de largura | Proporção livre, vista cartográfica; rótulos integrados só se deliberados |
| Mapa regional | 4096–8192 px de largura | Proporção livre, vista aérea, edifícios/caminhos legíveis |
| Mapa local/tático | 3840×2160 ou maior | Proporção livre, ortográfico top-down (90°), sem grade/peças/legendas; sistema desenha grade |
| Personagem/NPC/criatura | 1080×1440 ou 1440×1920 | 3:4, PNG/WebP com transparência real, corpo inteiro, pés alinhados, margem 8–12% |
| Expressão/transformação | Igual ao retrato principal | Mesma escala, posição, luz, ângulo e tela transparente |
| Objeto/item/ícone | 1024×1024 | 1:1, PNG/WebP transparente; quadrado é recomendado para ícones |
| Capa da campanha | 1200×1600 | 3:4, arte vertical, texto fora da imagem |

Guardar originais de alta qualidade em pastas externas. Importador atual gera derivadas em WebP/JPG (PNG/WebP para alpha) até Full HD para cenários e até 1080×1440 para retratos, sem ampliar fonte pequena. Limites atuais de entrada: 20 MB e 40 MP; recorte comprimido <= 900 mil caracteres; planejamento JSON <= 64 MB. Mapas originais agora ficam em arquivos locais referenciados: 64 MB por imagem, 100 MP, máximo 16384 px por lado, biblioteca de 4 GB. Outros retratos/cenários ainda usam o recorte comprimido. Aderir à resolução nativa da mesa, não estirar mapas.

## Animação
- Formato vídeo MP4 H.264 (principal) / WebM VP9 (alternativo), 16:9 para TV e proporção livre para mapa, 1080p a 24/30 fps; opção leve 720p. Sem áudio embutido, HDR ou barras pretas. Loop de 6–12 s (até 20 s para cenários), preferir 2–8 MB por arquivo; atual máximo 64 MB por arquivo / 512 MB biblioteca de vídeo. Primeiro/último quadros com continuidade, câmera fixa, mapa absolutamente estável. Imagem base com composição idêntica; a publicação usa vídeo em loop e imagem como fallback. Não gerar movimentos que alterem a posição de paredes, portas, miniaturas ou piso na projeção.
- Efeitos de chuva, neve, neblina, brasas, dia/noite: já disponíveis no motor visual. Priorizar imagens estáticas com efeitos do sistema, animar pontualmente água, fogo, vegetação, nuvens, reflexos, partículas. Evitar GIF como arte de tela inteira.
- Personagens: retratos e expressões estáticas transparentes primeiro. Futuro: spritesheets PNG/WebP com alpha ou WebM VP9 com alpha validado no navegador local; idle 2–4 s, 12–24 fps, enquadramento fixo; ainda não há importação de animações de personagens.
- Sons em canais separados: efeitos, ambiente e trilha, loops de 30–120 s; formatos aceitos pelo sistema conforme cadastro. Nenhuma música incorporada aos vídeos.
- Identidade visual: fantasia cartunesca original, contornos claros, formas expressivas, paleta coesa e alto contraste suave para projeção. Evitar textos/grade/marcas/logos, copiar assets específicos ou depender de filtros pesados. 
- Nomes: CM-00001_cena_dia.webp, CM-00001_mapa.webp, CM-00001_cena_loop.webm, NPC-00001_neutro.png, NPC-00001_surpreso.png. Usar códigos reais do catálogo, versões _v01 para originais revisados.

## Mapas extensos e efeitos em camadas
- No cadastro, importe a imagem original; não há redução de resolução ou recorte. O navegador ainda decodifica a imagem inteira (não é streaming por tiles). Para este PC, começar com 4096 px e testar mapas de 8192 px antes de produzir toda a biblioteca.
- Na mesa, Ferramentas → Névoa / escala → Escala física: meça a largura útil da projeção em tela cheia (cm), informe a dimensão real da célula e as colunas totais do mapa. Por exemplo, 100 cm, quadrado de 2,5 cm, 80 colunas = mapa de 200 cm de largura; somente parte dele é projetada. Use Visão geral para escolher a região, ou Mover para arrastar, e Enviar visão para aplicar a câmera. A prévia do mestre conserva a escala relativa à sua largura; a geometria visível pode diferir se a proporção das telas divergir.
- Ferramentas → Camadas: fogo, água, portal, luz, névoa local, imagem/objeto e vídeo. Posicione com clique, ajuste tamanho e opacidade. Camadas iniciam privadas, podem ser mostradas na mesa e salvas no cadastro. Os efeitos acompanham a câmera e são recobertos pela névoa de guerra. Para vídeo em loop, use arquivos leves e câmera fixa. Não é um editor de máscaras ou spritesheets.
- Andares: no cadastro, vincule mapas ao mesmo mapa superior e preencha o campo Andar / nível. Na mesa aparece a seleção de andares quando existirem dois ou mais níveis. Selecionar não publica automaticamente.
- Backup: junto ao banco SQLite, copie também os diretórios irmãos `<nome-do-banco>.maps` e `<nome-do-banco>.videos`. A recuperação desses arquivos não está automatizada; manter os originais externos.
