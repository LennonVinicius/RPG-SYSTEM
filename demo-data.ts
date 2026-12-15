import { art } from "../assets/art";
import type { InventoryItem, SessionState, ShopItem } from "./game-types";

export const modeLabels = {
  exploration: "Exploração",
  dialogue: "Diálogo",
  combat: "Combate",
  commerce: "Comércio",
  rest: "Descanso",
  travel: "Viagem",
  cinematic: "Cinematográfica",
  break: "Intervalo",
} as const;

export const expressionLabels = {
  neutral: "Neutra", happy: "Feliz", sad: "Triste", angry: "Irritada", afraid: "Assustada",
  surprised: "Surpresa", suspicious: "Desconfiada", threatening: "Ameaçadora", hurt: "Ferida",
} as const;

export const lightingPresets = [
  { name: "Taverna", color: "#E4BC70", brightness: 72 },
  { name: "Floresta", color: "#629B79", brightness: 58 },
  { name: "Caverna", color: "#243B53", brightness: 42 },
  { name: "Magia", color: "#9272BD", brightness: 68 },
  { name: "Combate", color: "#D86C63", brightness: 66 },
  { name: "Descanso", color: "#F4E7CB", brightness: 45 },
  { name: "Mistério", color: "#655B9F", brightness: 40 },
  { name: "Vitória", color: "#E4BC70", brightness: 86 },
] as const;

const item = (
  id: string,
  name: string,
  category: InventoryItem["category"],
  description: string,
  value: number,
  quantity = 1,
  rarity: InventoryItem["rarity"] = "common",
  image?: string,
): InventoryItem => ({
  id, name, category, description, value, quantity, rarity, equipped: false, ...(image ? { image } : {}),
});

export const shopCatalog: ShopItem[] = [
  { ...item("potion", "Poção de brilho", "consumable", "Uma infusão fictícia que cintila em tons de turquesa.", 12), stock: 4 },
  { ...item("rope", "Corda de cipó", "equipment", "Resistente, flexível e surpreendentemente cheirosa.", 5), stock: 3 },
  { ...item("rations", "Kit de viagem", "consumable", "Pão de castanha, frutas secas e chá da Mabel.", 8), stock: 6 },
  { ...item("compass", "Bússola dos Atalhos", "artifact", "Objeto fictício que aponta para caminhos esquecidos.", 45, 1, "rare", art.relic), stock: 1 },
  { ...item("cloak", "Manto de folhas", "armor", "Um manto leve costurado com folhas que não murcham.", 24, 1, "uncommon"), stock: 2 },
];

