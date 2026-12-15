import { useEffect, useState } from "react";
import type { Campaign } from "../lib/game-types";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "./ui/dialog";
import { Field, GameButton } from "./game-ui";

export function CampaignDialog({ open, onOpenChange, campaign, onSubmit }: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  campaign?: Campaign;
  onSubmit: (input: Pick<Campaign, "name" | "description" | "system">) => void;
}) {
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [system, setSystem] = useState("Hora de Aventura RPG · regras configuráveis");
  useEffect(() => {
    if (open) {
      setName(campaign?.name ?? "");
      setDescription(campaign?.description ?? "");
      setSystem(campaign?.system ?? "Hora de Aventura RPG · regras configuráveis");
    }
  }, [campaign, open]);
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent>
        <DialogHeader><DialogTitle>{campaign ? "Editar campanha" : "Criar uma nova campanha"}</DialogTitle><DialogDescription>Defina a identidade da aventura. Campos de regras permanecem configuráveis.</DialogDescription></DialogHeader>
        <form className="form-stack" onSubmit={(event) => { event.preventDefault(); if (!name.trim()) return; onSubmit({ name: name.trim(), description: description.trim() || "Uma nova aventura esperando pelo grupo.", system }); }}>
          <Field label="Nome da campanha"><input value={name} onChange={(event) => setName(event.target.value)} placeholder="Ex.: As ilhas do céu invertido" autoFocus /></Field>
          <Field label="Descrição breve"><textarea value={description} onChange={(event) => setDescription(event.target.value)} placeholder="Que atmosfera esta aventura terá?" /></Field>
          <Field label="Sistema de regras" hint="Nenhuma mecânica oficial é calculada automaticamente nesta demonstração."><input value={system} onChange={(event) => setSystem(event.target.value)} /></Field>
          <div className="dialog-actions"><GameButton type="button" onClick={() => onOpenChange(false)}>Cancelar</GameButton><GameButton type="submit" variant="primary">{campaign ? "Salvar alterações" : "Criar campanha"}</GameButton></div>
        </form>
      </DialogContent>
    </Dialog>
  );
}
