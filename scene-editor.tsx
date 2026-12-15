import { Eye, Monitor, Projector, Save } from "lucide-react";
import { useEffect, useState, type CSSProperties } from "react";
import { toast } from "sonner";
import { art } from "../assets/art";
import type { Scene } from "../lib/game-types";
import { useSession } from "../lib/session-store";
import { Field, GameButton, InlineNotice } from "./game-ui";

export function SceneEditor({ scene }: { scene: Scene }) {
  const { updateScene, setScene, present } = useSession();
  const [draft, setDraft] = useState(scene);
  const [preview, setPreview] = useState<"tv" | "map">("tv");
  useEffect(() => setDraft(scene), [scene]);
  const patch = (value: Partial<Scene>) => setDraft((current) => ({ ...current, ...value }));
  return (
    <div>
      <div className="scene-editor-grid">
        <div className="form-stack">
          <Field label="Nome da cena"><input value={draft.name} onChange={(event) => patch({ name: event.target.value })} /></Field>
          <div className="field-grid"><Field label="Região"><input value={draft.region} onChange={(event) => patch({ region: event.target.value })} /></Field><Field label="Período do dia"><input value={draft.period} onChange={(event) => patch({ period: event.target.value })} /></Field></div>
          <Field label="Descrição pública"><textarea value={draft.publicDescription} onChange={(event) => patch({ publicDescription: event.target.value })} /></Field>
          <Field label="Descrição privada do mestre"><textarea value={draft.privateDescription} onChange={(event) => patch({ privateDescription: event.target.value })} /></Field>
          <div className="field-grid"><Field label="Clima"><input value={draft.weather} onChange={(event) => patch({ weather: event.target.value })} /></Field><Field label="Perfil de iluminação"><select value={draft.lightProfile} onChange={(event) => patch({ lightProfile: event.target.value })}>{["Taverna", "Floresta", "Caverna", "Magia", "Combate", "Descanso", "Mistério", "Vitória"].map((name) => <option key={name}>{name}</option>)}</select></Field></div>
        </div>
        <div>
          <figure className="scene-preview"><img src={preview === "tv" ? draft.image : draft.map} alt={preview === "tv" ? `Prévia de ${draft.name}` : `Mapa de ${draft.name}`} /><figcaption>{draft.name} · {preview === "tv" ? "Cenário da TV" : "Mapa do projetor"}</figcaption></figure>
          <div className="mt-2 flex gap-2"><GameButton size="sm" variant={preview === "tv" ? "primary" : "secondary"} onClick={() => setPreview("tv")}><Monitor />Cenário</GameButton><GameButton size="sm" variant={preview === "map" ? "primary" : "secondary"} onClick={() => setPreview("map")}><Projector />Mapa</GameButton></div>
        </div>
      </div>
      <div className="field-grid mt-4">
        <Field label="Ilustração da TV"><select value={draft.image} onChange={(event) => patch({ image: event.target.value })}><option value={art.tavern}>Taverna</option><option value={art.forest}>Floresta</option><option value={art.ruins}>Ruínas</option><option value={art.menu}>Vale</option></select></Field>
        <Field label="Mapa do projetor"><select value={draft.map} onChange={(event) => patch({ map: event.target.value })}><option value={art.mapTavern}>Taverna — vista de cima</option><option value={art.mapForest}>Floresta — vista de cima</option></select></Field>
        <Field label="Música principal"><input value={draft.music} onChange={(event) => patch({ music: event.target.value })} /></Field>
        <Field label="Sons ambientes"><input value={draft.ambience.join(", ")} onChange={(event) => patch({ ambience: event.target.value.split(",").map((value) => value.trim()).filter(Boolean) })} /></Field>
        <Field label="Escala do mapa"><input type="number" min="0.5" max="2" step="0.05" value={draft.scale} onChange={(event) => patch({ scale: Number(event.target.value) })} /></Field>
        <Field label="Orientação"><select value={draft.mapOrientation} onChange={(event) => patch({ mapOrientation: Number(event.target.value) })}>{[0,90,180,270].map((angle) => <option value={angle} key={angle}>{angle}°</option>)}</select></Field>
      </div>
      <div className="setting-row"><div><h3>Grade opcional</h3><p>Controla a configuração inicial desta cena.</p></div><button aria-label="Alternar grade da cena" className={`toggle ${draft.grid ? "on" : ""}`} onClick={() => patch({ grid: !draft.grid })} /></div>
      <InlineNotice tone="private">Descrições privadas nunca fazem parte do conteúdo enviado à TV ou ao projetor. Uma cena pode ser salva mesmo sem áudio, personagens ou encontro.</InlineNotice>
      <div className="dialog-actions">
        <GameButton onClick={() => { updateScene(scene.id, draft); toast("Cena salva sem publicar."); }}><Save />Salvar alterações</GameButton>
        <GameButton variant="secondary" onClick={() => { updateScene(scene.id, draft); present("scene", draft.name); toast("Prévia da TV atualizada."); }}><Eye />Visualizar na TV</GameButton>
        <GameButton variant="primary" style={{ "--scene-accent": draft.lightProfile } as CSSProperties} onClick={() => { updateScene(scene.id, draft); setScene(scene.id); toast("Cena publicada nas duas saídas."); }}><Projector />Publicar cena</GameButton>
      </div>
    </div>
  );
}
