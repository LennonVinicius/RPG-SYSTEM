import { useEffect, useState } from "react";
import type { PublicProjection, SessionState } from "./game-types";
import { PUBLIC_STORAGE_KEY, SYNC_CHANNEL } from "./session-adapter";

export function buildPublicProjection(state: SessionState): PublicProjection {
  const scene = state.scenes.find((item) => item.id === state.currentSceneId) ?? state.scenes[0];
  const npc = state.npcs.find((item) => item.id === state.presentation.npcId);
  const item = state.shopStock.find((entry) => entry.id === state.presentation.itemId)
    ?? state.heroes.flatMap((hero) => hero.inventory).find((entry) => entry.id === state.presentation.itemId);
  const kind = state.presentation.kind;

  if (!scene) {
    return {
      revision: state.revision,
      map: {
        sceneId: "", map: "", sceneName: "", zoom: 1, rotation: 0, x: 0, y: 0,
        grid: false, gridSize: 48, hiddenAreas: [], markers: [], frozen: false, neutral: true,
      },
      presentation: { kind: "neutral", sceneId: "", sceneName: "", sceneImage: "", title: "Bebox RPG" },
    };
  }

  return {
    revision: state.revision,
    map: {
      ...state.map,
      sceneId: scene.id,
      sceneName: scene.name,
      map: scene.map,
    },
    presentation: {
      kind,
      sceneId: scene.id,
      sceneName: scene.name,
      sceneImage: scene.image,
      title: state.presentation.title || scene.name,
      ...(state.presentation.text && (kind === "dialogue" || kind === "document" || kind === "cinematic" || kind === "break")
        ? { text: state.presentation.text }
        : {}),
      ...(npc && (kind === "dialogue" || kind === "scene")
        ? { speakerName: npc.name, speakerImage: npc.image }
        : {}),
      ...(item && kind === "item" ? { itemImage: item.image } : {}),
      ...(kind === "combat" && state.combat.active
        ? {
            combatants: state.combat.participants.map(({ id, name, image, kind: combatantKind, hp, maxHp, conditions }) => ({
              id, name, ...(image ? { image } : {}), kind: combatantKind, hp, maxHp, conditions,
            })),
          }
        : {}),
    },
  };
}

export function usePublicProjection(fallback: PublicProjection): PublicProjection {
  const [projection, setProjection] = useState<PublicProjection>(fallback);

  useEffect(() => {
    const read = () => {
      const raw = window.localStorage.getItem(PUBLIC_STORAGE_KEY);
      if (!raw) return;
      try {
        setProjection(JSON.parse(raw) as PublicProjection);
      } catch {
        // Keep the safe, non-private fallback.
      }
    };
    read();
    const channel = "BroadcastChannel" in window ? new BroadcastChannel(SYNC_CHANNEL) : null;
    const onMessage = (event: MessageEvent<PublicProjection>) => setProjection(event.data);
    channel?.addEventListener("message", onMessage);
    window.addEventListener("storage", read);
    return () => {
      channel?.removeEventListener("message", onMessage);
      channel?.close();
      window.removeEventListener("storage", read);
    };
  }, []);

  return projection;
}
