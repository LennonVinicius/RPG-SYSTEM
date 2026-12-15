import { createFileRoute } from "@tanstack/react-router";
import { BookOpen, Clock, MapPin, Play, Users } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";
import { art } from "../assets/art";
import { Field, GameButton, GameLink, MenuShell, Ornament } from "../components/game-ui";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "../components/ui/dialog";
import type { SessionChapter } from "../lib/game-types";
import { SessionProvider, useSession } from "../lib/session-store";

export const Route = createFileRoute("/campaigns/$id_/history")({
  head: () => ({ meta: [
    { title: "Histórico de sessões — Bebox RPG" }, { name: "description", content: "Capítulos, acontecimentos e pontos de recuperação da campanha." },
    { property: "og:title", content: "Histórico — Bebox RPG" }, { property: "og:description", content: "Cada sessão é um capítulo." },
    { property: "og:type", content: "website" }, { name: "twitter:card", content: "summary_large_image" },
  ] }),
  component: () => <SessionProvider><HistoryPage /></SessionProvider>,
});

function HistoryPage() {
  const { id } = Route.useParams();
  const { state, update } = useSession();
  const [selected, setSelected] = useState<SessionChapter | null>(null);
  const [editing, setEditing] = useState(false);
  const [draft, setDraft] = useState<SessionChapter | null>(null);
  const open = (chapter: SessionChapter, edit = false) => { setSelected(chapter); setDraft({ ...chapter }); setEditing(edit); };
  return (
    <MenuShell title="Capítulos da aventura" subtitle="Relembre o que aconteceu, consulte recompensas e retome o ponto de salvamento da sessão atual." back="/campaigns" background={art.forest}>
      <div className="history-list">
        {state.history.map((chapter) => <Ornament className="history-chapter" key={chapter.id}>
          <div className="chapter-number">{String(chapter.number).padStart(2,"0")}</div>
          <img src={chapter.cover} alt="" />
          <div className="chapter-body">
            <span className="eyebrow">{chapter.date} · {chapter.duration}</span>
            <h2>{chapter.title}</h2>
            <p>{chapter.summary}</p>
            <div className="chapter-tags"><span className="status-chip"><Users />{chapter.participants.length} heróis</span><span className="status-chip"><MapPin />{chapter.locations.join(" · ")}</span></div>
            <div className="flex flex-wrap gap-2"><GameButton size="sm" onClick={() => open(chapter)}><BookOpen />Abrir capítulo</GameButton><GameButton size="sm" variant="ghost" onClick={() => open(chapter,true)}>Editar</GameButton>{chapter.number === state.sessionNumber && <GameLink to="/session/$id/master" params={{ id: state.sessionId }} size="sm" variant="primary"><Play />Continuar sessão</GameLink>}</div>
          </div>
        </Ornament>)}
      </div>
      <Dialog open={Boolean(selected)} onOpenChange={(openState) => { if (!openState) setSelected(null); }}>
        <DialogContent className="max-w-2xl">
          <DialogHeader><DialogTitle>Capítulo {selected?.number}: {selected?.title}</DialogTitle><DialogDescription>{selected?.date} · {selected?.duration}</DialogDescription></DialogHeader>
          {selected && !editing && <div className="form-stack">
            <section><span className="eyebrow">Resumo público</span><p className="leading-6 text-muted-foreground">{selected.publicSummary}</p></section>
            <section><span className="eyebrow">Acontecimentos</span><ul className="text-sm leading-6 text-muted-foreground">{selected.highlights.map((item) => <li key={item}>◆ {item}</li>)}</ul></section>
            <section><span className="eyebrow">Recompensas</span><p className="text-sm text-muted-foreground">{selected.rewards.join(", ") || "Ainda não registradas"}</p></section>
            <section className="inline-notice notice-private"><span className="eyebrow">Anotações privadas</span><p className="m-0">{selected.privateNotes}</p></section>
            <div className="dialog-actions"><GameButton onClick={() => setEditing(true)}>Editar capítulo</GameButton></div>
          </div>}
          {draft && editing && <form className="form-stack" onSubmit={(event) => { event.preventDefault(); update((current) => ({ ...current, history: current.history.map((entry) => entry.id === draft.id ? draft : entry) })); setSelected(draft); setEditing(false); toast("Capítulo atualizado."); }}>
            <Field label="Título"><input value={draft.title} onChange={(event) => setDraft({ ...draft, title: event.target.value })} /></Field>
            <Field label="Resumo público"><textarea value={draft.publicSummary} onChange={(event) => setDraft({ ...draft, publicSummary: event.target.value })} /></Field>
            <Field label="Resumo do mestre"><textarea value={draft.summary} onChange={(event) => setDraft({ ...draft, summary: event.target.value })} /></Field>
            <Field label="Anotações privadas"><textarea value={draft.privateNotes} onChange={(event) => setDraft({ ...draft, privateNotes: event.target.value })} /></Field>
            <div className="dialog-actions"><GameButton type="button" onClick={() => setEditing(false)}>Cancelar</GameButton><GameButton type="submit" variant="primary">Salvar capítulo</GameButton></div>
          </form>}
        </DialogContent>
      </Dialog>
    </MenuShell>
  );
}
