# Frontend unificado — entrega 1

**Entrega 2:** consulte [a matriz técnica da Bíblia](biblia-integration.md). O caderno passou a persistir em SQLite e ganhou cadastros especializados; a ponte para o mundo de execução ainda é pendente. As notas abaixo registram o estado da primeira entrega.

Origem: branch `import/bebox-rpg-frontend` (2c6df7c), Figma Make (`src.zip`, `figma.zip`, `public.zip`) + Lovable (arquivos planos e artes). Base: `feat/frontend-integration` (c8922d1), que preserva o motor da fundação.

## Decisões
- **Figma:** reaproveitar a navegação React, menu cinematográfico, campanhas, fichas de heróis, biblioteca, histórico e editor; separar de infraestrutura de exportação Figma.
- **Lovable:** reaproveitar as artes panorâmicas, mapas ilustrados e retratos (inspecionados lado a lado), tokens azul noturno/pergaminho/dourado e quatro personagens fictícios e a comerciante Mabel. Não portar a Central do Mestre de Lovable, que era uma tela pendente, nem sua simulação de regras como motor real.
- Menu principal e campanha com opções à direita, galeria de capas, retratos de heróis, categorias à esquerda. Ficha individual com retrato à direita. Imagens locais, fontes de sistema, sem CDN.
- Editor de cena com imagem de TV e mapa distintos, exibidos lado a lado; upload local de imagens, persistência e exportação da bancada.
- Mesa real `/operator/desk`: mapa autorizado como área principal, prévia de TV alternável sem republicar, cenas/NPCs à esquerda, heróis abaixo, ações e comércio à direita. Integração pelos endpoints existentes, sem criar um segundo motor. A navegação de combate usa o controlador de combate Python existente. A TV real usa a mesma paleta: cenário em tela cheia, retrato do NPC em destaque, falas e painel público de heróis sempre no espaço da tela (sem a rolagem das cenas normais).
- O menu inicia em `/game/` se o bundle estiver compilado. A rota antiga `/operator/desk` permanece disponível; sem build, a raiz continua abrindo a mesa real.
- Operação separada de planejamento/demonstração local (localStorage e publicação local, em abas do mesmo navegador). O modo local é para dados fictícios, não uma fronteira de autenticação.
- O ensaio real pode registrar artes fornecidas nos endpoints de arte existentes e atribuí-las apenas ao mundo fictício recém-criado. O mapa ilustrado da taverna de ensaio é adaptado a 16:9 sem esticar/cortar a arte, com as três áreas ajustadas à ilustração. Vincula-se ao mundo fictício por API real e só é publicado pelo motor quando o mapa está totalmente revelado. Mapas de campanha continuam exigindo calibragem e aprovação individual do vínculo.
- Nenhum segredo, banco, credencial, campanha real ou novo mecanismo de regras adicionado.

## Pendências explícitas
- Migrar cadastros locais (campanhas, heróis, editor e histórico) para APIs privadas reais.
- Unificar visual das demais páginas legadas de combate, IA, áudio e estúdio; as rotas existentes permanecem funcionais.
- Validar licença das artes importadas antes de redistribuição externa; elas foram fornecidas pelo proprietário no repositório.
- Adicionar perfis de LED e integração WLED após escolher controlador. Testes com TV/projetor físicos e fita LED ainda pendentes.
- Tratar casos de perda de credenciais de pareamento e retomada de mundos em outras máquinas pela recuperação existente.

## Execução
Veja README. `npm ci && npm run build` em `frontend/game`, depois iniciar FastAPI. O frontend não precisa de internet, Node ativo, Supabase ou nova base durante a sessão.

## Validação executada
- Build TypeScript + Vite concluído (Node 24).
- Suite Python: 188 testes aprovados em ambiente Python 3.12 de inspeção; a instalação documentada do projeto continua exigindo Python 3.13.
- Suite Node: 19 testes aprovados.
- Chromium headless 1366×768, banco SQLite temporário: menu → Jogar → abrir mesa real → iniciar ensaio. Quatro retratos, mapa aprovado e carregado no iframe e projetor separado, compra real de mapa de treino por 3 moedas (10 → 7), diálogo de Mabel exibido na TV sem trocar o mapa do projetor, HUD completo sem rolagem vertical da TV (768/768), sem exceções JavaScript.
- Ensaios não substituem a prova com hardware real. O ambiente de teste não usa a campanha privada nem as credenciais do proprietário.

