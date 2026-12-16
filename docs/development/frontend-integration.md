# Frontend unificado — entrega 1

Origem: branch `import/bebox-rpg-frontend` (2c6df7c), Figma Make (`src.zip`, `figma.zip`, `public.zip`) + Lovable (arquivos planos e artes). Base: `feat/frontend-integration` (c8922d1), que preserva o motor da fundação.

## Decisões
- **Figma:** reaproveitar a navegação React, menu cinematográfico, campanhas, fichas de heróis, biblioteca, histórico e editor; separar de infraestrutura de exportação Figma.
- **Lovable:** reaproveitar as artes panorâmicas, mapas ilustrados e retratos (inspecionados lado a lado), tokens azul noturno/pergaminho/dourado e quatro personagens fictícios. Não portar a Central do Mestre de Lovable, que era uma tela pendente, nem sua simulação de regras como motor real.
- Menu principal e campanha com opções à direita, galeria de capas, retratos de heróis, categorias à esquerda. Ficha individual com retrato à direita. Imagens locais, fontes de sistema, sem CDN.
- Editor de cena com imagem de TV e mapa distintos, exibidos lado a lado; upload local de imagens, persistência e exportação da bancada.
- Mesa real `/operator/desk`: mapa autorizado como área principal, prévia de TV alternável sem republicar, cenas/NPCs à esquerda, heróis abaixo, ações e comércio à direita. Integração pelos endpoints existentes, sem criar um segundo motor. A navegação de combate usa o controlador de combate Python existente.
- O menu inicia em `/game/` se o bundle estiver compilado. A rota antiga `/operator/desk` permanece disponível; sem build, a raiz continua abrindo a mesa real.
- Operação separada de planejamento/demonstração local (localStorage e publicação local, em abas do mesmo navegador). O modo local é para dados fictícios, não uma fronteira de autenticação.
- O ensaio real pode registrar artes fornecidas nos endpoints de arte existentes e atribuí-las apenas ao mundo fictício recém-criado. A geometria da projeção real continua conforme o motor; mapa artístico precisa de calibragem e aprovação do vínculo completo.
- Nenhum segredo, banco, credencial, campanha real ou novo mecanismo de regras adicionado.

## Pendências explícitas
- Migrar cadastros locais (campanhas, heróis, editor e histórico) para APIs privadas reais.
- Unificar visual das demais páginas legadas de combate, IA, áudio e estúdio; as rotas existentes permanecem funcionais.
- Validar licença das artes importadas antes de redistribuição externa; elas foram fornecidas pelo proprietário no repositório.
- Adicionar perfis de LED e integração WLED após escolher controlador. Testes com TV/projetor físicos e fita LED ainda pendentes.
- Tratar casos de perda de credenciais de pareamento e retomada de mundos em outras máquinas pela recuperação existente.

## Execução
Veja README. `npm ci && npm run build` em `frontend/game`, depois iniciar FastAPI. O frontend não precisa de internet, Node ativo, Supabase ou nova base durante a sessão.
