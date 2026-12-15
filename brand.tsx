import { Link } from "@tanstack/react-router";

export function BeboxMark({ className = "size-10" }: { className?: string }) {
  return (
    <svg className={className} viewBox="0 0 64 64" fill="none" aria-hidden="true">
      <path d="M32 5 53 17v26L32 57 11 43V17L32 5Z" fill="var(--primary)" stroke="var(--accent)" strokeWidth="2.5" />
      <path d="m32 12 13 8v17l-13 9-13-9V20l13-8Z" fill="var(--night)" stroke="var(--accent)" strokeWidth="1.5" />
      <path d="M23 38V23h9.2c5.2 0 7.8 2 7.8 5.4 0 2-1.1 3.5-3.2 4.3 3 .7 4.5 2.2 4.5 4.7 0 4.3-3.3 6.6-9.2 6.6H23v-6Zm7.3-7.2c2 0 3-.6 3-1.9s-1-1.8-3-1.8h-.7v3.7h.7Zm.8 7c2.2 0 3.3-.7 3.3-2.1 0-1.4-1.1-2-3.3-2h-1.5v4.1h1.5Z" fill="var(--accent)" />
      <path d="m45 10 1.5 4.5L51 16l-4.5 1.5L45 22l-1.5-4.5L39 16l4.5-1.5L45 10Z" fill="var(--magic)" />
    </svg>
  );
}

export function Brand({ compact = false, linked = true }: { compact?: boolean; linked?: boolean }) {
  const content = (
    <span className="brand-lockup">
      <BeboxMark className={compact ? "size-9" : "size-14"} />
      <span>
        <span className={compact ? "brand-name brand-name-compact" : "brand-name"}>BEBOX <b>RPG</b></span>
        {!compact && <span className="brand-tagline">Histórias ganham mesa</span>}
      </span>
    </span>
  );
  return linked ? <Link to="/" aria-label="Bebox RPG — início">{content}</Link> : content;
}

export function AdventurerSilhouette({ className = "" }: { className?: string }) {
  return (
    <svg className={className} viewBox="0 0 240 320" fill="none" aria-label="Silhueta ilustrada de aventureiro">
      <path d="M74 280c8-41 7-73 4-106-3-29 12-55 32-63-8-5-13-15-13-27 0-21 13-36 31-36s31 15 31 36c0 12-5 22-14 28 25 8 36 33 32 63-4 35-3 67 5 105l-31 1-12-72-4 72H74Z" fill="var(--secondary)" stroke="var(--accent)" strokeWidth="4" strokeLinejoin="round" />
      <path d="m160 124 39-61 7 5-31 66M81 142l-38 46 8 8 42-36" stroke="var(--accent)" strokeWidth="7" strokeLinecap="round" />
      <path d="m45 202-8 18 17 8 10-18-19-8Z" fill="var(--magic)" stroke="var(--accent)" strokeWidth="3" />
    </svg>
  );
}
