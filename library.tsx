import { createFileRoute } from "@tanstack/react-router";
import { EmptyState, MenuShell } from "../components/game-ui";

export const Route = createFileRoute("/library")({
  head: () => ({ meta: [{ title: "Organizar — Bebox RPG" }, { name: "description", content: "Biblioteca global de recursos do Bebox RPG." }, { property: "og:title", content: "Organizar — Bebox RPG" }, { property: "og:description", content: "Biblioteca global de recursos." }, { property: "og:type", content: "website" }, { name: "twitter:card", content: "summary_large_image" }] }),
  component: LibraryPage,
});

function LibraryPage() {
  return <MenuShell title="Biblioteca de recursos" subtitle="Esta área está preparada na navegação, mas sua implementação foi interrompida por falta de créditos." back="/"><EmptyState title="Biblioteca ainda não disponível" description="Os dados e contratos iniciais estão prontos. A galeria e as ações de organização serão conectadas em uma próxima etapa." /></MenuShell>;
}
