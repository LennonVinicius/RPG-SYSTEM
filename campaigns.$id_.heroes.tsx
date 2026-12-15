import { createFileRoute } from "@tanstack/react-router";
import { Eye, EyeOff, Pencil, Plus } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";
import { AdventurerSilhouette } from "../components/brand";
import { GameButton, MenuShell } from "../components/game-ui";
import { HeroDialog } from "../components/hero-dialog";
import { HeroSheet } from "../components/hero-sheet";
import type { Hero } from "../lib/game-types";
import { SessionProvider, useSession } from "../lib/session-store";

export const Route = createFileRoute("/campaigns/$id_/heroes")({
  head: () => ({ meta: [
    { title: "Heróis — Bebox RPG" }, { name: "description", content: "Conheça os protagonistas e suas fichas configuráveis." },
    { property: "og:title", content: "Heróis — Bebox RPG" }, { property: "og:description", content: "Os protagonistas desta aventura." },
    { property: "og:type", content: "website" }, { name: "twitter:card", content: "summary_large_image" },
  ] }),
  component: () => <SessionProvider><HeroesPage /></SessionProvider>,
});

function HeroesPage() {
  const { id } = Route.useParams();
  const { state, addHero, updateHero } = useSession();
  const [selectedId, setSelectedId] = useState("luma");
  const [showHidden, setShowHidden] = useState(false);
  const [dialogOpen, setDialogOpen] = useState(false);
  const [editing, setEditing] = useState<Hero | null>(null);
  const visible = state.heroes.filter((hero) => showHidden || !hero.hidden);
  const selected = state.heroes.find((hero) => hero.id === selectedId) ?? visible[0] ?? state.heroes[0];

  return (
    <MenuShell title="Os heróis do vale" subtitle="Quatro viajantes, quatro maneiras de transformar uma história. Personagens inteiramente fictícios." back="/campaigns">
      <div className="heroes-layout">
        <div>
          <div className="hero-roster">
            {visible.map((hero) => <button className={`hero-card ${selected?.id === hero.id ? "selected" : ""}`} key={hero.id} onClick={() => setSelectedId(hero.id)}>
              {hero.image ? <img className="hero-card-art" src={hero.image} alt={`Ilustração de ${hero.name}`} /> : <AdventurerSilhouette className="hero-card-art" />}
              <div className="hero-card-copy"><h3>{hero.name}</h3><p>{hero.title}</p><span className="hero-card-status">{hero.hidden ? "Oculto" : hero.status}</span></div>
            </button>)}
          </div>
          <div className="hero-roster-actions">
            <GameButton variant="primary" onClick={() => { setEditing(null); setDialogOpen(true); }}><Plus />Adicionar herói</GameButton>
            {selected && <GameButton onClick={() => { setEditing(selected); setDialogOpen(true); }}><Pencil />Editar {selected.name}</GameButton>}
            {selected && <GameButton onClick={() => { updateHero(selected.id, { hidden: !selected.hidden }); if (!selected.hidden) setShowHidden(true); toast(selected.hidden ? `${selected.name} está visível novamente.` : `${selected.name} foi ocultado da seleção.`); }}>{selected.hidden ? <Eye /> : <EyeOff />}{selected.hidden ? "Mostrar" : "Ocultar"}</GameButton>}
            <GameButton variant="ghost" onClick={() => setShowHidden((old) => !old)}>{showHidden ? "Ocultar personagens escondidos" : "Mostrar personagens ocultos"}</GameButton>
          </div>
          <p className="mt-5 max-w-xl text-sm leading-6 text-muted-foreground">Selecione um personagem para consultar sua ficha. Recursos, inventário e anotações alterados aqui também aparecem durante a sessão.</p>
        </div>
        {selected && <HeroSheet hero={selected} />}
      </div>
      <HeroDialog open={dialogOpen} onOpenChange={setDialogOpen} {...(editing ? { hero: editing } : {})} onSubmit={(input) => {
        if (editing) { updateHero(editing.id, input); setSelectedId(editing.id); }
        else {
          const newId = crypto.randomUUID();
          const hero: Hero = { ...input, id: newId, hidden: false, level: 1, experience: 0, hp: 20, maxHp: 20, focus: 8, maxFocus: 8, coins: 20, attributes: { Corpo: 2, Agilidade: 2, Coração: 2, Intuição: 2 }, biography: "História ainda não escrita.", personality: "Personalidade aberta para o grupo construir.", notes: "", conditions: [], relationships: [], abilities: [], spells: [], inventory: [] };
          addHero(hero); setSelectedId(newId);
        }
        setDialogOpen(false); toast("Ficha salva localmente.");
      }} />
    </MenuShell>
  );
}
