# Contrato inicial de rotas (proposta, não implementado)

| Rota | Função | Visibilidade |
|---|---|---|
| `/master` | Mesa de direção | Privada |
| `/tablet` | Controle responsivo | Privada |
| `/studio` | Cadastro de conteúdo | Privada |
| `/laboratory` | Testes de IA | Privada |
| `/operator` | Operação sem spoilers | Restrita |
| `/view/map` | Mapa e posicionamento | Pública filtrada |
| `/view/shop` | Loja atual | Pública filtrada |
| `/view/scene` | Ambiente | Pública filtrada |
| `/view/dialogue` | Retrato e fala | Pública filtrada |
| `/view/combat` | Turnos e dados revelados | Pública filtrada |
| `/view/document` | Materiais revelados | Pública filtrada |
| `/view/blank` | Tela neutra | Pública |
| `/display/tv` | Exibição dinâmica TV | Pública filtrada |
| `/display/projector` | Exibição dinâmica projetor | Pública filtrada |

Cada display mantém a própria URL e recebe comandos autorizados para mudar seu conteúdo, sem recarregar manualmente. Rotas diretas apresentam apenas a cena autorizada. Sessão, identidade, pareamento e reconexão serão definidos antes da implementação. Não transmitir dados privados pelo canal público.

## Modo operador (F03-B/F15-G)
`/studio/operator` permite ao mestre emitir/revogar uma credencial separada, liberar uma única fala aprovada ou copiar um snapshot já publicado. `/operator` é o painel restrito responsivo; API `/api/v1/operator` com bearer próprio. Sem acesso ao mundo, catálogo, planejamento ou próximas falas. Operador pode publicar exatamente o conteúdo liberado em alvos permitidos e ocultar as telas. Uma credencial por pareamento, revogada junto dele. Acesso local ao computador do mestre continua sendo uma fronteira de confiança; não usar o mesmo perfil de navegador ou compartilhar a credencial do mestre. LAN somente confiável, HTTPS ainda pendente. `/tablet` permanece pendente como controlador completo.
