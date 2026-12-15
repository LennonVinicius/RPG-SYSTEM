import { createFileRoute } from "@tanstack/react-router";
import { Brand } from "../components/brand";
import { EmptyState, GameLink } from "../components/game-ui";

export const Route = createFileRoute("/session/$id_/master")({
  head: () => ({ meta: [{ title: "Central do mestre — Bebox RPG" }, { name: "description", content: "Central privada de condução da sessão." }, { property: "og:title", content: "Central do mestre — Bebox RPG" }, { property: "og:description", content: "Central privada de condução da sessão." }, { property: "og:type", content: "website" }, { name: "twitter:card", content: "summary_large_image" }] }),
  component: MasterPending,
});

function MasterPending() {
  return <main className="menu-screen"><header className="menu-topbar"><Brand compact /></header><EmptyState title="Central do mestre ainda não disponível" description="O estado, as regras fictícias e os contratos públicos foram preparados, mas a interface da sessão ficou pendente porque os créditos do workspace acabaram." action={<GameLink to="/play" variant="primary">Voltar ao menu Jogar</GameLink>} /></main>;
}