export function createInitialSession(): SessionState {
  const now = new Date().toISOString();
  return {
    schemaVersion: 1,
    revision: 0,
    campaignId: "chamado-do-vale",
    sessionId: "demo",
    sessionNumber: 3,
    campaigns: [
      {
        id: "chamado-do-vale",
        name: "O Chamado do Vale",
        description: "Uma taverna entre raízes, uma floresta que sussurra e ruínas que guardam canções esquecidas.",
        system: "Hora de Aventura RPG · regras configuráveis",
        lastSession: "Hoje, 19:42",
        sessionNumber: 3,
        location: "Taverna da Última Lanterna",
        status: "active",
        cover: art.campaign,
      },
    ],
    currentSceneId: "tavern",
    mode: "exploration",
    previousMode: "exploration",
    heroes: [
      {
        id: "luma", name: "Luma", title: "Guardiã das sementes", image: art.luma, hidden: false,
        status: "Pronta para explorar", level: 3, experience: 240, hp: 24, maxHp: 28, focus: 9, maxFocus: 12, coins: 38,
        attributes: { Corpo: 2, Agilidade: 3, Coração: 4, Intuição: 5 },
        biography: "Luma coleciona sementes de lugares improváveis e acredita que toda floresta tem algo a ensinar.",
        personality: "Curiosa, direta e protetora. Fala com plantas mesmo quando elas não respondem.",
        notes: "Ainda não decidiu se confia na bússola encontrada na estrada.", conditions: [], relationships: ["Bento · confiança", "Tilda · aprendizagem"],
        abilities: [
          { id: "luma-1", name: "Círculo de brotos", description: "Proeza fictícia: faz pequenas plantas florescerem ao redor.", cost: "2 foco" },
          { id: "luma-2", name: "Olhar atento", description: "Observa detalhes naturais que passariam despercebidos." },
        ],
        spells: [{ id: "luma-m1", name: "Luz de vaga-lume", description: "Cria uma luz suave e móvel. Efeito narrativo de demonstração.", cost: "1 foco" }],
        inventory: [item("luma-staff", "Cajado-flor", "weapon", "Madeira viva e uma flor luminosa.", 18, 1, "uncommon"), item("luma-seeds", "Sementes cantantes", "material", "Emitem um zumbido suave ao anoitecer.", 2, 5)],
      },
      {
        id: "bento", name: "Bento", title: "Cozinheiro das estradas", image: art.bento, hidden: false,
        status: "Com fome de aventura", level: 3, experience: 240, hp: 32, maxHp: 32, focus: 7, maxFocus: 9, coins: 26,
        attributes: { Corpo: 5, Agilidade: 2, Coração: 4, Intuição: 3 },
        biography: "Transformou a panela da família em escudo e nunca abandona um companheiro — nem uma boa receita.",
        personality: "Generoso, brincalhão e corajoso. Quando está nervoso, começa a cozinhar.", notes: "", conditions: [],
        relationships: ["Luma · amizade", "Iori · parceiros de canções"],
        abilities: [{ id: "bento-1", name: "Na minha frente, não", description: "Proeza fictícia para proteger um aliado próximo." }],
        spells: [],
        inventory: [item("bento-pan", "Panela-escudo", "weapon", "Uma panela reforçada cheia de histórias e pequenas marcas.", 15, 1, "uncommon"), item("bento-tea", "Chá reconfortante", "consumable", "Uma mistura quente para o acampamento.", 4, 3)],
      },
      {
        id: "tilda", name: "Tilda", title: "Inventora do impossível", image: art.tilda, hidden: false,
        status: "Medindo o desconhecido", level: 3, experience: 240, hp: 20, maxHp: 22, focus: 13, maxFocus: 14, coins: 51,
        attributes: { Corpo: 2, Agilidade: 3, Coração: 3, Intuição: 5 },
        biography: "Uma inventora que dá nomes a cada parafuso e insiste que acidentes são descobertas apressadas.",
        personality: "Espirituosa, paciente e intensamente curiosa.", notes: "Pesquisando uma forma de engarrafar ecos.", conditions: ["Inspirada"],
        relationships: ["Luma · orgulho", "Mabel · clientela antiga"],
        abilities: [{ id: "tilda-1", name: "Solução improvisada", description: "Proeza fictícia para criar uma ferramenta com materiais disponíveis." }],
        spells: [{ id: "tilda-m1", name: "Vaga-lume mecânico", description: "Um pequeno autômato luminoso de demonstração.", cost: "1 foco" }],
        inventory: [item("tilda-tools", "Ferramentas minúsculas", "equipment", "Um estojo organizado por tamanho e probabilidade de explosão.", 12), item("tilda-firefly", "Vaga-lume de latão", "artifact", "Um autômato curioso que adora botões.", 25, 1, "rare")],
      },
      {
        id: "iori", name: "Iori", title: "Cantor de histórias", image: art.iori, hidden: false,
        status: "Ouvindo a próxima canção", level: 3, experience: 240, hp: 23, maxHp: 25, focus: 10, maxFocus: 12, coins: 31,
        attributes: { Corpo: 2, Agilidade: 4, Coração: 5, Intuição: 3 },
        biography: "Viaja reunindo histórias que quase foram esquecidas e sempre devolve algo bom aos lugares por onde passa.",
        personality: "Atento, gentil e surpreendentemente irônico.", notes: "", conditions: [], relationships: ["Bento · cumplicidade", "Tilda · admiração"],
        abilities: [{ id: "iori-1", name: "Refrão oportuno", description: "Proeza fictícia que inspira quem estiver ouvindo." }],
        spells: [{ id: "iori-m1", name: "Nota suspensa", description: "Sustenta uma nota no ar por alguns instantes, sem efeito oficial calculado.", cost: "1 foco" }],
        inventory: [item("iori-lute", "Alaúde de bordo", "equipment", "Instrumento de viagem com sonoridade doce.", 20), item("iori-book", "Livro de refrões", "quest", "Anotações e melodias coletadas pelo vale.", 0)],
      },
    ],
    npcs: [
      {
        id: "mabel", name: "Mabel", role: "Taverneira e comerciante", image: art.mabel, species: "Humana",
        appearance: "Tranças cor de cobre, avental de estrelas e um sorriso de quem conhece todas as fofocas do vale.",
        personality: "Acolhedora, perspicaz e prática.", biography: "Mantém a taverna entre as raízes há doze anos.",
        goals: "Manter viajantes em segurança e descobrir a origem das luzes na floresta.", fears: "Perder o arquivo de canções da taverna.",
        knowledge: ["Conhece os caminhos até a ponte velha.", "Ouviu três notas vindas das ruínas."],
        secrets: ["Guarda uma chave encontrada sob a taverna."], relationships: ["Tilda · fornecedora e amiga"],
        attitude: "Amigável", location: "Taverna da Última Lanterna", hp: 18, maxHp: 18, expression: "happy", present: true,
        privateNotes: "Só entrega a chave se alguém mencionar a canção de ninar sem melodia.",
      },
      {
        id: "musgo", name: "Musgo", role: "Criatura curiosa", image: art.mosslings, species: "Espírito da floresta",
        appearance: "Pequeno corpo de raízes, cogumelos no dorso e olhos cor de âmbar.", personality: "Desconfiado, brincalhão e territorial.",
        biography: "Vive perto da ponte e coleciona objetos perdidos.", goals: "Proteger o círculo de pedras.", fears: "Fogo muito próximo das raízes.",
        knowledge: ["Viu luzes perto das ruínas."], secrets: ["Escondeu uma fivela brilhante sob a ponte."], relationships: [], attitude: "Desconfiado",
        location: "Bosque dos Sussurros", hp: 10, maxHp: 10, expression: "suspicious", present: true, privateNotes: "Pode ser convencido com uma oferta interessante.",
      },
    ],
    scenes: [
      {
        id: "tavern", name: "Taverna da Última Lanterna", region: "Clareira do Vale", publicDescription: "Madeira quente, canecas coloridas e o cheiro reconfortante de pão de castanha.",
        privateDescription: "Mabel aguarda uma oportunidade para falar sobre as três notas ouvidas na noite anterior.", period: "Anoitecer", weather: "Chuva leve lá fora",
        image: art.tavern, map: art.mapTavern, mapOrientation: 0, scale: 1, grid: false, npcIds: ["mabel"], hiddenNpcIds: [],
        clues: ["Uma partitura sem última nota", "Pegadas úmidas junto à porta"], objects: ["Lareira", "Quadro de recados", "Balcão da Mabel"], encounters: [],
        music: "Canções junto à lareira", ambience: ["Chuva no telhado", "Fogo crepitando", "Conversas distantes"], lightProfile: "Taverna", entryTransition: "Suave", exitTransition: "Suave",
      },
      {
        id: "forest", name: "Bosque dos Sussurros", region: "Estrada das Raízes", publicDescription: "Cogumelos luminosos desenham pequenas constelações junto ao riacho.",
        privateDescription: "Os musgolinos protegem o círculo de pedras; o encontro pode virar conversa ou combate.", period: "Crepúsculo", weather: "Névoa baixa",
        image: art.forest, map: art.mapForest, mapOrientation: 0, scale: 1, grid: true, npcIds: ["musgo"], hiddenNpcIds: [],
        clues: ["Pequenas marcas na ponte", "Um refrão repetido pelo vento"], objects: ["Ponte velha", "Círculo de pedras", "Riacho"], encounters: ["Musgolinos travessos"],
        music: "Passos entre as copas", ambience: ["Riacho", "Folhas ao vento", "Insetos luminosos"], lightProfile: "Floresta", entryTransition: "Suave", exitTransition: "Suave",
      },
      {
        id: "ruins", name: "Ruínas do Céu Parado", region: "Alto do Vale", publicDescription: "Arcos antigos cercam um cristal suspenso, imóvel como uma gota de céu.",
        privateDescription: "Espaço preparado para improvisação; nenhuma revelação futura é definida nesta demonstração.", period: "Noite", weather: "Vento frio",
        image: art.ruins, map: art.mapForest, mapOrientation: 0, scale: 1, grid: true, npcIds: [], hiddenNpcIds: [],
        clues: ["Três marcas no altar"], objects: ["Cristal suspenso", "Arco partido"], encounters: [], music: "Ecos de cristal",
        ambience: ["Vento entre pedras", "Vibração distante"], lightProfile: "Mistério", entryTransition: "Lenta", exitTransition: "Suave",
      },
    ],
    mission: {
      id: "three-notes", title: "A canção de três notas", summary: "Descobrir por que o mesmo refrão desconhecido ecoa em pontos diferentes do vale.", status: "active",
      objectives: [
        { id: "obj-1", text: "Conversar com Mabel sobre o refrão", completed: false, optional: false },
        { id: "obj-2", text: "Investigar a ponte no Bosque dos Sussurros", completed: false, optional: false },
        { id: "obj-3", text: "Encontrar uma utilidade para a fivela brilhante", completed: false, optional: true },
      ],
      rewards: ["Recompensa narrativa definida pelo mestre"], relatedHeroIds: ["luma", "bento", "tilda", "iori"],
    },
    combat: { active: false, round: 0, turn: 0, participants: [], history: [] },
    rolls: [], events: [{ id: "start", kind: "system", text: "Demonstração iniciada na Taverna da Última Lanterna.", createdAt: now, private: false }],
    history: [
      { id: "chapter-3", number: 3, title: "A taverna entre as raízes", date: "15 de dezembro de 2026", duration: "Em andamento", cover: art.tavern, summary: "O grupo chega à Última Lanterna e percebe que a chuva não é o único som vindo da floresta.", publicSummary: "Uma noite acolhedora traz um refrão misterioso e novos caminhos.", participants: ["Luma", "Bento", "Tilda", "Iori"], locations: ["Taverna da Última Lanterna"], highlights: ["Encontro com Mabel", "O refrão de três notas"], rewards: [], privateNotes: "Nenhuma revelação futura definida; o mestre pode improvisar livremente." },
      { id: "chapter-2", number: 2, title: "Pegadas na estrada", date: "8 de dezembro de 2026", duration: "2h 48min", cover: art.forest, summary: "Pequenas pegadas molhadas conduzem o grupo até uma ponte antiga e um círculo de pedras coberto de musgo.", publicSummary: "O vale mostra seus primeiros sinais de magia antiga.", participants: ["Luma", "Bento", "Tilda", "Iori"], locations: ["Estrada das Raízes", "Ponte velha"], highlights: ["Objeto perdido encontrado", "Primeira visão das luzes"], rewards: ["Fivela brilhante"], privateNotes: "Registro fictício criado apenas para a demonstração." },
      { id: "chapter-1", number: 1, title: "O começo de qualquer coisa", date: "1 de dezembro de 2026", duration: "3h 12min", cover: art.campaign, summary: "Quatro viajantes seguem rumo ao vale por motivos diferentes e encontram uma razão para caminhar juntos.", publicSummary: "O grupo se forma na estrada para o vale.", participants: ["Luma", "Bento", "Tilda", "Iori"], locations: ["Portão do Vale"], highlights: ["O grupo se conhece"], rewards: ["Suprimentos de viagem"], privateNotes: "Capítulo inteiramente fictício." },
    ],
    map: { sceneId: "tavern", zoom: 1, rotation: 0, x: 0, y: 0, grid: false, gridSize: 48, hiddenAreas: [], markers: [], frozen: false, neutral: false },
    presentation: { kind: "scene", title: "Taverna da Última Lanterna" },
    audio: { master: 75, music: 58, ambience: 68, effects: 80, voices: 85, playing: false, muted: false, track: "Canções junto à lareira", loop: true, duckDuringDialogue: true },
    lighting: { on: true, profile: "Taverna", color: "#E4BC70", brightness: 72, transition: 800, automatic: true, connected: false },
    settings: { textScale: "normal", reducedMotion: false, highContrast: false, language: "pt-BR", layoutMode: "full", audioOutput: "Saída principal do navegador", lightingType: "demo", lightingAddress: "", aiMode: "assisted", spoilerFree: false, shortcuts: true },
    library: [
      { id: "lib-tavern", name: "Taverna da Última Lanterna", category: "Cenários", description: "Interior acolhedor entre as raízes de uma árvore gigante.", image: art.tavern, favorite: true, campaignId: "chamado-do-vale" },
      { id: "lib-forest-map", name: "Bosque — mapa de mesa", category: "Mapas", description: "Ponte, riacho e círculo de pedras vistos de cima.", image: art.mapForest, favorite: true, campaignId: "chamado-do-vale" },
      { id: "lib-mabel", name: "Mabel", category: "NPCs", description: "Taverneira, comerciante e guardiã de histórias.", image: art.mabel, favorite: false, campaignId: "chamado-do-vale" },
      { id: "lib-mosslings", name: "Musgolinos travessos", category: "Encontros", description: "Encontro fictício que permite combate, fuga ou negociação.", image: art.mosslings, favorite: true, campaignId: "chamado-do-vale" },
      { id: "lib-compass", name: "Bússola dos Atalhos", category: "Artefatos", description: "Objeto evolutivo fictício de caminhos esquecidos.", image: art.relic, favorite: false },
      { id: "lib-letter", name: "Bilhete sem assinatura", category: "Documentos", description: "Uma pista de demonstração com visualizador público.", favorite: false, campaignId: "chamado-do-vale" },
    ],
    shopStock: shopCatalog.map((entry) => ({ ...entry })),
    lastSaved: now,
  };
}
