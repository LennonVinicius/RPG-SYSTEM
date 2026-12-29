# Mesa física — mapas em escalas e HUD compacto

> Esta etapa histórica foi sucedida pela [mesa de direção](direction-desk.md), sem fichas, ações ou motor de combate no HUD.

A seleção de cena (TV) e mapa (projetor) é independente. O botão Iniciar tudo publica ambos os recursos selecionados e aciona o ambiente da cena (áudio/LED); a publicação individual não troca a outra saída. O mestre escolhe previamente os recursos, que podem ter papéis Cena e mapa, Somente mapa ou Somente cena. Mapas têm três escalas: Mundo, Vilas e regiões, Locais e interiores. Vincule o mapa superior no editor para navegar por hierarquia. A aba Todos mostra o nível atual; filtros por escala permitem localizar qualquer recurso, e a pesquisa aceita nome/código.

Mapas novos de mundo/região ficam sem grade, coordenadas e fichas por padrão. Mapas locais preservam o padrão tático, ajustável no menu Ferramentas (névoa, escala física, locais, rotas, atmosfera, posição dos heróis). Layout salvo por mapa continua prevalecendo sobre defaults. A TV não recebe as fichas. Imagens importadas permanecem no formato original do mapa após o recorte; vídeos MP4/WebM até 64 MB são repetidos em silêncio. Efeitos visuais são configuráveis por saída; o áudio e LED seguem a cena e não mudam porque o mapa mudou. Não há arte oficial de Ooo incluída; o mestre importa sua própria arte.

O HUD mantém o palco no centro, biblioteca à esquerda, fichas e três comandos no rodapé. O painel abre sob demanda, a biblioteca recolhe no combate/loja. Não existe mais "Ampliar palco", "Ação livre / IA" ou diálogo digitado na interface de sessão. As APIs legadas de arbitragem não foram excluídas para evitar regressões em outros clientes; a aba de IA também foi retirada das configurações do jogo.

Compatibilidade: registros existentes sem tipo/escala são tratados como cena e mapa local. Sessões antigas usam o mapa vinculado à cena como fallback; após selecionar um mapa, a escolha independente é persistida. Aguarde confirmação de salvamento no menu da sessão antes de recarregar (autosave com debounce).
 
Verificação Chromium: check_map_library.py (escala, seleção independente, persistência, tamanho do mapa), check_scene_p1.py (câmera, rotas, mixer, transições), check_scene_stage.py (névoa, escala, atmosfera), check_hud_ui.py (agora mesa de direção, roteiro e elenco). Usar banco isolado por execução.
