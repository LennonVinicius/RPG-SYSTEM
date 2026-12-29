import type {StageElement,StageComposition} from './StageElements'
import type {UvttMap} from './UvttMap'
import type {MapPin,MapRoute,MapLayer} from './TacticalMap'
import type {VisualProfile,SceneTransition} from './SceneStage'
export type Hero = {
  id: string; name: string; role: string; story: string; art?: string; hidden?: boolean;
  current: number; max: number; notes: string; fields: Record<string, string>;
  attributes?: Record<string, number>; heroPoints?: number; experience?: number;
}
export type DataField = string | number | boolean | string[]
export type StockEntry = { itemId:string; quantity:number; buy:number; sell:number; currency:string; notes:string }
export type NpcRoutine = {start:string;end:string;sceneId:string;activity:string}
export type NpcRelation = {targetId:string;kind:string;trust:number;notes:string}
export type NpcGoal = {title:string;milestones:{eventId:string;label:string}[];shareWithActor:boolean}
export type SceneEnvironment = { backgroundTrack?:string; ambientTrack?:string; effectTracks?:string[]; transition?:SceneTransition; entryTrack?:string; exitTrack?:string; ledColor?:string; brightness?:number; npcIds?:string[]; tvVisual?:VisualProfile; mapVisual?:VisualProfile }
export type MapScope = "world" | "region" | "local"
export const mapScopes:Record<MapScope,string> = {world:"Mundo",region:"Vilas e regiões",local:"Locais e interiores"}
export const mapScopeOf=(r?:Resource):MapScope=>r?.mapScope??"local"
export const supportsMap=(r:Resource)=>r.presentationKind!=="scene"
export const supportsScene=(r:Resource)=>r.presentationKind!=="map"
export type Resource = { id: string; name: string; category: string; description: string; favorite?: boolean; background?: string; map?: string; backgroundVideo?:string; mapVideo?:string; mapPins?:MapPin[]; mapRoutes?:MapRoute[]; mapLayers?:MapLayer[]; mapDimensions?:{width:number;height:number}; mapUvtt?:UvttMap; mapElements?:StageElement[]; sceneElements?:StageElement[]; mapFloor?:string; parentSceneId?:string; mapScope?:MapScope; presentationKind?:"both"|"map"|"scene"; art?:string; code?:string; fields?:Record<string,DataField>; environment?:SceneEnvironment; stock?:StockEntry[]; expressions?:{name:string;art:string}[]; audioId?:string; routines?:NpcRoutine[]; relations?:NpcRelation[]; goals?:NpcGoal[] }
export type Campaign = {
  id: string; name: string; description: string; system: string; cover?: string;
  archived: boolean; heroes: Hero[]; resources: Resource[];
}
export type CastCue = {id:string;expression?:number}
export type PublicCharacter = {name:string;art?:string}
export type Session = { id: string; campaignId: string; title: string; number: number; scene: string; mapScene?:string; castByScene?:Record<string,CastCue[]>; elementsByStage?:Record<string,StageElement[]>; savedAt: string; notes: string; ended?: boolean }
export type Settings = { reduced: boolean; large: boolean; table: string; audio: number; mode: string; spoilers: boolean }
export type Game = { campaigns: Campaign[]; library: Resource[]; sessions: Session[]; settings: Settings }
export type PublicPresentation = { title: string; description: string; cover?: string; map?: string; sceneId?: string; mapScope?:MapScope; video?:string; visual?:VisualProfile; mapPins?:MapPin[]; mapRoutes?:MapRoute[]; mapLayers?:MapLayer[]; mapGridColumns?:number; mapLayoutId?:string; transition?:SceneTransition; shop?:{name:string;items:string[]}; battle?:{turn:string;round:number}; npcs?: PublicCharacter[]; elements?:StageComposition }
export const art = '/game/art/menu.webp'
export const sceneArt: Record<string, {background: string; map?: string}> = { taverna: {background:'/game/art/tavern.webp',map:'/game/art/map-tavern.webp'}, floresta: {background:'/game/art/forest.webp',map:'/game/art/map-forest.webp'}, ruinas: {background:'/game/art/ruins.webp'} }
export const genres = ['Cenas e mapas', 'NPCs', 'Heróis', 'Objetos', 'Inimigos e criaturas', 'Combates e encontros', 'Documentos', 'Itens', 'Armas', 'Equipamentos', 'Magias e proezas', 'Missões', 'Eventos', 'Sons e músicas', 'Iluminação', 'Locais e rotas', 'Companheiros', 'Facções e reputação', 'Economia e moedas', 'Negócios e propriedades', 'Atividades e coleta', 'Projetos e receitas', 'Transportes e portais', 'Regras', 'Informações da campanha']
export const libraryGenres = [...genres.slice(0, -1), 'Armaduras', 'Consumíveis', 'Imagens', 'Ambientações', 'Modelos de fichas']
export const uid = () => globalThis.crypto?.randomUUID?.() ?? `${Date.now()}-${Math.random().toString(36).slice(2)}`
export const newHero = (): Hero => ({ id: uid(), name: '', role: '', story: '', current: 6, max: 6, notes: '', fields: {} })
export const newCampaign = (): Campaign => ({ id: uid(), name: '', description: '', system: 'Regras da mesa', archived: false, heroes: [], resources: [] })
const heroes = [
  ['Luma', 'Guardiã das sementes', 'Coleciona sementes de lugares improváveis e acredita que toda floresta tem algo a ensinar.'],
  ['Bento', 'Cozinheiro das estradas', 'Transformou a panela da família em escudo e nunca abandona um companheiro.'],
  ['Tilda', 'Inventora do impossível', 'Uma inventora que dá nomes a cada parafuso.'],
  ['Iori', 'Cantor de histórias', 'Viaja reunindo histórias que quase foram esquecidas.'],
]
const resources: Resource[] = [
  { id: 'taverna', name: 'Taverna do Lampião Torto', category: 'Cenas e mapas', description: 'Luz âmbar, chá de amora e viajantes que chegam com a chuva.' },
  { id: 'floresta', name: 'Bosque das Luzes Errantes', category: 'Cenas e mapas', description: 'Pequenos clarões dançam entre as copas. O caminho parece mudar com o vento.' },
  { id: 'ruinas', name: 'Ruínas do Vale Estelar', category: 'Cenas e mapas', description: 'Torres adormecidas sobre o rio guardam a última luz do dia.' },
  { id: 'vespa', name: 'Vespa do Lampião', category: 'NPCs', description: 'Uma comerciante que dá nomes às suas chaleiras e conhece os atalhos da região.' },
  { id: 'brolhos', name: 'Brolhos de espinho', category: 'Combates e encontros', description: 'Criaturinhas territoriais defendem um ninho sob as raízes.' },
  { id: 'carta', name: 'Carta com selo de cera', category: 'Documentos', description: '“Se as lanternas se apagarem, siga o rio até a torre.”' },
  { id: 'missao', name: 'A última lanterna', category: 'Missões', description: 'Descubra por que as luzes do vale começaram a se apagar.' },
  { id: 'item', name: 'Bússola de vaga-lumes', category: 'Itens', description: 'Uma caixa de latão que aponta para a luz mais próxima.' },
]
resources.forEach(r => { if (sceneArt[r.id]) Object.assign(r, sceneArt[r.id]); if(r.id==="vespa") {r.art="/game/art/mabel.webp";r.fields={occupation:"Comerciante",merchant:true};} })
export const demo: Game = {
  campaigns: [{
    id: 'vale-estelar', name: 'O Vale Estelar', cover: '/game/art/campaign.webp',
    description: 'Quando as últimas lanternas se apagam, quatro viajantes seguem um rio de estrelas rumo a um castelo que ninguém se lembra de ter construído.',
    system: 'Regras livres · demonstração', archived: false,
    heroes: heroes.map(([name, role, story], index) => ({ ...newHero(), heroPoints:5, experience:0, attributes:Object.fromEntries(["Teimosia","Confusão","Esperteza","Falastrice","Esportividade"].map((k,i)=>[k,i===index?4:2])), id: `heroi-${index}`, name, role, story, art: `/game/art/${["luma","bento","tilda","iori"][index]}.webp` })),
    resources,
  }],
  library: resources,
  sessions: [],
  settings: { reduced: false, large: false, table: 'Tela única', audio: 70, mode: 'Mestre manual', spoilers: false },
}
export const storageKey = 'bebox-workbench-v1'
export const presentationKey = (id: string) => `bebox-workbench-public-${id}`
export const gameStorage = {
  load(): Game {
    try { const data = localStorage.getItem(storageKey); return data ? parseGame(data) : normalizeGame(demo) } catch { return normalizeGame(demo) }
  },
  save(game: Game) { localStorage.setItem(storageKey, JSON.stringify(game)) },
}
export function parseCampaign(value: unknown): Campaign {
  const c = value as Campaign
  if (!c || typeof c.name !== 'string' || !c.name.trim() || typeof c.description !== 'string' || typeof c.system !== 'string' || typeof c.id !== 'string' || !Array.isArray(c.heroes) || !c.heroes.every(h => h && typeof h.name === 'string' && typeof h.id === 'string' && typeof h.current === 'number' && typeof h.max === 'number' && h.fields && typeof h.fields === 'object') || !validResources(c.resources)) throw Error('Campanha inválida.')
  return {...c,resources:normalizeResources(c.resources)}
}
function validResources(value: Resource[]) {
  return Array.isArray(value) && value.every(r => r && typeof r.id === 'string' && typeof r.name === 'string' && typeof r.category === 'string' && typeof r.description === 'string')
}
export function parseGame(raw: string): Game {
  const g = JSON.parse(raw) as Game
  if (!g || !Array.isArray(g.campaigns) || !validResources(g.library) || !Array.isArray(g.sessions) || !g.sessions.every(s => s && ['id', 'campaignId', 'title', 'scene', 'savedAt', 'notes'].every(key => typeof s[key as keyof Session] === 'string') && typeof s.number === 'number') || !g.settings) throw Error('Arquivo de jogo inválido.')
  g.campaigns.forEach(parseCampaign)
  return normalizeGame({ ...g, settings: { ...demo.settings, ...g.settings } })
}
export function download(name: string, data: unknown) {
  const url = URL.createObjectURL(new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' }))
  const link = document.createElement('a')
  link.href = url
  link.download = `${name}.json`
  link.click()
  setTimeout(() => URL.revokeObjectURL(url), 1000)
}
export const formatDate = (date: string) => new Intl.DateTimeFormat('pt-BR', { dateStyle: 'medium', timeStyle: 'short' }).format(new Date(date))

export const attributes = ['Teimosia','Confusão','Esperteza','Falastrice','Esportividade']
export const prefixes: Record<string,string> = {'Cenas e mapas':'CM','NPCs':'NPC','Objetos':'OBJ','Inimigos e criaturas':'IC','Combates e encontros':'CE','Documentos':'DOC','Itens':'IT','Armas':'ARM','Equipamentos':'EQ','Armaduras':'AR','Consumíveis':'CON','Magias e proezas':'MP','Missões':'MIS','Eventos':'EV','Sons e músicas':'SOM','Iluminação':'LUZ','Locais e rotas':'LR','Companheiros':'COM','Facções e reputação':'FAC','Economia e moedas':'ECO','Negócios e propriedades':'NEG','Atividades e coleta':'AT','Projetos e receitas':'PR','Transportes e portais':'TP','Regras':'REG'}
export function nextResourceCode(rows:Resource[],category:string):string {
  const p=prefixes[category]??'REC'
  const n=Math.max(0,...rows.map(r=>{const m=r.code?.match(new RegExp('^'+p+'-([0-9]+)$'));return m?Number(m[1]):0}))+1
  return p+'-'+String(n).padStart(5,'0')
}
export function normalizeResources(rows:Resource[]):Resource[] {
  const used=new Set<string>(),valid:Resource[]=[]
  for(const r of rows) {
    const p=prefixes[r.category]??'REC'
    const code=r.code&&new RegExp('^'+p+'-[0-9]{5,}$').test(r.code)&&!used.has(r.code)?r.code:nextResourceCode([...rows,...valid],r.category)
    used.add(code);valid.push({...r,code,fields:r.fields??{}})
  }
  return valid
}
export function normalizeGame(g:Game):Game {return {...g,library:normalizeResources(g.library),campaigns:g.campaigns.map(c=>({...c,resources:normalizeResources(c.resources)}))}}
export function upsertResource(rows:Resource[],r:Resource):Resource[] {
  const old=rows.find(x=>x.id===r.id)
  const code=old&&old.category===r.category&&old.code?old.code:nextResourceCode(rows,r.category)
  const record={...r,code}
  return old?rows.map(x=>x.id===r.id?record:x):[...rows,record]
}
