import { createLink, Link } from "@tanstack/react-router";
import { ArrowLeft, ChevronRight, LoaderCircle, Sparkles } from "lucide-react";
import { forwardRef, type ButtonHTMLAttributes, type ComponentProps, type ComponentPropsWithoutRef, type ReactNode } from "react";
import { Brand } from "./brand";
import { cn } from "../lib/utils";

export function GameButton({ variant = "secondary", size = "md", className, children, ...props }: ButtonHTMLAttributes<HTMLButtonElement> & {
  variant?: "primary" | "secondary" | "ghost" | "danger";
  size?: "sm" | "md" | "lg" | "icon";
}) {
  return <button className={cn("game-button", `game-button-${variant}`, `game-button-${size}`, className)} {...props}>{children}</button>;
}

type GameLinkVariants = {
  variant?: "primary" | "secondary" | "ghost" | "danger";
  size?: "sm" | "md" | "lg" | "icon";
};

const GameLinkAnchor = forwardRef<HTMLAnchorElement, ComponentPropsWithoutRef<"a"> & GameLinkVariants>(function GameLinkAnchor({ variant = "secondary", size = "md", className, ...props }, ref) {
  return <a ref={ref} className={cn("game-button", `game-button-${variant}`, `game-button-${size}`, className)} {...props} />;
});

export const GameLink = createLink(GameLinkAnchor);

export function Ornament({ children, className = "" }: { children: ReactNode; className?: string }) {
  return <div className={cn("ornament-panel", className)}>{children}</div>;
}

export function SectionTitle({ eyebrow, title, description, action }: { eyebrow?: string; title: string; description?: string; action?: ReactNode }) {
  return (
    <div className="section-title">
      <div className="min-w-0">
        {eyebrow && <span className="eyebrow">{eyebrow}</span>}
        <h1>{title}</h1>
        {description && <p>{description}</p>}
      </div>
      {action}
    </div>
  );
}

export function BackLink({ to = "/", params, label = "Voltar" }: { to: ComponentProps<typeof GameLink>["to"]; params?: ComponentProps<typeof GameLink>["params"]; label?: string }) {
  return <GameLink to={to} {...(params ? { params } : {})} variant="ghost" size="sm"><ArrowLeft />{label}</GameLink>;
}

export function MenuShell({ children, title, subtitle, background, back = "/", className = "" }: {
  children: ReactNode;
  title: string;
  subtitle?: string;
  background?: string;
  back?: ComponentProps<typeof GameLink>["to"];
  className?: string;
}) {
  return (
    <main className={cn("menu-screen", className)}>
      {background && <img className="menu-screen-bg" src={background} alt="" fetchPriority="high" />}
      <div className="menu-screen-shade" />
      <header className="menu-topbar">
        <Brand compact />
        <nav aria-label="Navegação principal" className="menu-nav">
          <Link to="/play">Jogar</Link>
          <Link to="/campaigns">Campanhas</Link>
          <Link to="/library">Organizar</Link>
          <Link to="/settings">Configurações</Link>
        </nav>
        <span className="demo-chip"><Sparkles /> Demonstração local</span>
      </header>
      <div className="menu-content">
        <div className="menu-heading">
          <BackLink to={back} />
          <span className="eyebrow">Bebox RPG</span>
          <h1>{title}</h1>
          {subtitle && <p>{subtitle}</p>}
        </div>
        {children}
      </div>
    </main>
  );
}

export function Meter({ value, max, tone = "health", label }: { value: number; max: number; tone?: "health" | "focus" | "xp"; label?: string }) {
  const percent = max > 0 ? Math.max(0, Math.min(100, (value / max) * 100)) : 0;
  return (
    <div className="meter-wrap" aria-label={label ? `${label}: ${value} de ${max}` : undefined}>
      <div className="meter-track"><div className={cn("meter-fill", `meter-${tone}`)} style={{ width: `${percent}%` }} /></div>
      {label && <span>{label} <b>{value}/{max}</b></span>}
    </div>
  );
}

export function EmptyState({ title, description, action }: { title: string; description: string; action?: ReactNode }) {
  return <div className="empty-state"><Sparkles /><h3>{title}</h3><p>{description}</p>{action}</div>;
}

export function LoadingRune({ label = "Preparando a aventura" }: { label?: string }) {
  return <div className="loading-rune" role="status"><LoaderCircle className="animate-spin" /><span>{label}</span></div>;
}

export function InlineNotice({ children, tone = "info" }: { children: ReactNode; tone?: "info" | "warning" | "private" }) {
  return <div className={cn("inline-notice", `notice-${tone}`)}>{children}</div>;
}

export function Field({ label, children, hint }: { label: string; children: ReactNode; hint?: string }) {
  return <label className="field"><span>{label}</span>{children}{hint && <small>{hint}</small>}</label>;
}

export function DetailRow({ label, value }: { label: string; value: ReactNode }) {
  return <div className="detail-row"><span>{label}</span><strong>{value}</strong></div>;
}

export function CardLinkArrow() {
  return <span className="card-link-arrow"><ChevronRight /></span>;
}
