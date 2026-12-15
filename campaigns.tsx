import { createFileRoute, Link } from "@tanstack/react-router";
import { Archive, Copy, Download, MoreVertical, Plus, Trash2, Upload } from "lucide-react";
import { useRef, useState } from "react";
import { toast } from "sonner";
import { CampaignDialog } from "../components/campaign-dialog";
import { GameButton, MenuShell } from "../components/game-ui";
import { DropdownMenu, DropdownMenuContent, DropdownMenuItem, DropdownMenuSeparator, DropdownMenuTrigger } from "../components/ui/dropdown-menu";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "../components/ui/dialog";
import type { Campaign } from "../lib/game-types";
import { SessionProvider, useSession } from "../lib/session-store";

export const Route = createFileRoute("/campaigns")({
  head: () => ({ meta: [
    { title: "Campanhas — Bebox RPG" }, { name: "description", content: "Suas aventuras apresentadas como grandes capas de RPG." },
    { property: "og:title", content: "Campanhas — Bebox RPG" }, { property: "og:description", content: "Escolha a próxima história." },
    { property: "og:type", content: "website" }, { name: "twitter:card", content: "summary_large_image" },
  ] }),
  component: () => <SessionProvider><CampaignsMenu /></SessionProvider>,
});

function CampaignsMenu() {
  const { state, createCampaign, updateCampaign, duplicateCampaign, deleteCampaign } = useSession();
  const [dialogOpen, setDialogOpen] = useState(false);
  const [editing, setEditing] = useState<Campaign | null>(null);
  const [deleting, setDeleting] = useState<Campaign | null>(null);
  const importRef = useRef<HTMLInputElement>(null);

  const exportCampaign = (campaign: Campaign) => {
    const url = URL.createObjectURL(new Blob([JSON.stringify(campaign, null, 2)], { type: "application/json" }));
    const anchor = document.createElement("a");
    anchor.href = url;
    anchor.download = `${campaign.name.toLowerCase().replaceAll(" ", "-")}.json`;
    anchor.click();
    URL.revokeObjectURL(url);
    toast("Capa e informações da campanha exportadas.");
  };

  const importCampaign = async (file: File) => {
    try {
      const parsed = JSON.parse(await file.text()) as Partial<Campaign>;
      if (!parsed.name || !parsed.description || !parsed.system) throw new Error("invalid");
      createCampaign({ name: parsed.name, description: parsed.description, system: parsed.system });
      toast("Campanha importada para a biblioteca local.");
    } catch {
      toast.error("Não foi possível importar. Use um arquivo exportado pelo Bebox.");
    }
  };

  return (
    <MenuShell title="Suas campanhas" subtitle="Cada capa guarda um mundo, seus heróis e todas as histórias já vividas." back="/">
      <div className="campaign-toolbar">
        <span className="demo-chip">{state.campaigns.length} {state.campaigns.length === 1 ? "aventura" : "aventuras"} na estante</span>
        <div className="flex gap-2">
          <input ref={importRef} className="sr-only" type="file" accept="application/json" onChange={(event) => { const file = event.target.files?.[0]; if (file) void importCampaign(file); event.target.value = ""; }} />
          <GameButton size="sm" onClick={() => importRef.current?.click()}><Upload />Importar</GameButton>
          <GameButton size="sm" variant="primary" onClick={() => { setEditing(null); setDialogOpen(true); }}><Plus />Nova campanha</GameButton>
        </div>
      </div>
      <div className="campaign-grid">
        {state.campaigns.map((campaign) => (
          <article className="campaign-cover" key={campaign.id}>
            <Link to="/campaigns/$id" params={{ id: campaign.id }} aria-label={`Abrir ${campaign.name}`}>
              <img src={campaign.cover} alt={`Arte da campanha ${campaign.name}`} />
              <div className="campaign-cover-shade" />
              <div className="campaign-cover-content">
                <span className="eyebrow">{campaign.status === "archived" ? "Arquivada" : campaign.status === "active" ? "Em andamento" : "Preparação"}</span>
                <h2>{campaign.name}</h2>
                <p>{campaign.description}</p>
                <div className="campaign-meta"><span>{campaign.system}</span><span>·</span><span>{campaign.lastSession}</span></div>
              </div>
            </Link>
            <div className="campaign-actions">
              <DropdownMenu>
                <DropdownMenuTrigger asChild><GameButton size="icon" variant="ghost" aria-label={`Ações de ${campaign.name}`}><MoreVertical /></GameButton></DropdownMenuTrigger>
                <DropdownMenuContent align="end">
                  <DropdownMenuItem onSelect={() => { setEditing(campaign); setDialogOpen(true); }}>Editar informações</DropdownMenuItem>
                  <DropdownMenuItem onSelect={() => { duplicateCampaign(campaign.id); toast("Campanha duplicada."); }}><Copy />Duplicar</DropdownMenuItem>
                  <DropdownMenuItem onSelect={() => { updateCampaign(campaign.id, { status: campaign.status === "archived" ? "paused" : "archived" }); toast(campaign.status === "archived" ? "Campanha desarquivada." : "Campanha arquivada."); }}><Archive />{campaign.status === "archived" ? "Desarquivar" : "Arquivar"}</DropdownMenuItem>
                  <DropdownMenuItem onSelect={() => exportCampaign(campaign)}><Download />Exportar</DropdownMenuItem>
                  <DropdownMenuSeparator />
                  <DropdownMenuItem className="text-destructive" onSelect={() => setDeleting(campaign)}><Trash2 />Excluir</DropdownMenuItem>
                </DropdownMenuContent>
              </DropdownMenu>
            </div>
          </article>
        ))}
        <button className="campaign-create" onClick={() => { setEditing(null); setDialogOpen(true); }}>
          <span><Plus /><strong>Criar nova campanha</strong><small>Abra a capa de um mundo ainda não contado</small></span>
        </button>
      </div>
      <CampaignDialog open={dialogOpen} onOpenChange={setDialogOpen} {...(editing ? { campaign: editing } : {})} onSubmit={(input) => {
        if (editing) { updateCampaign(editing.id, input); toast("Campanha atualizada."); }
        else { createCampaign(input); toast("Nova campanha criada."); }
        setDialogOpen(false);
      }} />
      <Dialog open={Boolean(deleting)} onOpenChange={(open) => { if (!open) setDeleting(null); }}>
        <DialogContent>
          <DialogHeader><DialogTitle>Excluir “{deleting?.name}”?</DialogTitle><DialogDescription>A capa será removida desta demonstração local. Exporte antes se quiser guardar suas informações.</DialogDescription></DialogHeader>
          <DialogFooter><GameButton onClick={() => setDeleting(null)}>Cancelar</GameButton><GameButton variant="danger" onClick={() => { if (deleting) deleteCampaign(deleting.id); setDeleting(null); toast("Campanha excluída da demonstração."); }}>Excluir campanha</GameButton></DialogFooter>
        </DialogContent>
      </Dialog>
    </MenuShell>
  );
}
