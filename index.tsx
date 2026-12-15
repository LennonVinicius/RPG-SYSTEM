import { createFileRoute } from "@tanstack/react-router";
import { DoorOpen, FolderOpen, Play, Settings, Sparkles, Swords } from "lucide-react";
import { useState } from "react";
import { art } from "../assets/art";
import { Brand } from "../components/brand";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "../components/ui/dialog";
import { GameButton, GameLink } from "../components/game-ui";
import { SessionProvider, useSession } from "../lib/session-store";

export const Route = createFileRoute("/")({
  head: () => ({ meta: [
    { title: "Bebox RPG — Sua mesa, outro mundo" },
    { name: "description", content: "Central cinematográfica para aventuras presenciais de RPG." },
    { property: "og:title", content: "Bebox RPG" },
    { property: "og:description", content: "Histórias ganham mesa." },
    { property: "og:type", content: "website" },
    { name: "twitter:card", content: "summary_large_image" },
  ] }),
  component: () => <SessionProvider><MainMenu /></SessionProvider>,
});

function MainMenu() {
  const { state, resetDemo } = useSession();
  const [exitOpen, setExitOpen] = useState(false);
  const campaign = state.campaigns.find((entry) => entry.id === state.campaignId) ?? state.campaigns[0];

  return (
    <main className="main-menu">
      <img className="main-menu-bg" src={art.menu} alt="Taverna luminosa em um vale de florestas e cristais" fetchPriority="high" />
      <div className="main-menu-shade" />
      <div className="main-menu-content">
        <Brand linked={false} />
        <p className="main-menu-kicker">Sua mesa. <em>Outro mundo.</em><br />Toda escolha cabe na história.</p>
        <nav className="main-menu-options" aria-label="Menu principal do jogo">
          <GameLink to="/play" variant="ghost" className="main-menu-option featured"><Play />Jogar</GameLink>
          <GameLink to="/library" variant="ghost" className="main-menu-option"><FolderOpen />Organizar</GameLink>
          <GameLink to="/campaigns" variant="ghost" className="main-menu-option"><Swords />Campanhas</GameLink>
          <GameLink to="/settings" variant="ghost" className="main-menu-option"><Settings />Configurações</GameLink>
          <GameButton variant="ghost" className="main-menu-option" onClick={() => setExitOpen(true)}><DoorOpen />Encerrar sessão</GameButton>
        </nav>
      </div>
      <footer className="main-menu-footer">
        <span className="demo-chip"><Sparkles /> Modo demonstração · progresso salvo neste navegador</span>
        {campaign && (
          <GameLink to="/session/$id/master" params={{ id: "demo" }} className="continue-whisper" variant="ghost">
            <img src={campaign.cover} alt="" />
            <span><span>Continuar · Sessão {state.sessionNumber}</span><strong>{campaign.name}</strong><span>{campaign.location}</span></span>
          </GameLink>
        )}
      </footer>
      <Dialog open={exitOpen} onOpenChange={setExitOpen}>
        <DialogContent>
          <DialogHeader><DialogTitle>Encerrar a sessão atual?</DialogTitle><DialogDescription>O progresso local está salvo. Você também pode restaurar a demonstração ao ponto inicial.</DialogDescription></DialogHeader>
          <DialogFooter>
            <GameButton onClick={() => setExitOpen(false)}>Voltar ao menu</GameButton>
            <GameButton variant="danger" onClick={() => { resetDemo(); setExitOpen(false); }}>Encerrar e restaurar demonstração</GameButton>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </main>
  );
}