## Mesa unificada (ensaio integrado)

- Em **Jogar → O Vale Estelar → Começar sessão**, pesquisar cenas pelo nome/código; seleção é privada até **Iniciar tudo**.
- O botão publica TV e mapa juntos no mesmo navegador, inicia os áudios vinculados (saída/entrada/fundo) e envia o perfil de iluminação ao WLED opcional. A trilha sintetizada original é exclusiva do ensaio quando não há faixa cadastrada.
- Abra TV e mapa em janelas do mesmo perfil de navegador e mova para os monitores estendidos. Os heróis/vida/PH ficam privados no notebook. O mapa é a arte publicada; as miniaturas físicas são movimentadas pelo grupo.
- **Preparar exemplo jogável** cria um mundo SQLite isolado, ligado ao identificador da sessão neste perfil de navegador. A campanha e a Bíblia reais não são importadas. O ensaio tem quatro heróis, mercadora Vespa e guardião de treino. Compras/vendas e presentes alteram o estoque real; combate registra iniciativa, faces físicas, dano e turnos. Para proezas avançadas use o controle complementar autorizado.
- Ação livre: registrar tentativa, confirmar plano, informar dados quando necessário e aprovar a narração. IA local é opcional e depende do Ollama/modelo qwen3:1.7b instalado. Mudanças mecânicas não são inferidas do texto livre.
- Para WLED, inicie o servidor com `BEBOX_WLED_IP=192.168.x.x` (substituir pelo IPv4 privado real do seu controlador, sem URL). O adaptador envia cor sólida e brilho ao segmento 0 pela API local. Sem configuração, o áudio e as telas continuam funcionando. Outros protocolos e homologação física pendentes.
- Estado do motor persistido no banco; vínculo e autorização do ensaio ficam no armazenamento local do mesmo perfil de navegador. Exportar JSON do planejamento não equivale a backup completo do mundo de execução. Nenhuma vinculação automática com catálogo de campanhas personalizadas.

## HUD de mesa e dados físicos

- Referências de interação: [Foundry VTT — Physical Dice Rolls](https://foundryvtt.com/article/dice/), entrada manual por faces e confirmação; [Xbox Accessibility Guidelines](https://learn.microsoft.com/en-us/gaming/accessibility/guidelines), contraste, navegação e consistência. Não foram copiados recursos gráficos de jogos.
- A barra inferior mantém os quatro modos; o grupo permanece à direita. A cena se recolhe durante batalha e comércio; o mapa privado permanece sem recorte. O cenário de TV na prévia privada pode ser recortado para preencher a moldura, sem alterar a imagem publicada.
- No combate: ordem de iniciativa → alvo → faces físicas por clique ou teclado focalizado (1–6, Backspace para desfazer) → reação opcional → resolver pelo motor → resultado → próximo turno. O número de dados, dificuldade e limiar são editáveis pelo mestre quando as regras permitem; não há sorteio digital. As explosões só aceitam cadeias válidas de seis; o plano de ataque do inimigo vem do motor. Proezas avançadas continuam no operador complementar.
- Inventário por slots, negociação por cartões, transferência confirmada e ação livre com o mesmo componente de entrada de dados. Sem imagem vinculada, usa-se um ícone de categoria. O rascunho de rolagem do combate é preservado ao alternar painéis dentro do mesmo turno, não persiste ao recarregar.
- Validação: build TypeScript/Vite e Chromium 1366×768 com SQLite temporário; compra real (10→7 moedas), retração automática, ataque manual 6/5/4 com explosão 3 e reação 2, dano real e troca de turno, encerramento de combate e ação livre com faces físicas. A campanha privada e os dispositivos físicos não foram utilizados.
