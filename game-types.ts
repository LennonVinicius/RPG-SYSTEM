export type GameMode =
  | "exploration"
  | "dialogue"
  | "combat"
  | "commerce"
  | "rest"
  | "travel"
  | "cinematic"
  | "break";

export type CampaignStatus = "active" | "paused" | "archived";
export type MissionStatus = "undiscovered" | "available" | "active" | "completed" | "failed" | "abandoned";
export type NpcExpression = "neutral" | "happy" | "sad" | "angry" | "afraid" | "surprised" | "suspicious" | "threatening" | "hurt";

export interface Campaign {
  id: string;
  name: string;
  description: string;
  system: string;
  lastSession: string;
  sessionNumber: number;
  location: string;
  status: CampaignStatus;
  cover: string;
}

export interface Ability {
  id: string;
  name: string;
  description: string;
  cost?: string;
}

export interface InventoryItem {
  id: string;
  name: string;
  category: "weapon" | "armor" | "equipment" | "consumable" | "material" | "artifact" | "quest";
  quantity: number;
  description: string;
  value: number;
  equipped: boolean;
  image?: string;
  rarity: "common" | "uncommon" | "rare";
}

export interface Hero {
  id: string;
  name: string;
  title: string;
  image?: string;
  hidden: boolean;
  status: string;
  level: number;
  experience: number;
  hp: number;
  maxHp: number;
  focus: number;
  maxFocus: number;
  coins: number;
  attributes: Record<string, number>;
  biography: string;
  personality: string;
  notes: string;
  conditions: string[];
  relationships: string[];
  abilities: Ability[];
  spells: Ability[];
  inventory: InventoryItem[];
}

export interface Npc {
  id: string;
  name: string;
  role: string;
  image?: string;
  species: string;
  appearance: string;
  personality: string;
  biography: string;
  goals: string;
  fears: string;
  knowledge: string[];
  secrets: string[];
  relationships: string[];
  attitude: string;
  location: string;
  hp: number;
  maxHp: number;
  expression: NpcExpression;
  present: boolean;
  privateNotes: string;
}

export interface Scene {
  id: string;
  name: string;
  region: string;
  publicDescription: string;
  privateDescription: string;
  period: string;
  weather: string;
  image: string;
  alternateImage?: string;
  map: string;
  mapOrientation: number;
  scale: number;
  grid: boolean;
  npcIds: string[];
  hiddenNpcIds: string[];
  clues: string[];
  objects: string[];
  encounters: string[];
  music: string;
  ambience: string[];
  lightProfile: string;
  entryTransition: string;
  exitTransition: string;
}

export interface Combatant {
  id: string;
  sourceId: string;
  name: string;
  image?: string;
  kind: "hero" | "ally" | "enemy";
  hp: number;
  maxHp: number;
  resource: number;
  maxResource: number;
  initiative: number;
  conditions: string[];
}

export interface CombatLog {
  id: string;
  text: string;
  round: number;
}

export interface CombatState {
  active: boolean;
  round: number;
  turn: number;
  participants: Combatant[];
  history: CombatLog[];
}

export interface DiceRoll {
  id: string;
  actor: string;
  dice: string;
  modifier: number;
  rolled: number[];
  total: number;
  interpretation: string;
  source: "physical" | "digital";
  createdAt: string;
}

export interface SessionEvent {
  id: string;
  kind: "scene" | "action" | "combat" | "reward" | "save" | "system" | "dialogue";
  text: string;
  createdAt: string;
  private: boolean;
}

export interface MissionObjective {
  id: string;
  text: string;
  completed: boolean;
  optional: boolean;
}

export interface Mission {
  id: string;
  title: string;
  summary: string;
  status: MissionStatus;
  objectives: MissionObjective[];
  rewards: string[];
  relatedHeroIds: string[];
}

export interface MapMarker {
  id: string;
  x: number;
  y: number;
  label: string;
  color: "gold" | "coral" | "turquoise";
}

export interface HiddenArea {
  id: string;
  x: number;
  y: number;
  width: number;
  height: number;
}

export interface PublicMapState {
  sceneId: string;
  map: string;
  sceneName: string;
  zoom: number;
  rotation: number;
  x: number;
  y: number;
  grid: boolean;
  gridSize: number;
  hiddenAreas: HiddenArea[];
  markers: MapMarker[];
  frozen: boolean;
  neutral: boolean;
}

export type PresentationKind = "scene" | "dialogue" | "combat" | "document" | "item" | "cinematic" | "break" | "neutral";

export interface PublicPresentation {
  kind: PresentationKind;
  sceneId: string;
  sceneName: string;
  sceneImage: string;
  title: string;
  text?: string;
  speakerName?: string;
  speakerImage?: string;
  itemImage?: string;
  combatants?: Array<Pick<Combatant, "id" | "name" | "image" | "kind" | "hp" | "maxHp" | "conditions">>;
}

export interface PublicProjection {
  revision: number;
  map: PublicMapState;
  presentation: PublicPresentation;
}

export interface AudioState {
  master: number;
  music: number;
  ambience: number;
  effects: number;
  voices: number;
  playing: boolean;
  muted: boolean;
  track: string;
  loop: boolean;
  duckDuringDialogue: boolean;
}

export interface LightingState {
  on: boolean;
  profile: string;
  color: string;
  brightness: number;
  transition: number;
  automatic: boolean;
  connected: false;
}

export interface AppSettings {
  textScale: "small" | "normal" | "large";
  reducedMotion: boolean;
  highContrast: boolean;
  language: "pt-BR";
  layoutMode: "single" | "printed" | "notebook-tv" | "full";
  audioOutput: string;
  lightingType: "demo" | "wled-future";
  lightingAddress: string;
  aiMode: "manual" | "assisted" | "ai-master";
  spoilerFree: boolean;
  shortcuts: boolean;
}

export interface LibraryResource {
  id: string;
  name: string;
  category: string;
  description: string;
  image?: string;
  favorite: boolean;
  campaignId?: string;
}

export interface ShopItem extends InventoryItem {
  stock: number;
}

export interface SessionChapter {
  id: string;
  number: number;
  title: string;
  date: string;
  duration: string;
  cover: string;
  summary: string;
  publicSummary: string;
  participants: string[];
  locations: string[];
  highlights: string[];
  rewards: string[];
  privateNotes: string;
}

export interface SessionState {
  schemaVersion: 1;
  revision: number;
  campaignId: string;
  sessionId: string;
  sessionNumber: number;
  campaigns: Campaign[];
  currentSceneId: string;
  mode: GameMode;
  previousMode: GameMode;
  heroes: Hero[];
  npcs: Npc[];
  scenes: Scene[];
  mission: Mission;
  combat: CombatState;
  rolls: DiceRoll[];
  events: SessionEvent[];
  history: SessionChapter[];
  map: Omit<PublicMapState, "map" | "sceneName">;
  presentation: {
    kind: PresentationKind;
    title: string;
    text?: string;
    npcId?: string;
    itemId?: string;
    documentId?: string;
  };
  audio: AudioState;
  lighting: LightingState;
  settings: AppSettings;
  library: LibraryResource[];
  shopStock: ShopItem[];
  lastSaved: string;
}

export interface FreeActionInput {
  heroId: string;
  description: string;
  target: string;
  context: string;
  attribute: string;
  resolution: "automatic-success" | "failure" | "roll" | "narrative";
  physicalRoll?: number;
  outcome: string;
}

export interface SyncEvent {
  sessionId: string;
  revision: number;
  source: string;
  projection: PublicProjection;
}
