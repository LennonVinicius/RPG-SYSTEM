import type { CombatState, Hero, InventoryItem, ShopItem } from "./game-types";

export type PurchaseResult =
  | { ok: true; hero: Hero; stock: ShopItem }
  | { ok: false; reason: "insufficient-coins" | "out-of-stock" };

export function applyPurchase(hero: Hero, shopItem: ShopItem): PurchaseResult {
  if (shopItem.stock < 1) return { ok: false, reason: "out-of-stock" };
  if (hero.coins < shopItem.value) return { ok: false, reason: "insufficient-coins" };
  const existing = hero.inventory.find((entry) => entry.id === shopItem.id);
  const inventory = existing
    ? hero.inventory.map((entry) => entry.id === shopItem.id ? { ...entry, quantity: entry.quantity + 1 } : entry)
    : [...hero.inventory, { ...shopItem, quantity: 1, stock: undefined } as unknown as InventoryItem];
  const cleanInventory = inventory.map(({ ...entry }) => {
    if ("stock" in entry) delete (entry as InventoryItem & { stock?: number }).stock;
    return entry;
  });
  return {
    ok: true,
    hero: { ...hero, coins: hero.coins - shopItem.value, inventory: cleanInventory },
    stock: { ...shopItem, stock: shopItem.stock - 1 },
  };
}

export function advanceCombatTurn(combat: CombatState): CombatState {
  if (!combat.active || combat.participants.length === 0) return combat;
  const next = combat.turn + 1;
  const wrapped = next >= combat.participants.length;
  const round = wrapped ? combat.round + 1 : combat.round;
  return {
    ...combat,
    turn: wrapped ? 0 : next,
    round,
    history: [
      ...combat.history,
      {
        id: `turn-${combat.round}-${combat.turn}-${combat.history.length}`,
        text: wrapped ? `Rodada ${round} iniciada. O histórico anterior foi preservado.` : `Turno ${next + 1} iniciado.`,
        round,
      },
    ],
  };
}

export function returnCombatTurn(combat: CombatState): CombatState {
  if (!combat.active || combat.participants.length === 0) return combat;
  const previous = combat.turn - 1;
  const wrapped = previous < 0;
  return {
    ...combat,
    turn: wrapped ? combat.participants.length - 1 : previous,
    round: wrapped ? Math.max(1, combat.round - 1) : combat.round,
    history: [
      ...combat.history,
      {
        id: `return-${combat.round}-${combat.turn}-${combat.history.length}`,
        text: "Navegação de turno corrigida pelo mestre; nenhuma ação registrada foi apagada.",
        round: combat.round,
      },
    ],
  };
}
