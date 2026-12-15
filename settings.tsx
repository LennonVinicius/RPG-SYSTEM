import { createFileRoute } from "@tanstack/react-router";
import { EmptyState, MenuShell } from "../components/game-ui";

export const Route = createFileRoute("/settings")({
  head: () => ({ meta: [{ title: "Configurações — Bebox RPG" }, { name: "description", content: "Preferências da mesa e dos dispositivos." }, { property: "og:title", content: "Configurações — Bebox RPG" }, { property: "og:description", content: "Preferências da mesa e dos dispositivos." }, { property: "og:type", content: "website" }, { name: "twitter:card", content: "summary_large_image" }] }),
  component: SettingsPage,
});

function SettingsPage() {
  return <MenuShell title="Configurações" subtitle="As preferências centrais já fazem parte do estado local; esta tela de edição ficou pendente por falta de créditos." back="/"><EmptyState title="Configurações ainda não disponíveis" description="A preparação rápida de dispositivos continua acessível pelo menu Jogar." /></MenuShell>;
}
