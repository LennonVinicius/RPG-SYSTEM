import type { SessionState, SyncEvent } from "./game-types";

export const SESSION_STORAGE_KEY = "bebox-rpg-session-v1";
export const PUBLIC_STORAGE_KEY = "bebox-rpg-public-v1";
export const SYNC_CHANNEL = "bebox-rpg-public-sync";

/** Boundary for the existing local demo and the future Python backend adapter. */
export interface SessionAdapter {
  load(): SessionState | null;
  save(state: SessionState): void;
  exportBackup(state: SessionState): string;
}

export class DemoSessionAdapter implements SessionAdapter {
  load(): SessionState | null {
    const raw = window.localStorage.getItem(SESSION_STORAGE_KEY);
    if (!raw) return null;
    try {
      const parsed = JSON.parse(raw) as SessionState;
      return parsed.schemaVersion === 1 ? parsed : null;
    } catch {
      return null;
    }
  }

  save(state: SessionState): void {
    window.localStorage.setItem(SESSION_STORAGE_KEY, JSON.stringify(state));
  }

  exportBackup(state: SessionState): string {
    return JSON.stringify({ exportedAt: new Date().toISOString(), kind: "bebox-demo-backup", state }, null, 2);
  }
}

/** Contract for a future transport without prescribing backend endpoints. */
export interface RealtimeTransport {
  connect(sessionId: string, onEvent: (event: SyncEvent) => void): () => void;
  publish(event: SyncEvent): void;
}
