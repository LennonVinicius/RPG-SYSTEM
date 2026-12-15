import { createContext, useContext, useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { toast } from "sonner";
import { art } from "../assets/art";
import { createInitialSession, lightingPresets } from "./demo-data";
import { advanceCombatTurn, applyPurchase, returnCombatTurn } from "./demo-engine";
import type {
  AppSettings, AudioState, Campaign, Combatant, DiceRoll, FreeActionInput, GameMode, Hero,
  LightingState, LibraryResource, Npc, PublicMapState, Scene, SessionEvent, SessionState,
} from "./game-types";
import { buildPublicProjection } from "./public-state";
import { DemoSessionAdapter, PUBLIC_STORAGE_KEY, SESSION_STORAGE_KEY, SYNC_CHANNEL } from "./session-adapter";

interface EventInput {
  kind: SessionEvent["kind"];
  text: string;
  private?: boolean;
}

interface SessionContextValue {
  state: SessionState;
  ready: boolean;
  update: (recipe: (state: SessionState) => SessionState, event?: EventInput) => void;
  setScene: (sceneId: string) => void;
  setMode: (mode: GameMode) => void;
  present: (kind: SessionState["presentation"]["kind"], title: string, options?: { text?: string; npcId?: string; itemId?: string }) => void;
  updateMap: (patch: Partial<Omit<PublicMapState, "map" | "sceneName">>) => void;
  updateAudio: (patch: Partial<AudioState>) => void;
  updateLighting: (patch: Partial<LightingState>) => void;
  updateSettings: (patch: Partial<AppSettings>) => void;
  updateHero: (heroId: string, patch: Partial<Hero>) => void;
  updateNpc: (npcId: string, patch: Partial<Npc>) => void;
  updateScene: (sceneId: string, patch: Partial<Scene>) => void;
  addHero: (hero: Hero) => void;
  addNpc: (npc: Npc) => void;
  addScene: (scene: Scene) => void;
  performFreeAction: (input: FreeActionInput) => void;
  startCombat: () => void;
  updateCombatant: (id: string, patch: Partial<Combatant>, log?: string) => void;
  nextTurn: () => void;
  previousTurn: () => void;
  endCombat: (resolution: string, reward: number) => void;
  recordRoll: (input: Omit<DiceRoll, "id" | "createdAt">) => void;
  buyItem: (heroId: string, itemId: string) => void;
  sellItem: (heroId: string, itemId: string) => void;
  toggleEquip: (heroId: string, itemId: string) => void;
  addItemToHero: (heroId: string, itemId: string) => void;
  restParty: () => void;
  saveCheckpoint: () => void;
  resetDemo: () => void;
  createCampaign: (input: Pick<Campaign, "name" | "description" | "system">) => string;
  updateCampaign: (id: string, patch: Partial<Campaign>) => void;
  duplicateCampaign: (id: string) => void;
  deleteCampaign: (id: string) => void;
  addLibraryResource: (resource: LibraryResource) => void;
  restoreBackup: (state: SessionState) => void;
}

const SessionContext = createContext<SessionContextValue | null>(null);
const uid = () => crypto.randomUUID();

export function SessionProvider({ children }: { children: ReactNode }) {
  const [state, setState] = useState<SessionState>(() => createInitialSession());
  const [ready, setReady] = useState(false);
  const adapter = useMemo(() => new DemoSessionAdapter(), []);
  const channelRef = useRef<BroadcastChannel | null>(null);

  useEffect(() => {
    const saved = adapter.load();
    if (saved) setState(saved);
    setReady(true);
    if ("BroadcastChannel" in window) channelRef.current = new BroadcastChannel(SYNC_CHANNEL);
    const onStorage = (event: StorageEvent) => {
      if (event.key !== SESSION_STORAGE_KEY || !event.newValue) return;
      try {
        const incoming = JSON.parse(event.newValue) as SessionState;
        setState((current) => incoming.revision > current.revision ? incoming : current);
      } catch {
        // A malformed external write must not interrupt a running session.
      }
    };
    window.addEventListener("storage", onStorage);
    return () => {
      channelRef.current?.close();
      channelRef.current = null;
      window.removeEventListener("storage", onStorage);
    };
  }, [adapter]);

  useEffect(() => {
    if (!ready) return;
    adapter.save(state);
    const projection = buildPublicProjection(state);
    window.localStorage.setItem(PUBLIC_STORAGE_KEY, JSON.stringify(projection));
    channelRef.current?.postMessage(projection);
  }, [adapter, ready, state]);

  useEffect(() => {
    document.documentElement.dataset["textScale"] = state.settings.textScale;
    document.documentElement.dataset["reducedMotion"] = String(state.settings.reducedMotion);
    document.documentElement.dataset["highContrast"] = String(state.settings.highContrast);
  }, [state.settings]);

  const update = (recipe: (current: SessionState) => SessionState, event?: EventInput) => {
    setState((current) => {
      const next = recipe(current);
      const log = event ? [{
        id: uid(), kind: event.kind, text: event.text, private: event.private ?? true, createdAt: new Date().toISOString(),
      }] : [];
      return { ...next, revision: current.revision + 1, lastSaved: new Date().toISOString(), events: [...next.events, ...log].slice(-160) };
    });
  };

  const setScene = (sceneId: string) => update((current) => {
    const scene = current.scenes.find((entry) => entry.id === sceneId);
    if (!scene) return current;
    const preset = lightingPresets.find((entry) => entry.name === scene.lightProfile);
    return {
      ...current,
      currentSceneId: sceneId,
      mode: "exploration",
      previousMode: current.mode,
      map: { ...current.map, sceneId, grid: scene.grid, rotation: scene.mapOrientation, zoom: scene.scale, frozen: false, neutral: false },
      presentation: { kind: "scene", title: scene.name },
      audio: { ...current.audio, track: scene.music },
      lighting: preset && current.lighting.automatic
        ? { ...current.lighting, profile: preset.name, color: preset.color, brightness: preset.brightness }
        : current.lighting,
    };
  }, { kind: "scene", text: "Cena carregada nas saídas públicas.", private: false });

  const setMode = (mode: GameMode) => update((current) => ({
    ...current,
    previousMode: current.mode,
    mode,
    presentation: mode === "break"
      ? { kind: "break", title: "Intervalo", text: "Voltamos em alguns minutos." }
      : mode === "cinematic"
        ? { kind: "cinematic", title: current.scenes.find((scene) => scene.id === current.currentSceneId)?.name ?? "Cena", text: "A história continua..." }
        : current.presentation,
  }));

  const present: SessionContextValue["present"] = (kind, title, options) => update((current) => ({
    ...current,
    presentation: {
      kind, title,
      ...(options?.text !== undefined ? { text: options.text } : {}),
      ...(options?.npcId ? { npcId: options.npcId } : {}),
      ...(options?.itemId ? { itemId: options.itemId } : {}),
    },
  }), { kind: kind === "dialogue" ? "dialogue" : "system", text: `Apresentação atualizada: ${title}.`, private: false });

  const value: SessionContextValue = {
    state, ready, update, setScene, setMode, present,
    updateMap: (patch) => update((current) => ({ ...current, map: { ...current.map, ...patch } })),
    updateAudio: (patch) => update((current) => ({ ...current, audio: { ...current.audio, ...patch } })),
    updateLighting: (patch) => update((current) => ({ ...current, lighting: { ...current.lighting, ...patch } })),
    updateSettings: (patch) => update((current) => ({ ...current, settings: { ...current.settings, ...patch } })),
    updateHero: (heroId, patch) => update((current) => ({ ...current, heroes: current.heroes.map((hero) => hero.id === heroId ? { ...hero, ...patch } : hero) })),
    updateNpc: (npcId, patch) => update((current) => ({ ...current, npcs: current.npcs.map((npc) => npc.id === npcId ? { ...npc, ...patch } : npc) })),
    updateScene: (sceneId, patch) => update((current) => ({ ...current, scenes: current.scenes.map((scene) => scene.id === sceneId ? { ...scene, ...patch } : scene) })),
    addHero: (hero) => update((current) => ({ ...current, heroes: [...current.heroes, hero] }), { kind: "system", text: `${hero.name} foi adicionado aos heróis.` }),
    addNpc: (npc) => update((current) => ({ ...current, npcs: [...current.npcs, npc] }), { kind: "system", text: `${npc.name} foi criado durante a sessão.` }),
    addScene: (scene) => update((current) => ({ ...current, scenes: [...current.scenes, scene] })),
    performFreeAction: (input) => update((current) => {
      const hero = current.heroes.find((entry) => entry.id === input.heroId);
      const roll = input.resolution === "roll" ? [{
        id: uid(), actor: hero?.name ?? "Jogador", dice: "1d20 (demonstração)", modifier: 0,
        rolled: [input.physicalRoll ?? 1], total: input.physicalRoll ?? 1,
        interpretation: "Registro físico; interpretação definida pelo mestre.", source: "physical" as const, createdAt: new Date().toISOString(),
      }] : [];
      return { ...current, rolls: [...roll, ...current.rolls].slice(0, 60) };
    }, { kind: "action", text: `${input.description} — ${input.outcome || "Resolução narrativa registrada pelo mestre."}` }),
    startCombat: () => update((current) => {
      if (current.combat.active) return current;
      const heroes: Combatant[] = current.heroes.filter((hero) => !hero.hidden).map((hero, index) => ({
        id: `combat-${hero.id}`, sourceId: hero.id, name: hero.name, ...(hero.image ? { image: hero.image } : {}), kind: "hero", hp: hero.hp, maxHp: hero.maxHp,
        resource: hero.focus, maxResource: hero.maxFocus, initiative: 14 - index, conditions: hero.conditions,
      }));
      const enemies: Combatant[] = ["Musgo-espinho", "Cipó-bravo", "Cogumelo-errante"].map((name, index) => ({
        id: `enemy-${index + 1}`, sourceId: `mossling-${index + 1}`, name, image: art.mosslings, kind: "enemy", hp: 10 + index * 2,
        maxHp: 10 + index * 2, resource: 0, maxResource: 0, initiative: 12 - index * 2, conditions: [],
      }));
      return {
        ...current, mode: "combat", previousMode: current.mode,
        combat: { active: true, round: 1, turn: 0, participants: [...heroes, ...enemies].sort((a, b) => b.initiative - a.initiative), history: [{ id: uid(), text: "Combate fictício iniciado pelo mestre.", round: 1 }] },
        presentation: { kind: "combat", title: "Encontro no vale" },
        lighting: current.lighting.automatic ? { ...current.lighting, profile: "Combate", color: "#D86C63" } : current.lighting,
      };
    }, { kind: "combat", text: "Combate iniciado com participantes fictícios.", private: false }),
    updateCombatant: (id, patch, log) => update((current) => ({
      ...current,
      combat: {
        ...current.combat,
        participants: current.combat.participants.map((entry) => entry.id === id ? { ...entry, ...patch, hp: Math.max(0, Math.min(entry.maxHp, patch.hp ?? entry.hp)) } : entry),
        history: log ? [...current.combat.history, { id: uid(), text: log, round: current.combat.round }] : current.combat.history,
      },
    })),
    nextTurn: () => update((current) => ({ ...current, combat: advanceCombatTurn(current.combat) })),
    previousTurn: () => update((current) => ({ ...current, combat: returnCombatTurn(current.combat) })),
    endCombat: (resolution, reward) => update((current) => ({
      ...current,
      mode: current.previousMode === "combat" ? "exploration" : current.previousMode,
      combat: { ...current.combat, active: false, history: [...current.combat.history, { id: uid(), text: `Combate encerrado: ${resolution}. Recompensa fictícia: ${reward} moedas por herói.`, round: current.combat.round }] },
      heroes: current.heroes.map((hero) => {
        const combatant = current.combat.participants.find((entry) => entry.sourceId === hero.id);
        return { ...hero, hp: combatant?.hp ?? hero.hp, focus: combatant?.resource ?? hero.focus, coins: hero.coins + reward };
      }),
      presentation: { kind: "scene", title: current.scenes.find((scene) => scene.id === current.currentSceneId)?.name ?? "Cena" },
      lighting: current.lighting.automatic ? { ...current.lighting, profile: "Vitória", color: "#E4BC70", brightness: 86 } : current.lighting,
    }), { kind: "reward", text: `Combate encerrado por ${resolution}. Cada herói recebeu ${reward} moedas fictícias.`, private: false }),
    recordRoll: (input) => update((current) => ({ ...current, rolls: [{ ...input, id: uid(), createdAt: new Date().toISOString() }, ...current.rolls].slice(0, 60) })),
    buyItem: (heroId, itemId) => {
      let message = "Compra registrada.";
      update((current) => {
        const hero = current.heroes.find((entry) => entry.id === heroId);
        const stock = current.shopStock.find((entry) => entry.id === itemId);
        if (!hero || !stock) return current;
        const result = applyPurchase(hero, stock);
        if (!result.ok) {
          message = result.reason === "insufficient-coins" ? "Moedas insuficientes." : "Produto esgotado.";
          return current;
        }
        message = `${stock.name} adicionado ao inventário de ${hero.name}.`;
        return {
          ...current,
          heroes: current.heroes.map((entry) => entry.id === heroId ? result.hero : entry),
          shopStock: current.shopStock.map((entry) => entry.id === itemId ? result.stock : entry),
        };
      }, { kind: "reward", text: `Transação fictícia registrada: ${itemId}.` });
      toast(message);
    },
    sellItem: (heroId, itemId) => update((current) => {
      const hero = current.heroes.find((entry) => entry.id === heroId);
      const owned = hero?.inventory.find((entry) => entry.id === itemId);
      if (!hero || !owned || owned.value <= 0) return current;
      const remaining = owned.quantity - 1;
      return {
        ...current,
        heroes: current.heroes.map((entry) => entry.id === heroId ? {
          ...entry, coins: entry.coins + Math.max(1, Math.floor(owned.value / 2)),
          inventory: remaining > 0 ? entry.inventory.map((item) => item.id === itemId ? { ...item, quantity: remaining } : item) : entry.inventory.filter((item) => item.id !== itemId),
        } : entry),
      };
    }, { kind: "reward", text: "Venda fictícia registrada pela metade do valor do item." }),
    toggleEquip: (heroId, itemId) => update((current) => ({
      ...current, heroes: current.heroes.map((hero) => hero.id === heroId ? { ...hero, inventory: hero.inventory.map((item) => item.id === itemId ? { ...item, equipped: !item.equipped } : item) } : hero),
    })),
    addItemToHero: (heroId, itemId) => update((current) => {
      const item = current.shopStock.find((entry) => entry.id === itemId);
      if (!item) return current;
      return { ...current, heroes: current.heroes.map((hero) => {
        if (hero.id !== heroId) return hero;
        const existing = hero.inventory.find((entry) => entry.id === itemId);
        return { ...hero, inventory: existing ? hero.inventory.map((entry) => entry.id === itemId ? { ...entry, quantity: entry.quantity + 1 } : entry) : [...hero.inventory, { ...item, quantity: 1 }] };
      }) };
    }, { kind: "reward", text: "Item fictício distribuído pelo mestre." }),
    restParty: () => update((current) => ({ ...current, heroes: current.heroes.map((hero) => ({ ...hero, hp: hero.maxHp, focus: hero.maxFocus })), mode: "rest", presentation: { kind: "cinematic", title: "Um momento de descanso", text: "O grupo recupera o fôlego. Recursos restaurados apenas nesta demonstração." } }), { kind: "system", text: "Descanso fictício: saúde e foco restaurados.", private: false }),
    saveCheckpoint: () => update((current) => current, { kind: "save", text: "Ponto de recuperação criado localmente." }),
    resetDemo: () => {
      const fresh = createInitialSession();
      setState((current) => ({ ...fresh, revision: current.revision + 1 }));
      toast("Demonstração restaurada ao início.");
    },
    createCampaign: (input) => {
      const id = uid();
      update((current) => ({ ...current, campaigns: [...current.campaigns, {
        ...input, id, lastSession: "Nenhuma sessão", sessionNumber: 0, location: "Local ainda não definido", status: "paused", cover: art.campaign,
      }] }));
      return id;
    },
    updateCampaign: (id, patch) => update((current) => ({ ...current, campaigns: current.campaigns.map((campaign) => campaign.id === id ? { ...campaign, ...patch } : campaign) })),
    duplicateCampaign: (id) => update((current) => {
      const source = current.campaigns.find((campaign) => campaign.id === id);
      return source ? { ...current, campaigns: [...current.campaigns, { ...source, id: uid(), name: `${source.name} — cópia`, status: "paused", sessionNumber: 0, lastSession: "Nenhuma sessão" }] } : current;
    }),
    deleteCampaign: (id) => update((current) => ({ ...current, campaigns: current.campaigns.filter((campaign) => campaign.id !== id) })),
    addLibraryResource: (resource) => update((current) => ({ ...current, library: [...current.library, resource] })),
    restoreBackup: (restored) => setState((current) => ({ ...restored, revision: current.revision + 1, lastSaved: new Date().toISOString() })),
  };

  return <SessionContext.Provider value={value}><div className="contents" data-session-ready={ready}>{children}</div></SessionContext.Provider>;
}

export function useSession(): SessionContextValue {
  const value = useContext(SessionContext);
  if (!value) throw new Error("useSession must be used inside SessionProvider");
  return value;
}
