# Biblioteca de cenas prontas

Estado: requisito de produto e proposta de implementação; nenhum pacote artístico ou funcionalidade foi implementado.

## Experiência do mestre
- Buscar e filtrar cenas por campanha, região, categoria e tags; favoritos, recentes e prévia privada.
- Escolher cena pronta, carregar configuração e enviar separadamente a TV, projetor ou tablet.
- Criar, editar, duplicar, importar e exportar modelos de cena. Configurações iniciais podem ser ajustadas antes de publicar.
- Ações livres e NPCs continuam usando o motor de regras, percepção e memória; nenhuma cena impõe roteiro fechado.
- Uso manual/offline obrigatório; IA e voz sintetizada opcionais.

## Modelo de cena (proposta)
Identificador, nome, categoria, região, tags, descrição pública, cenário e variantes visuais (dia/noite, clima, danos), mapa tático/impresso e áreas, pontos iniciais de miniaturas, objetos interativos, NPCs e expressões/vozes, trilha e ambiente sonoro, estoque opcional de estabelecimento, documentos reveláveis e gatilhos opcionais. Conteúdo reservado fica fora das exibições públicas.

## Catálogo inicial sugerido (exemplos fictícios, não oficiais da campanha)
- Reino Doce: taverna, padaria, praça, loja de doces, biblioteca.
- Outros locais: mercado, ferreiro, loja de grimórios, floresta, estrada, acampamento, ruínas e arena.
- Modelos genéricos independentes de universo: taverna, comércio, exploração, descanso, encontro, batalha e descoberta.

## Persistência
Distinguir modelo reutilizável de cena, local persistente da campanha e visita atual. Primeira visita instancia o estado inicial; voltar ao mesmo local restaura inventário, danos, posição e memória relevantes sem repor automaticamente itens ou NPCs mortos. Duplicar para novo local cria identidade independente. Não sobrescrever estado vivo ao atualizar um modelo.

## Exibições
Manter rotas /view/scene, /view/shop, /view/map, /view/dialogue e /view/document. Displays dinâmicos recebem somente dados públicos autorizados. Projetor pode conservar mapa enquanto TV apresenta loja ou diálogo. Modo impresso utiliza o mesmo identificador e áreas do mapa.

## Critérios de aceite futuros
1. Abrir cena cadastrada sem montar recursos manualmente.
2. Preparar cena sem alterar telas públicas até publicação.
3. Publicar conteúdos distintos nas saídas e retornar ao mapa.
4. Reabrir local visitado sem resetar consequências.
5. Duplicar modelo sem compartilhar inventários ou memórias.
6. Operar sem conexão de IA e com recursos locais.
7. Exportar mapa e materiais públicos sem segredos.
8. Validar licenças e manter assets privados fora do repositório público.
