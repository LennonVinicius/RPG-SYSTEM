import { createFileRoute } from "@tanstack/react-router";
import { EmptyState, MenuShell } from "../components/game-ui";

export const Route = createFileRoute("/campaigns/$id_/configure")({
  head: () => ({ meta: [{ title: "Configurar campanha — Bebox RPG" }, { name: "description", content: "Configuração de cenas e recursos da campanha." }, { property: "og:title", content: "Configurar campanha — Bebox RPG" }, { property: "og:description", content: "Configuração de cenas e recursos." }, { property: "og:type", content: "website" }, { name: "twitter:card", content: "summary_large_image" }] }),
  component: ConfigurePage,
});

function ConfigurePage() {
  return <MenuShell title="Configurar campanha" subtitle="O editor de cenas foi criado, mas ainda não foi integrado a esta página devido à interrupção por falta de créditos." back="/campaigns"><EmptyState title="Configuração ainda não disponível" description="Os heróis e o histórico já podem ser consultados pelos respectivos menus da campanha." /></MenuShell>;
}
