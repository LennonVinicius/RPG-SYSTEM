import { createFileRoute } from "@tanstack/react-router";
import { BookOpen, ChevronRight, FolderOpen, Play, Plus, RotateCcw, Sparkles } from "lucide-react";
import { useState } from "react";
import { DeviceSetup } from "../components/device-setup";
import { GameButton, GameLink, MenuShell, Ornament } from "../components/game-ui";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "../components/ui/dialog";
import { SessionProvider, useSession } from "../lib/session-store";

export const Route = createFileRoute("/play")({
  head: () => ({ meta: [
    { title: "Jogar — Bebox RPG" }, { name: "description", content: "Continue uma sessão ou prepare uma nova aventura presencial." },
    { property: "og:title", content: "Jogar — Bebox RPG" }, { property: "og:description", content: "A aventura espera pelo grupo." },
    { property: "og:type", content: "website" }, { name: "twitter:card", content: "summary_large_image" },
  ] }),
  component: () => <SessionProvider><PlayMenu /></SessionProvider>,
});

function PlayMenu() {
  const { state, resetDemo } = useSession();
  const [setupOpen, setSetupOpen] = useState(false);
  const [loadOpen, setLoadOpen] = useState(false);
  const campaign = state.campaigns.find((entry) => entry.id === state.campaignId) ?? state.campaigns[0];
  const scene = state.scenes.find((entry) => entry.id === state.currentSceneId);

  return (
    <MenuShell title="A aventura espera" subtitle="Continue de onde o grupo parou ou abra espaço para uma nova história." back="/" {...(scene?.image ? { background: scene.image } : {})}>
      <div className="play-layout">
        <Ornament className="saved-session">
          {campaign && <>
            <img src={campaign.cover} alt={`Capa de ${campaign.name}`} />
            <div className="saved-session-body">
              <span className="eyebrow">Última sessão salva</span>
              <h2>{campaign.name}</h2>
              <p>Sessão {state.sessionNumber} · {scene?.name ?? campaign.location}<br />{campaign.lastSession}</p>
              <div className="mb-5"><span className="status-chip"><Sparkles /> Salvamento local disponível</span></div>
              <GameLink to="/session/$id/master" params={{ id: state.sessionId }} variant="primary" size="lg"><Play />Continuar sessão</GameLink>
            </div>
          </>}
        </Ornament>
        <div className="play-options">
          <GameLink to="/campaigns" className="play-option" variant="ghost"><BookOpen /><span><strong>Selecionar campanha</strong><small>Abra suas capas de aventuras</small></span><ChevronRight /></GameLink>
          <GameButton className="play-option" variant="ghost" onClick={() => { resetDemo(); setSetupOpen(true); }}><Plus /><span><strong>Iniciar nova sessão</strong><small>Prepare a mesa e os dispositivos</small></span><ChevronRight /></GameButton>
          <GameButton className="play-option" variant="ghost" onClick={() => setLoadOpen(true)}><FolderOpen /><span><strong>Carregar sessão salva</strong><small>Consulte o ponto de recuperação local</small></span><ChevronRight /></GameButton>
          <GameButton className="play-option" variant="ghost" onClick={() => { resetDemo(); setSetupOpen(true); }}><RotateCcw /><span><strong>Modo demonstração</strong><small>Recomece o fluxo fictício completo</small></span><ChevronRight /></GameButton>
        </div>
      </div>
      <Dialog open={setupOpen} onOpenChange={setSetupOpen}>
        <DialogContent className="max-w-4xl">
          <DialogHeader><DialogTitle>Prepare sua mesa</DialogTitle><DialogDescription>Escolha as saídas disponíveis. Todos os dispositivos são opcionais; a sessão pode começar sem qualquer um deles.</DialogDescription></DialogHeader>
          <DeviceSetup />
        </DialogContent>
      </Dialog>
      <Dialog open={loadOpen} onOpenChange={setLoadOpen}>
        <DialogContent>
          <DialogHeader><DialogTitle>Ponto de recuperação local</DialogTitle><DialogDescription>O estado mais recente desta demonstração já é salvo automaticamente neste navegador.</DialogDescription></DialogHeader>
          <div className="ornament-panel p-4">
            <strong>{campaign?.name ?? "Campanha"}</strong>
            <p className="mb-1 mt-2 text-sm text-muted-foreground">Sessão {state.sessionNumber} · {scene?.name}</p>
            <p className="text-xs text-muted-foreground">Última alteração: {new Date(state.lastSaved).toLocaleString("pt-BR")}</p>
          </div>
          <div className="dialog-actions"><GameButton onClick={() => setLoadOpen(false)}>Fechar</GameButton><GameLink to="/session/$id/master" params={{ id: state.sessionId }} variant="primary">Carregar e continuar</GameLink></div>
        </DialogContent>
      </Dialog>
    </MenuShell>
  );
}
