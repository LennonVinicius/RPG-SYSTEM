import { Minus, Plus, Package, Sword, Shield, WandSparkles, Gem, Backpack } from "lucide-react";
import { useState } from "react";
import type { Hero, InventoryItem } from "../lib/game-types";
import { useSession } from "../lib/session-store";
import { cn } from "../lib/utils";
import { AdventurerSilhouette } from "./brand";
import { DetailRow, EmptyState, Field, GameButton, Meter } from "./game-ui";

const tabs = ["Visão geral", "História", "Personalidade", "Atributos", "Saúde e recursos", "Proezas", "Magias", "Equipamentos", "Inventário", "Armas", "Condições", "Transformações", "Evolução", "Relacionamentos", "Histórico", "Anotações"];

function ItemIcon({ item }: { item: InventoryItem }) {
  if (item.image) return <img src={item.image} alt="" />;
  const Icon = item.category === "weapon" ? Sword : item.category === "armor" ? Shield : item.category === "artifact" ? Gem : item.category === "consumable" ? Backpack : Package;
  return <Icon />;
}

export function InventoryPanel({ hero, items }: { hero: Hero; items: InventoryItem[] }) {
  const { toggleEquip } = useSession();
  if (items.length === 0) return <EmptyState title="Nenhum objeto nesta seção" description="Adicione um item pelo inventário ou durante a sessão." />;
  return (
    <div className="inventory-grid">
      {items.map((item) => (
        <article key={item.id} className={cn("inventory-item", item.equipped && "equipped")}>
          <span className="item-quantity">×{item.quantity}</span>
          <div className="inventory-item-icon"><ItemIcon item={item} /></div>
          <h4 title={item.name}>{item.name}</h4>
          <p>{item.description}</p>
          <GameButton size="sm" variant={item.equipped ? "primary" : "ghost"} onClick={() => toggleEquip(hero.id, item.id)}>{item.equipped ? "Desequipar" : "Equipar"}</GameButton>
        </article>
      ))}
    </div>
  );
}

