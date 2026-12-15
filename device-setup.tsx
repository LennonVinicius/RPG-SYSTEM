import { Monitor, Projector, Speaker, Lightbulb, Check, ExternalLink } from "lucide-react";
import { useState } from "react";
import { GameButton, GameLink, InlineNotice } from "./game-ui";
import { useSession } from "../lib/session-store";

export function DeviceSetup() {
  const { state, updateLighting } = useSession();
  const [devices, setDevices] = useState({ projector: true, tv: true, audio: true, lighting: false });
  const [testMessage, setTestMessage] = useState("");

  const testSound = () => {
    const AudioContextClass = window.AudioContext;
    const context = new AudioContextClass();
    const oscillator = context.createOscillator();
    const gain = context.createGain();
    oscillator.type = "sine";
    oscillator.frequency.setValueAtTime(392, context.currentTime);
    oscillator.frequency.exponentialRampToValueAtTime(523.25, context.currentTime + .35);
    gain.gain.setValueAtTime(.08, context.currentTime);
    gain.gain.exponentialRampToValueAtTime(.001, context.currentTime + .55);
    oscillator.connect(gain).connect(context.destination);
    oscillator.start();
    oscillator.stop(context.currentTime + .55);
    oscillator.addEventListener("ended", () => void context.close());
    setTestMessage("Um tom de teste foi solicitado à saída principal do navegador.");
  };

  return (
    <div>
      <InlineNotice>Esta preparação não afirma conexões reais. Os testes usam somente recursos do navegador e uma prévia visual de iluminação.</InlineNotice>
      <div className="device-grid">
        <section className="device-card">
          <header><h3><Monitor className="inline mr-2" />Notebook do mestre</h3><span className="status-chip"><Check /> Esta tela</span></header>
          <p>Central privada com mapas, personagens e todos os controles da sessão.</p>
          <span className="text-accent text-xs">Sempre disponível</span>
        </section>
        <section className="device-card">
          <header><h3><Projector className="inline mr-2" />Projetor</h3><button aria-label="Alternar projetor" className={`toggle ${devices.projector ? "on" : ""}`} onClick={() => setDevices((old) => ({ ...old, projector: !old.projector }))} /></header>
          <p>Abre a saída pública do mapa em outra janela. Você pode jogar com mapas impressos.</p>
          <GameButton size="sm" disabled={!devices.projector} onClick={() => { window.open("/session/demo/map", "_blank", "noopener"); setTestMessage("Janela pública do mapa solicitada."); }}><ExternalLink />Testar imagem</GameButton>
        </section>
        <section className="device-card">
          <header><h3><Monitor className="inline mr-2" />TV dos jogadores</h3><button aria-label="Alternar TV" className={`toggle ${devices.tv ? "on" : ""}`} onClick={() => setDevices((old) => ({ ...old, tv: !old.tv }))} /></header>
          <p>Exibe cenários, personagens e diálogos sem informações privadas.</p>
          <GameButton size="sm" disabled={!devices.tv} onClick={() => { window.open("/session/demo/presentation", "_blank", "noopener"); setTestMessage("Janela pública de apresentação solicitada."); }}><ExternalLink />Testar imagem</GameButton>
        </section>
        <section className="device-card">
          <header><h3><Speaker className="inline mr-2" />Áudio da mesa</h3><button aria-label="Alternar áudio" className={`toggle ${devices.audio ? "on" : ""}`} onClick={() => setDevices((old) => ({ ...old, audio: !old.audio }))} /></header>
          <p>{state.settings.audioOutput}. O navegador pode pedir uma interação antes de reproduzir.</p>
          <GameButton size="sm" disabled={!devices.audio} onClick={testSound}><Speaker />Testar tom</GameButton>
        </section>
        <section className="device-card">
          <header><h3><Lightbulb className="inline mr-2" />Iluminação LED</h3><button aria-label="Alternar iluminação" className={`toggle ${devices.lighting ? "on" : ""}`} onClick={() => setDevices((old) => ({ ...old, lighting: !old.lighting }))} /></header>
          <p>Nenhum controlador físico conectado. O teste altera apenas o perfil simulado.</p>
          <GameButton size="sm" disabled={!devices.lighting} onClick={() => { updateLighting({ profile: "Magia", color: "#9272BD" }); setTestMessage("Prévia visual alterada; nenhuma fita LED foi acionada."); }}><Lightbulb />Testar prévia</GameButton>
        </section>
      </div>
      {testMessage && <p className="mt-4 text-sm text-accent" role="status">{testMessage}</p>}
      <div className="dialog-actions">
        <GameLink to="/session/$id/master" params={{ id: "demo" }} variant="primary" size="lg">Entrar na sessão com os dispositivos disponíveis</GameLink>
      </div>
    </div>
  );
}
