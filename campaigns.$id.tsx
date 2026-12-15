import { createFileRoute } from "@tanstack/react-router";
import { BookOpen, History, Play, Settings, SlidersHorizontal, Users } from "lucide-react";
import { Brand } from "../components/brand";
import { BackLink, GameLink } from "../components/game-ui";
import { SessionProvider, useSession } from "../lib/session-store";

export const Route = createFileRoute("/campaigns/$id")({
  head: () => ({ meta: [
    { title: "Campanha — Bebox RPG" }, { name: "description", content: "O universo e os caminhos desta campanha." },
    { property: "og:title", content: "Campanha — Bebox RPG" }, { property: "og:description", content: "A aventura continua." },
    { property: "og:type", content: "website" }, { name: "twitter:card", content: "summary_large_image" },
  ] }),
  component: () => <SessionProvider><CampaignHome /></SessionProvider>,
});

function CampaignHome() {
  const { id } = Route.useParams();
  const { state } = useSession();
  const campaign = state.campaigns.find((entry) => entry.id === id) ?? state.campaigns[0];
  if (!campaign) return null;
  const scene = state.scenes.find((entry) => entry.id === state.currentSceneId);

  return (
    <main className="campaign-hero">
      <img src={campaign.cover} alt={`Arte principal de ${campaign.name}`} fetchPriority="high" />
      <div className="campaign-hero-shade" />
      <header className="absolute inset-x-0 top-0 flex items-center justify-between p-5"><Brand compact /><BackLink to="/campaigns" label="Todas as campanhas" /></header>
      <div className="campaign-hero-content">
        <span className="eyebrow">{campaign.system}</span>
        <h1>{campaign.name}</h1>
        <p>{campaign.description}</p>
        <span className="demo-chip"><BookOpen /> Sessão {state.sessionNumber} · {scene?.name ?? campaign.location}</span>
        <nav className="campaign-menu" aria-label="Menu da campanha">
          <GameLink to="/session/$id/master" params={{ id: state.sessionId }} variant="primary" size="lg"><Play />Continuar aventura</GameLink>
          <GameLink to="/campaigns/$id/configure" params={{ id: campaign.id }} size="lg"><SlidersHorizontal />Configurar campanha</GameLink>
          <GameLink to="/campaigns/$id/heroes" params={{ id: campaign.id }} size="lg"><Users />Heróis</GameLink>
          <GameLink to="/campaigns/$id/history" params={{ id: campaign.id }} size="lg"><History />Histórico de sessões</GameLink>
          <GameLink to="/settings" size="lg"><Settings />Configurações</GameLink>
        </nav>
      </div>
    </main>
  );
}