export function HeroSheet({ hero }: { hero: Hero }) {
  const { state, updateHero, addItemToHero } = useSession();
  const [tab, setTab] = useState("Visão geral");
  const [itemToAdd, setItemToAdd] = useState(state.shopStock[0]?.id ?? "");
  const abilities = tab === "Magias" ? hero.spells : hero.abilities;

  return (
    <section className="hero-sheet ornament-panel" aria-label={`Ficha de ${hero.name}`}>
      <header className="hero-sheet-heading">
        {hero.image ? <img src={hero.image} alt={`Retrato de ${hero.name}`} /> : <AdventurerSilhouette className="w-16" />}
        <div><span className="eyebrow">Nível fictício {hero.level}</span><h2>{hero.name}</h2><p>{hero.title}</p></div>
      </header>
      <div className="hero-sheet-tabs" role="tablist" aria-label="Seções da ficha">
        {tabs.map((label) => <button key={label} role="tab" aria-selected={tab === label} className={tab === label ? "active" : ""} onClick={() => setTab(label)}>{label}</button>)}
      </div>
      <div className="hero-sheet-body" role="tabpanel">
        {tab === "Visão geral" && <>
          <p className="mb-4 text-sm text-muted-foreground">{hero.biography}</p>
          <Meter value={hero.hp} max={hero.maxHp} label="Saúde" /><div className="h-3" /><Meter value={hero.focus} max={hero.maxFocus} label="Foco" tone="focus" /><div className="h-3" /><Meter value={hero.experience % 100} max={100} label="Experiência fictícia" tone="xp" />
          <DetailRow label="Estado" value={hero.status} /><DetailRow label="Moedas" value={hero.coins} /><DetailRow label="Condições" value={hero.conditions.join(", ") || "Nenhuma"} />
        </>}
        {tab === "História" && <><h3>Sua história</h3><p className="text-sm leading-6 text-muted-foreground">{hero.biography}</p><p className="mt-4 text-xs text-muted-foreground">Conteúdo demonstrativo; a campanha real pode usar uma história completamente diferente.</p></>}
        {tab === "Personalidade" && <><h3>Como interpreta</h3><p className="text-sm leading-6 text-muted-foreground">{hero.personality}</p></>}
        {tab === "Atributos" && <>
          <p className="mb-3 text-xs text-muted-foreground">Campos configuráveis de demonstração, sem cálculo oficial de regras.</p>
          <div className="attribute-grid">{Object.entries(hero.attributes).map(([name, value]) => <div className="attribute-rune" key={name}><strong>{value}</strong><span>{name}</span><div className="stepper mt-2"><button aria-label={`Diminuir ${name}`} onClick={() => updateHero(hero.id, { attributes: { ...hero.attributes, [name]: Math.max(0, value - 1) } })}><Minus /></button><button aria-label={`Aumentar ${name}`} onClick={() => updateHero(hero.id, { attributes: { ...hero.attributes, [name]: value + 1 } })}><Plus /></button></div></div>)}</div>
        </>}
        {tab === "Saúde e recursos" && <div className="form-stack">
          {([{ key: "hp", maxKey: "maxHp", label: "Saúde", tone: "health" }, { key: "focus", maxKey: "maxFocus", label: "Foco", tone: "focus" }] as const).map((resource) => <div key={resource.key}><Meter value={hero[resource.key]} max={hero[resource.maxKey]} label={resource.label} tone={resource.tone} /><div className="stepper mt-2"><button aria-label={`Diminuir ${resource.label}`} onClick={() => updateHero(hero.id, { [resource.key]: Math.max(0, hero[resource.key] - 1) })}><Minus /></button><button aria-label={`Aumentar ${resource.label}`} onClick={() => updateHero(hero.id, { [resource.key]: Math.min(hero[resource.maxKey], hero[resource.key] + 1) })}><Plus /></button></div></div>)}
          <Field label="Moedas fictícias"><input type="number" min="0" value={hero.coins} onChange={(event) => updateHero(hero.id, { coins: Math.max(0, Number(event.target.value)) })} /></Field>
        </div>}
        {(tab === "Proezas" || tab === "Magias") && <div className="ability-list">{abilities.length ? abilities.map((ability) => <article className="ability-item" key={ability.id}><h4>{ability.name}</h4><p>{ability.description}</p>{ability.cost && <small className="text-accent">{ability.cost} · valor fictício</small>}</article>) : <EmptyState title="Nenhuma magia cadastrada" description="As magias personalizadas aparecem aqui sem impor um sistema de regras." />}</div>}
        {(tab === "Equipamentos" || tab === "Inventário" || tab === "Armas") && <>
          <InventoryPanel hero={hero} items={hero.inventory.filter((item) => tab === "Armas" ? item.category === "weapon" : tab === "Equipamentos" ? item.equipped || ["armor", "equipment"].includes(item.category) : true)} />
          {tab === "Inventário" && <div className="mt-4 flex gap-2"><select className="master-input" value={itemToAdd} onChange={(event) => setItemToAdd(event.target.value)} aria-label="Item para adicionar">{state.shopStock.map((item) => <option value={item.id} key={item.id}>{item.name}</option>)}</select><GameButton size="sm" onClick={() => { addItemToHero(hero.id, itemToAdd); }}><Plus />Adicionar</GameButton></div>}
        </>}
        {tab === "Condições" && <Field label="Condições separadas por vírgula" hint="Estados narrativos configuráveis, sem efeitos automáticos."><input key={hero.conditions.join(",")} defaultValue={hero.conditions.join(", ")} onBlur={(event) => updateHero(hero.id, { conditions: event.target.value.split(",").map((value) => value.trim()).filter(Boolean) })} /></Field>}
        {tab === "Transformações" && <><EmptyState title="Nenhuma transformação ativa" description="Registre uma transformação personalizada como condição temporária." /><GameButton onClick={() => updateHero(hero.id, { conditions: [...hero.conditions, "Transformação personalizada"] })}><WandSparkles />Adicionar transformação fictícia</GameButton></>}
        {tab === "Evolução" && <div className="form-stack"><Meter value={hero.experience % 100} max={100} label="Progresso fictício" tone="xp" /><Field label="Nível"><input type="number" min="1" value={hero.level} onChange={(event) => updateHero(hero.id, { level: Math.max(1, Number(event.target.value)) })} /></Field><Field label="Experiência total"><input type="number" min="0" value={hero.experience} onChange={(event) => updateHero(hero.id, { experience: Math.max(0, Number(event.target.value)) })} /></Field></div>}
        {tab === "Relacionamentos" && <div className="ability-list">{hero.relationships.map((relationship) => <div className="ability-item" key={relationship}>{relationship}</div>)}</div>}
        {tab === "Histórico" && <div className="ability-list"><article className="ability-item"><h4>Sessão 3 · A chegada à taverna</h4><p>{hero.name} está presente na sessão atual da demonstração.</p></article><article className="ability-item"><h4>Sessão 2 · Pegadas na estrada</h4><p>Registro fictício para apresentar o histórico pessoal.</p></article></div>}
        {tab === "Anotações" && <Field label="Anotações privadas"><textarea key={hero.notes} defaultValue={hero.notes} placeholder="Escreva lembretes e ideias para o personagem..." onBlur={(event) => updateHero(hero.id, { notes: event.target.value })} /></Field>}
      </div>
    </section>
  );
}
