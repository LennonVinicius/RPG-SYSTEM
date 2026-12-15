import { useEffect, useState } from "react";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "./ui/dialog";
import { Field, GameButton } from "./game-ui";
import type { Hero } from "../lib/game-types";

export function HeroDialog({ open, onOpenChange, hero, onSubmit }: { open: boolean; onOpenChange: (open: boolean) => void; hero?: Hero; onSubmit: (input: { name: string; title: string; status: string; image?: string }) => void }) {
  const [name, setName] = useState("");
  const [title, setTitle] = useState("");
  const [status, setStatus] = useState("Pronto para a aventura");
  const [image, setImage] = useState<string | undefined>();
  useEffect(() => {
    if (open) { setName(hero?.name ?? ""); setTitle(hero?.title ?? ""); setStatus(hero?.status ?? "Pronto para a aventura"); setImage(hero?.image); }
  }, [hero, open]);
  return <Dialog open={open} onOpenChange={onOpenChange}><DialogContent>
    <DialogHeader><DialogTitle>{hero ? `Editar ${hero.name}` : "Adicionar um herói"}</DialogTitle><DialogDescription>A arte é opcional. Sem ela, o Bebox usa uma silhueta ilustrada, nunca apenas iniciais.</DialogDescription></DialogHeader>
    <form className="form-stack" onSubmit={(event) => { event.preventDefault(); if (!name.trim()) return; onSubmit({ name: name.trim(), title: title.trim() || "Aventureiro", status, ...(image ? { image } : {}) }); }}>
      <Field label="Nome"><input value={name} onChange={(event) => setName(event.target.value)} autoFocus /></Field>
      <Field label="Título ou vocação"><input value={title} onChange={(event) => setTitle(event.target.value)} placeholder="Ex.: Cartógrafo de sonhos" /></Field>
      <Field label="Estado atual"><input value={status} onChange={(event) => setStatus(event.target.value)} /></Field>
      <Field label="Retrato ou corpo inteiro" hint="Arquivo local, até 1 MB."><input type="file" accept="image/*" onChange={(event) => { const file = event.target.files?.[0]; if (!file) return; if (file.size > 1024 * 1024) return; const reader = new FileReader(); reader.addEventListener("load", () => { if (typeof reader.result === "string") setImage(reader.result); }); reader.readAsDataURL(file); }} /></Field>
      <div className="dialog-actions"><GameButton type="button" onClick={() => onOpenChange(false)}>Cancelar</GameButton><GameButton type="submit" variant="primary">Salvar herói</GameButton></div>
    </form>
  </DialogContent></Dialog>;
}
