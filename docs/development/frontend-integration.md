# Frontend unificado — direção de arte e integração

## Referências e escopo
Os esboços do proprietário definem a composição, não a paleta literal. A importação `import/bebox-rpg-frontend` (2c6df7c) mistura Figma Make e Lovable. Preservar ambas as origens até inventariar os ZIPs e validar a compilação. A base funcional é `feat/f01-python-foundation`; não reescrever seu histórico nem substituir o motor.

## Contrato visual
- Menu principal: arte em tela cheia, navegação à direita (Jogar, Organizar, Campanhas, Configurações).
- Campanhas e histórico: capas em galeria, criação explícita quando aplicável.
- Campanha: título à esquerda, arte dominante, opções à direita.
- Heróis: retratos de corpo em composição horizontal; ficha individual com navegação à esquerda e retrato à direita.
- Mesa: navegação lateral esquerda, mapa dominante e prévia de cena intercambiável à direita.
- Configuração: categorias à esquerda, galeria de cenas/mapas, NPCs, objetos, combate, documentos, itens, armas e rituais.
- Editor: cena e mapa lado a lado, NPCs e objetos associados.

## Direção provisória
Aproveitar os tokens Lovable de azul noturno, pergaminho, dourado e turquesa; avaliar artes e composição Figma antes de congelar a identidade. Tipografia legível, foco visível, navegação por teclado, movimento reduzido, fontes locais licenciadas ou fallback de sistema. Sem dependência de internet para jogar.

## Integração
Backend Python é a fonte de verdade. Reutilizar os contratos existentes, verificar implementação antes de mapear rotas. Separar operador restrito, estúdio privado e projeções públicas. Nunca enviar segredos ao navegador público. Preservar TV/projetor independentes, modo mapas impressos, miniaturas físicas e operação sem IA. Não portar o demo-engine como motor real.

## Evidências e gates
Inspecionados: AGENTS.md, package.json, package (1).json, ambas configurações Vite, index.html, index.tsx, __root.tsx, styles.css, READMEs e docs/routes.md. O manifesto principal e index.html pertencem ao Figma; manifesto alternativo e rotas TanStack pertencem ao Lovable. A estrutura interna dos ZIPs e a aparência renderizada ainda não foram verificadas.

- [ ] Inventariar arquivos e ZIPs das duas origens; verificar licenças das artes.
- [ ] Executar builds isolados e comparar telas renderizadas.
- [ ] Inventariar rotas/API reais e testes do backend atualizado.
- [ ] Consolidar componentes e tokens em uma implementação, sem alterar contratos privados.
- [ ] Integrar navegação, campanhas, heróis, mesa, biblioteca e editor.
- [ ] Testar persistência, sincronização, ausência de spoilers, acessibilidade, offline e regressão.
- [ ] Validar em notebook, tablet, TV e projetor antes de merge.

Nenhuma tela ou build está homologada nesta etapa. Trabalhar na branch feat/frontend-integration e reconciliar mudanças paralelas antes de integrar.
