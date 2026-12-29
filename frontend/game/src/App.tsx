import {StageElements,ElementPanel,stageAssets,composition,type StageElement} from './StageElements'
import {revealRegion} from './UvttMap'
import {PORTRAIT_MAX_EDGE} from './mediaStandards'
import {mapScopes,mapScopeOf,supportsMap,supportsScene,type MapScope} from './game'
import {fitCamera,type Camera} from './MapCamera'
import {SceneDirectory} from './SceneHierarchy'
import {useOutputTransition,TransitionCurtain,transitionLabels} from './SceneTransition'
import {MixerFlyout} from './MixerPanel'
import {StageMedia,StageControls,visualProfile,type SceneTransition} from './SceneStage'
import {MapTools} from './MapTools'
import {clearFog,type FogBrush} from './MapFog'
import { createContext, useContext, useEffect, useRef, useState } from 'react'
import type { ReactNode } from 'react'
import { art, sceneArt, download, formatDate, genres, libraryGenres, newCampaign, newHero, parseCampaign, parseGame, presentationKey, uid, upsertResource, attributes } from './game'
import TacticalMap,{useTableLayout} from './TacticalMap'
import {characterLibrary,resolveCast,SceneCast,CastPanel,ScriptPanel} from './DirectorPanel'
import ImageCrop from './ImageCrop'
import CatalogEditor from './CatalogEditor'
import { useWorkbench } from './workbench'
import { useSceneAudio } from './sceneAudio'
import {workbenchRequest} from './workbench'
import type { Campaign, CastCue, Game, Hero, PublicPresentation, Resource, Session } from './game'

const icons: Record<string, ReactNode> = {
  menu: <path d="M4 6h16M4 12h16M4 18h16"/>,
  sword: <><path d="m5 19 4-4m-3-3 6 6m-4-4L18 4l3-1-1 4-10 9M3 21l3-3"/></>,
  book: <><path d="M12 6C9 3 5 4 3 5v14c3-1 6-1 9 1 3-2 6-2 9-1V5c-2-1-6-2-9 1v14M6 8l3 1m6 0 3-1"/></>,
  map: <><path d="m3 6 6-3 6 3 6-3v15l-6 3-6-3-6 3zM9 3v15m6-12v15"/></>,
  gear: <><path d="m9 3-1 3-3 1 1 3-2 2 2 2-1 3 3 1 1 3h6l1-3 3-1-1-3 2-2-2-2 1-3-3-1-1-3z"/><circle cx="12" cy="12" r="3"/></>,
  door: <><path d="M5 21h14M7 21V5l10-2v18m-3-9h.01"/></>,
  arrow: <path d="M4 12h15m-6-6 6 6-6 6"/>,
  back: <path d="M20 12H5m6-6-6 6 6 6"/>,
  cross: <path d="m6 6 12 12M18 6 6 18"/>,
  star: <path d="M12 2c1 7 3 9 10 10-7 1-9 3-10 10-1-7-3-9-10-10 7-1 9-3 10-10Z"/>,
  plus: <path d="M12 4v16M4 12h16"/>,
  pin: <><path d="M19 10c0 5-7 10-7 10S5 15 5 10a7 7 0 1 1 14 0Z"/><circle cx="12" cy="10" r="2"/></>,
  compass: <><circle cx="12" cy="12" r="9"/><path d="m15 9-2 4-4 2 2-4zM12 1v3m0 16v3M1 12h3m16 0h3"/></>,
  people: <><circle cx="9" cy="8" r="3"/><path d="M3 20v-2a6 6 0 0 1 12 0v2m2-15a3 3 0 0 1 0 6m1 3a5 5 0 0 1 3 4v2"/></>,
}
function Icon({ name, size = 20 }: { name: string; size?: number }) {
  return <svg aria-hidden="true" width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round">{icons[name] ?? icons.star}</svg>
}
function Crest({ size = 49 }: { size?: number }) {
  return <svg width={size} height={size} viewBox="0 0 70 70" fill="none" aria-hidden="true"><path d="m35 2 29 17v32L35 68 6 51V19Z" stroke="currentColor" strokeWidth="1.2"/><path d="m35 7 24 14v28L35 63 11 49V21Z" stroke="currentColor" opacity=".48"/><path d="m35 12 20 32-20 13-20-13 20-32Zm0 0-8 32 8 13 8-13-8-32ZM15 44h40" stroke="currentColor" strokeWidth="1.3"/><path d="M35 25c.6 6.4 2.6 8.4 9 9-6.4.6-8.4 2.6-9 9-.6-6.4-2.6-8.4-9-9 6.4-.6 8.4-2.6 9-9Z" fill="currentColor"/><path d="M6 33v4m58-4v4M33 2h4m-4 66h4" stroke="currentColor" strokeWidth="2"/></svg>
}
const appPath = (to: string) => '/game' + to
const navContext = createContext<(to: string) => void>(() => {})
function Link({ to, children, className = '', ...extra }: { to: string; children: ReactNode; className?: string; 'aria-label'?: string }) {
  const go = useContext(navContext)
  return <a href={appPath(to)} className={className} {...extra} onClick={e => { if (e.button === 0 && !e.metaKey && !e.ctrlKey && !e.shiftKey && !e.altKey) { e.preventDefault(); go(to) } }}>{children}</a>
}
const btn = 'inline-flex min-h-11 items-center justify-center gap-2 rounded-sm border border-gold/35 bg-ink px-4 py-2 text-sm font-medium text-parchment transition hover:border-gold hover:bg-[#273738]'
const primary = 'inline-flex min-h-11 items-center justify-center gap-2 rounded-sm border border-gold bg-gold px-5 py-2 text-sm font-semibold text-night transition hover:bg-[#f4d38b]'
const input = 'min-h-11 w-full rounded-sm border border-line bg-night px-3 py-2 text-parchment'
const panel = 'rounded-sm border border-line bg-ink/95 p-5 sm:p-6'
const eyebrow = 'text-sm font-semibold uppercase tracking-[.23em] text-gold'
const sceneBackground = (r?: Resource) => r?.background || (r ? sceneArt[r.id]?.background : undefined)
const sceneMap = (r?: Resource) => r?.map || (r ? sceneArt[r.id]?.map : undefined)

function Art({ src, className = '', alt = '' }: { src?: string; className?: string; alt?: string }) {
  const [failed, setFailed] = useState<string>()
  return src && failed !== src
    ? <img src={src} onError={() => setFailed(src)} alt={alt} className={className} />
    : <div className={`${className} grid place-items-center bg-[radial-gradient(ellipse_at_center,#263e43,#101e28_74%)] text-gold`} role={alt ? 'img' : undefined} aria-label={alt || undefined}><Crest size={72} /></div>
}
function Modal({ title, children, close, wide=false }: { title: string; children: ReactNode; close: () => void; wide?:boolean }) {
  const ref = useRef<HTMLDialogElement>(null)
  useEffect(() => { const dialog = ref.current; dialog?.showModal(); return () => dialog?.close() }, [])
  return <dialog ref={ref} aria-labelledby="modal-title" onCancel={e => { e.preventDefault(); close() }} className={`m-auto max-h-[90dvh] ${wide?'w-[min(94vw,54rem)]':'w-[min(92vw,36rem)]'} overflow-y-auto rounded-md border border-gold/50 bg-ink p-5 text-parchment shadow-2xl backdrop:bg-black/75 sm:p-7`}>
    <div className="mb-5 flex items-center justify-between gap-4"><h2 id="modal-title" className="font-display text-3xl font-bold">{title}</h2><button type="button" className={`${btn} !px-3`} onClick={close} aria-label="Fechar"><Icon name="cross" /></button></div>{children}
  </dialog>
}
function Shell({ title, sub, back = '/', children, actions }: { title: string; sub?: string; back?: string; children: ReactNode; actions?: ReactNode }) {
  return <div className="min-h-dvh bg-[radial-gradient(ellipse_at_top_right,#1e3443,transparent_55%)]">
    <header className="border-b border-gold/20 bg-night/85"><div className="mx-auto flex min-h-17 max-w-7xl flex-wrap items-center justify-between gap-3 px-5 sm:px-9">
      <Link to="/" className="inline-flex min-h-11 items-center gap-3 font-carved text-lg font-bold text-gold"><Crest size={32} /> Bebox RPG</Link>
      <Link to={back} className={`${btn} !border-transparent !bg-transparent`}><Icon name="back" size={16} /> Voltar</Link>
    </div></header>
    <main className="mx-auto max-w-7xl px-5 pt-8 pb-16 sm:px-9 sm:pt-12">
      <div className="mb-8 flex flex-wrap items-end justify-between gap-4">
        <div className="min-w-0"><p className={eyebrow}>{sub ?? 'Bebox RPG'}</p><h1 className="mt-1 font-display text-5xl leading-[.95] font-bold break-words sm:text-6xl">{title}</h1></div>{actions}
      </div>{children}
    </main>
  </div>
}

const homeOptions = [
  { name: 'Jogar', detail: 'A aventura está à espera', icon: 'sword', path: '/play' },
  { name: 'Campanhas', detail: 'Explore suas crônicas', icon: 'map', path: '/campaigns' },
  { name: 'Configurações', detail: 'Ajuste sua experiência', icon: 'gear', path: '/settings' },
]
function Home({ reduced }: { reduced: boolean }) {
  const [closed, setClosed] = useState(false)
  const [focus, setFocus] = useState(0)
  const [exit, setExit] = useState(false)
  const go = useContext(navContext)
  const nav = useRef<HTMLElement>(null)
  return <main className="relative isolate flex min-h-dvh flex-col overflow-hidden bg-night px-8 sm:px-12 lg:px-[5vw]">
    <Art src={art} className="absolute inset-0 -z-30 h-full w-full object-cover object-center" />
    <div aria-hidden="true" className="absolute inset-0 -z-20 bg-[linear-gradient(270deg,#061118f2_0%,#07131be0_20%,#07131b65_47%,transparent_71%),linear-gradient(0deg,#071118f5_0%,transparent_29%,transparent_84%,#07111899_100%)] max-sm:bg-[linear-gradient(90deg,#07131be8,#07131b88),linear-gradient(0deg,#071118,transparent_28%)]" />
    <div aria-hidden="true" className="pointer-events-none absolute inset-3 -z-10 border border-gold/30 sm:inset-5">
      {['top-0 left-0 border-t-2 border-l-2', 'top-0 right-0 border-t-2 border-r-2', 'bottom-0 left-0 border-b-2 border-l-2', 'bottom-0 right-0 border-b-2 border-r-2'].map(pos => <span key={pos} className={`absolute size-4 border-gold/85 ${pos}`} />)}
    </div>
    {!reduced && [[47,36],[55,70],[87,38],[91,80],[42,77],[61,86]].map(([left,top], i) => <span key={i} aria-hidden="true" className="pointer-events-none absolute -z-10 size-[3px] animate-[ember_5s_ease-in-out_infinite] rounded-full bg-[#fee7a7] shadow-[0_0_9px_2px_#ffb54a95]" style={{ left: `${left}%`, top: `${top}%`, animationDelay: `${i * -.71}s` }} />)}
    <header className="flex min-h-22 flex-wrap items-center justify-between gap-x-4 gap-y-2 py-6">
      <div className="flex items-center gap-2.5 text-sm font-medium tracking-[.17em] text-parchment uppercase"><span className="text-gold"><Icon name="compass" size={19} /></span> Bebox RPG</div>
      <span className="inline-flex items-center gap-2 rounded-sm border border-gold/40 bg-night/85 px-3 py-1.5 text-xs font-semibold tracking-[.15em] text-parchment uppercase"><span className="size-1.5 rounded-full bg-[#b1d7aa]" /> Mesa presencial</span>
    </header>
    <div className="flex flex-1 items-center justify-end py-5 sm:py-6 lg:pr-[3.1vw]">
      <section className="w-full max-w-[356px]" aria-label="Menu principal">
        <div className="mb-7 text-center sm:mb-8">
          <div className="mx-auto mb-2 flex max-w-[239px] items-center justify-center gap-4 text-gold"><span className="h-px flex-1 bg-linear-to-r from-transparent to-gold/65" /><Crest size={56} /><span className="h-px flex-1 bg-linear-to-l from-transparent to-gold/65" /></div>
          <h1 className="font-carved text-[clamp(3.7rem,7.3vw,6.15rem)] leading-[.96] font-black tracking-[-.065em] text-[#f9e8c2] drop-shadow-[0_3px_1px_#5f411c]">BEBOX<span className="sr-only"> RPG</span></h1>
          <div aria-hidden="true" className="mt-1 flex items-center justify-center gap-3.5 font-carved text-[1.42rem] leading-none font-bold tracking-[.35em] text-gold"><span className="h-px w-11 bg-gold/65" /><span className="text-[.58rem] tracking-normal">◆</span><span className="pl-[.35em]">RPG</span><span className="text-[.58rem] tracking-normal">◆</span><span className="h-px w-11 bg-gold/65" /></div>
          <p className="mt-3 font-display text-[18px] font-semibold tracking-[.045em] text-parchment">O chamado da aventura</p>
        </div>
        {closed ? <div className={panel}><h2 className="mb-2 font-display text-2xl">Até a próxima aventura</h2><p className="mb-4 text-mist">Suas crônicas ficam no banco local do computador.</p><button className={primary} onClick={() => { setClosed(false); setFocus(0) }}>Voltar ao menu</button></div> :
          <nav ref={nav} aria-label="Opções do jogo" className="grid gap-1.5" onMouseLeave={() => setFocus(0)} onKeyDown={e => {
            if (!['ArrowDown','ArrowUp','Home','End'].includes(e.key)) return
            e.preventDefault()
            const all = Array.from(nav.current?.querySelectorAll<HTMLElement>('a,button') ?? [])
            const index = all.indexOf(document.activeElement as HTMLElement)
            const next = e.key === 'Home' ? 0 : e.key === 'End' ? all.length - 1 : (index + (e.key === 'ArrowDown' ? 1 : -1) + all.length) % all.length
            all[next]?.focus()
          }}>
            {homeOptions.map((item, i) => <a key={item.path} href={appPath(item.path)} onClick={e => { if (!e.metaKey && !e.ctrlKey && !e.altKey && !e.shiftKey) { e.preventDefault(); go(item.path) } }} onMouseEnter={() => setFocus(i)} onFocus={() => setFocus(i)} className={`group relative flex min-h-[57px] items-center gap-3.5 border px-3.5 text-left transition-colors ${focus === i ? 'border-gold/90 bg-[#534128e8] text-[#fff0cd] shadow-[inset_0_0_0_3px_#2a271c,0_0_18px_#b5792d22]' : 'border-[#b1bea92e] bg-[#0a1924d9] text-parchment hover:border-gold/70'}`}>
              <span className={`grid size-[34px] shrink-0 place-items-center border text-gold ${focus === i ? 'border-gold/40 bg-[#281e14aa]' : 'border-gold/16 bg-night/70'}`}><Icon name={item.icon} size={19} /></span>
              <span className="min-w-0 flex-1"><span className="block font-display text-[23px] leading-[1.01] font-bold">{item.name}</span><span className="mt-0.5 block text-sm leading-tight text-[#e3d7bd]">{item.detail}</span></span>
              <span className={focus === i ? 'text-gold' : 'text-[#c8b489]'}><Icon name={focus === i ? 'arrow' : 'star'} size={focus === i ? 18 : 10} /></span>
            </a>)}
            <button className={`flex min-h-11 items-center gap-3.5 border px-3.5 text-left transition-colors ${focus === homeOptions.length ? 'border-gold/90 bg-[#534128e8]' : 'border-[#b1bea92e] bg-[#0a1924d9]'}`} onFocus={() => setFocus(homeOptions.length)} onMouseEnter={() => setFocus(homeOptions.length)} onClick={() => setExit(true)}><span className="grid size-[34px] shrink-0 place-items-center text-gold"><Icon name="door" size={19} /></span><span className="font-display text-[21px] leading-tight font-bold">Sair</span></button>
          </nav>}
      </section>
    </div>
    <footer className="flex min-h-22 flex-wrap items-center justify-between gap-3 py-5 text-sm text-parchment">
      <div className="flex items-center gap-2 text-[#e4d8ba]"><span className="text-gold"><Icon name="star" size={14} /></span> Bebox RPG <span className="mx-1 text-gold">·</span> v0.2</div>
      <div className="hidden items-center gap-3 border-r border-gold/70 bg-night/75 py-1.5 pr-4 pl-3 sm:flex"><span className="text-gold"><Icon name="pin" size={17} /></span><div><p className="text-xs font-semibold tracking-[.18em] text-gold uppercase">Nos confins do reino</p><p className="font-display text-[19px] leading-tight font-bold">O Vale Estelar</p></div></div>
    </footer>
    {exit && <Modal title="Sair do Bebox?" close={() => setExit(false)}><p className="mb-5 text-mist">As alterações confirmadas permanecerão no banco local. Você poderá fechar a aba com segurança.</p><div className="flex justify-end gap-2"><button className={btn} onClick={() => setExit(false)}>Cancelar</button><button className={primary} onClick={() => { setExit(false); setClosed(true) }}>Encerrar menu</button></div></Modal>}
  </main>
}

function Field({ label, children }: { label: string; children: ReactNode }) {
  return <label className="grid min-w-0 gap-1.5 text-sm font-medium text-parchment">{label}{children}</label>
}
function Empty({ children }: { children: ReactNode }) {
  return <div className="grid min-h-32 place-items-center rounded-sm border border-dashed border-gold/30 px-5 py-8 text-center text-mist">{children}</div>
}
function CampaignForm({ value, submit }: { value: Campaign; submit: (c: Campaign) => void }) {
  const [form, set] = useState(value)
  return <form className="grid gap-4" onSubmit={e => { e.preventDefault(); if (form.name.trim()) submit({ ...form, name: form.name.trim() }) }}>
    <Field label="Nome da campanha"><input required className={input} value={form.name} onChange={e => set({ ...form, name: e.target.value })} /></Field>
    <Field label="Descrição"><textarea className={input} rows={3} value={form.description} onChange={e => set({ ...form, description: e.target.value })} /></Field>
    <Field label="Sistema de regras"><input className={input} value={form.system} onChange={e => set({ ...form, system: e.target.value })} /></Field>
    <ImageCrop label="Capa personalizada" value={form.cover} aspect={3/4} maxWidth={1000} onChange={cover=>set(old=>({...old,cover}))}/>
    <button className={`${primary} justify-self-end`}>Salvar campanha</button>
  </form>
}
function Campaigns({ game, change }: { game: Game; change: (g: Game) => void }) {
  const [archived, setArchived] = useState(false)
  const [edit, setEdit] = useState<Campaign>()
  const [message, setMessage] = useState('')
  const go = useContext(navContext)
  const shown = game.campaigns.filter(c => c.archived === archived)
  return <Shell title="Campanhas" sub="Caderno de campanhas" actions={<div className="flex flex-wrap gap-2"><button className={btn} aria-pressed={archived} onClick={() => setArchived(!archived)}>{archived ? 'Ver campanhas ativas' : 'Ver arquivadas'}</button><label className={`${btn} cursor-pointer focus-within:outline-2 focus-within:outline-gold`}>Importar<input className="sr-only" aria-label="Importar campanha JSON" type="file" accept=".json" onChange={async e => { const f = e.target.files?.[0]; e.target.value = ''; if (!f) return; try { const c = parseCampaign(JSON.parse(await f.text())); change({ ...game, campaigns: [...game.campaigns, { ...c, archived: false, id: uid() }] }); setArchived(false); setMessage('Campanha importada.') } catch { setMessage('Não foi possível importar. Selecione um arquivo de campanha do Bebox.') } }} /></label></div>}>
    <p className="mb-5 text-mist">{archived ? 'Crônicas guardadas para outro dia.' : 'Escolha uma crônica ou comece a escrever a sua.'}</p>
    {message && <p role="status" className="mb-4 text-gold">{message}</p>}
    <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
      {shown.map(c => { const last = game.sessions.find(s => s.campaignId === c.id); return <Link key={c.id} to={`/campaigns/${c.id}`} className="group relative isolate flex min-h-[360px] flex-col justify-between overflow-hidden rounded-sm border border-gold/45 bg-night text-left transition hover:border-gold">
        <Art src={c.cover} className="absolute inset-0 -z-20 size-full object-cover transition duration-500 group-hover:scale-105" />
        <div className="absolute inset-0 -z-10 bg-[linear-gradient(0deg,#09151dfc_7%,#09151de8_32%,transparent_73%)]" />
        <span className="m-4 self-start rounded-sm border border-gold/45 bg-night/90 px-2.5 py-1 text-xs font-semibold tracking-wider text-gold uppercase">{c.archived ? 'Arquivada' : c.id === 'vale-estelar' ? 'Demonstração' : 'Ativa'}</span>
        <div className="p-5"><h2 className="font-display text-3xl leading-none font-bold break-words">{c.name}</h2><p className="mt-2 line-clamp-3 text-sm text-mist">{c.description || 'Uma história ainda por escrever.'}</p><p className="mt-3 border-t border-line pt-3 text-sm text-gold">{c.system}{last ? ` · Sessão ${last.number}` : ' · Sem sessões'}</p></div>
      </Link> })}
      {!archived && <button className="flex min-h-[360px] flex-col items-center justify-center gap-4 rounded-sm border border-dashed border-gold/55 bg-ink/60 p-6 text-center hover:border-gold hover:bg-ink" onClick={() => setEdit(newCampaign())}><span className="grid size-14 place-items-center rotate-45 border border-gold/65 text-gold"><span className="-rotate-45"><Icon name="plus" size={27} /></span></span><span className="font-display text-3xl font-bold">Nova campanha</span><span className="text-mist">Toda lenda tem um começo.</span></button>}
    </div>
    {archived && !shown.length && <Empty>Nenhuma campanha arquivada.</Empty>}
    {edit && <Modal title="Nova campanha" close={() => setEdit(undefined)}><CampaignForm value={edit} submit={c => { change({ ...game, campaigns: [...game.campaigns, c] }); go(`/campaigns/${c.id}`) }} /></Modal>}
  </Shell>
}

function CampaignView({ campaign: c, game, change }: { campaign: Campaign; game: Game; change: (g: Game) => void }) {
  const [confirm, setConfirm] = useState(false)
  const [notice, setNotice] = useState('')
  const go = useContext(navContext)
  const base = `/campaigns/${c.id}`
  const latest = game.sessions.find(s => s.campaignId === c.id && !s.ended)
  const links = [[latest ? 'Continuar aventura' : 'Iniciar aventura', `/play?campanha=${c.id}`, 'sword'], ['Configurar campanha', `${base}/configure`, 'gear'], ['Heróis', `${base}/heroes`, 'people'], ['Histórico de sessões', `${base}/history`, 'book'], ['Configurações gerais', '/settings', 'compass']]
  return <Shell title={c.name} sub={c.archived ? 'Campanha arquivada' : 'Caderno da campanha'} back="/campaigns">
    <div className="relative isolate flex min-h-[480px] items-center justify-end overflow-hidden rounded-sm border border-gold/40 bg-ink">
      <Art src={c.id === 'vale-estelar' && c.cover === '/game/art/campaign.webp' ? art : c.cover} className="absolute inset-0 -z-20 size-full object-cover object-[62%_center]" />
      <div className="absolute inset-0 -z-10 bg-[linear-gradient(270deg,#07131bef_10%,#07131bb8_48%,#07131b18)] max-sm:bg-night/75" />
      <div className="w-full max-w-[510px] px-5 py-7 sm:px-9"><p className={eyebrow}>{c.system}</p><p className="mt-3 mb-5 max-w-md font-display text-xl font-semibold">{c.description || 'Uma história ainda por escrever.'}</p>
        <nav aria-label="Menu da campanha" className="grid max-w-sm gap-2">{links.map(([label, href, icon], i) => <Link key={href} to={href} className={`${i === 0 ? primary : btn} !justify-start`}><Icon name={icon} />{label}<span className="ml-auto"><Icon name="arrow" size={15} /></span></Link>)}</nav>
      </div>
    </div>
    <div className="mt-5 flex flex-wrap gap-2">
      <button className={btn} onClick={() => { const copy = { ...c, id: uid(), name: `${c.name} — cópia`, archived: false }; change({ ...game, campaigns: [...game.campaigns, copy] }); go(`/campaigns/${copy.id}`) }}>Duplicar</button>
      <button className={btn} onClick={() => { change({ ...game, campaigns: game.campaigns.map(item => item.id === c.id ? { ...item, archived: !item.archived } : item) }); setNotice(c.archived ? 'Campanha restaurada.' : 'Campanha arquivada.') }}>{c.archived ? 'Restaurar' : 'Arquivar'}</button>
      <button className={btn} onClick={() => download('campanha-bebox', c)}>Exportar</button>
      <button className={`${btn} !text-[#ffc0ab]`} onClick={() => setConfirm(true)}>Excluir</button>
    </div>
    {notice && <p className="mt-2 text-gold" role="status">{notice}</p>}
    {confirm && <Modal title="Excluir campanha?" close={() => setConfirm(false)}><p className="mb-5 text-mist">A crônica e suas sessões serão removidas do banco local. Exporte um backup antes se quiser preservá-las.</p><div className="flex justify-end gap-2"><button className={btn} onClick={() => setConfirm(false)}>Cancelar</button><button className={primary} onClick={() => { for (const session of game.sessions.filter(s => s.campaignId === c.id)) { try { localStorage.removeItem(presentationKey(session.id)); localStorage.removeItem(presentationKey(`${session.id}-map`)); localStorage.removeItem(presentationKey(session.id+"-outputs")); localStorage.removeItem("bebox-engine-"+session.id) } catch { /* storage may be unavailable */ } } change({ ...game, campaigns: game.campaigns.filter(item => item.id !== c.id), sessions: game.sessions.filter(s => s.campaignId !== c.id) }); go('/campaigns') }}>Excluir campanha</button></div></Modal>}
  </Shell>
}

const heroTabs = ['Visão geral', 'História', 'Personalidade', 'Atributos', 'Saúde e recursos', 'Proezas e habilidades', 'Magias', 'Equipamentos', 'Inventário', 'Armas', 'Condições e efeitos', 'Transformações', 'Experiência e evolução', 'Relacionamentos', 'Histórico pessoal', 'Anotações']
function HeroForm({ hero, onSave }: { hero: Hero; onSave: (h: Hero) => void }) {
  const [value, set] = useState(hero)
  return <form className="grid gap-4" onSubmit={e => { e.preventDefault(); if (value.name.trim()) onSave({ ...value, name: value.name.trim() }) }}>
    <Field label="Nome"><input required className={input} value={value.name} onChange={e => set({ ...value, name: e.target.value })} /></Field>
    <Field label="Título ou papel na aventura"><input className={input} value={value.role} onChange={e => set({ ...value, role: e.target.value })} /></Field>
    <Field label="História"><textarea className={input} rows={3} value={value.story} onChange={e => set({ ...value, story: e.target.value })} /></Field>
    <ImageCrop label="Retrato do herói" preserveAlpha value={value.art} aspect={3/4} maxWidth={PORTRAIT_MAX_EDGE} hint="3:4 · fundo transparente · corpo inteiro" onChange={art=>set(old=>({...old,art}))}/>
    <button className={`${primary} justify-self-end`}>Salvar herói</button>
  </form>
}
function Heroes({ c, heroId, update }: { c: Campaign; heroId?: string; update: (c: Campaign) => void }) {
  const [edit, setEdit] = useState<Hero>()
  const [hidden, setHidden] = useState(false)
  const [tab, setTab] = useState(heroTabs[0])
  const go = useContext(navContext)
  const base = `/campaigns/${c.id}/heroes`
  const hero = c.heroes.find(h => h.id === heroId)
  const setHero = (h: Hero) => update({ ...c, heroes: c.heroes.some(old => old.id === h.id) ? c.heroes.map(old => old.id === h.id ? h : old) : [...c.heroes, h] })
  const cards = c.heroes.filter(h => hidden || !h.hidden)
  return <Shell title={hero?.name ?? 'Heróis'} sub={c.name} back={hero ? base : `/campaigns/${c.id}`} actions={hero ? <div className="flex flex-wrap gap-2"><button className={btn} onClick={() => setHero({ ...hero, hidden: !hero.hidden })}>{hero.hidden ? 'Reexibir herói' : 'Ocultar herói'}</button><button className={primary} onClick={() => setEdit(hero)}>Editar herói</button></div> : <div className="flex flex-wrap gap-2"><button className={btn} aria-pressed={hidden} onClick={() => setHidden(!hidden)}>{hidden ? 'Filtrar ocultos' : 'Mostrar ocultos'}</button><button className={primary} onClick={() => setEdit(newHero())}><Icon name="plus" size={16} /> Adicionar herói</button></div>}>
    {hero ? <div className="hero-sheet">
      <aside className="hero-nav" aria-label="Seções da ficha">
        {heroTabs.map((t,i)=><button key={t} className={tab===t?'active':''} aria-pressed={tab===t} onClick={()=>setTab(t)}><Icon name={i===0?'compass':i===3?'star':i===4?'people':i===5?'sword':i>6&&i<10?'book':'map'} size={16}/>{t}</button>)}
      </aside>
      <section className="hero-details">
        <div className="hero-vitals">
          <div className="hero-hp"><div><span>Saúde</span><strong>{hero.current} / {hero.max}</strong></div><progress aria-label="Saúde" max={Math.max(1,hero.max)} value={hero.current}/></div>
          <div><span>Pontos de Herói</span><strong>{hero.heroPoints??'—'}</strong></div><div><span>Experiência</span><strong>{hero.experience??'—'}</strong></div>
        </div>
        <div className="hero-section">
          <h2>{tab}</h2>
          {tab==='Visão geral'?<>
            <p className="font-display text-2xl text-gold">{hero.role||'Viajante'}</p><p className="my-3 whitespace-pre-wrap text-mist">{hero.story||'A história deste herói ainda está em branco.'}</p>
            <h3 className="mt-6 mb-3 font-display text-xl">Atributos</h3><div className="hero-attributes">{attributes.map(a=><button key={a} className="attribute-tile" onClick={()=>setTab('Atributos')}><span>{a}</span><strong>{hero.attributes?.[a]??'—'}</strong></button>)}</div>
            <div className="mt-5 grid gap-3 sm:grid-cols-2"><button className={btn} onClick={()=>setTab('Proezas e habilidades')}><Icon name="sword"/>Proezas e habilidades</button><button className={btn} onClick={()=>setTab('Inventário')}><Icon name="book"/>Inventário</button></div>
            <p className="mt-4 text-sm text-mist">{hero.hidden?'Herói oculto na seleção.':'Ficha de preparação; os valores jogados são controlados pelo motor real.'}</p>
          </>:tab==='Atributos'?<div className="hero-attributes">{attributes.map(a=><label key={a} className="attribute-tile"><span>{a}</span><input aria-label={a} className={input} type="number" min={0} value={hero.attributes?.[a]??''} onChange={e=>{const next={...hero.attributes};if(e.target.value==='')delete next[a];else next[a]=Math.max(0,Number(e.target.value));setHero({...hero,attributes:next})}}/></label>)}</div>
          :tab==='Saúde e recursos'||tab==='Experiência e evolução'?<><div className="mb-5 grid grid-cols-2 gap-3">
            <Field label="Saúde atual"><input type="number" min={0} max={hero.max} className={input} value={hero.current} onChange={e=>setHero({...hero,current:Math.max(0,Math.min(hero.max,Number(e.target.value)))})}/></Field>
            <Field label="Saúde máxima"><input type="number" min={1} className={input} value={hero.max} onChange={e=>{const max=Math.max(1,Number(e.target.value));setHero({...hero,max,current:Math.min(max,hero.current)})}}/></Field>
            <Field label="Pontos de Herói"><input type="number" min={0} className={input} value={hero.heroPoints??''} onChange={e=>setHero({...hero,heroPoints:e.target.value===''?undefined:Math.max(0,Number(e.target.value))})}/></Field>
            <Field label="Experiência"><input type="number" min={0} className={input} value={hero.experience??''} onChange={e=>setHero({...hero,experience:e.target.value===''?undefined:Math.max(0,Number(e.target.value))})}/></Field>
          </div><Field label="Registros e recursos personalizados"><textarea rows={4} className={input} value={hero.fields[tab]??''} onChange={e=>setHero({...hero,fields:{...hero.fields,[tab]:e.target.value}})}/></Field></>
          :<Field label={tab==='História'?'História do herói':'Registros da ficha'}><textarea rows={8} className={input} placeholder="Preencha de acordo com as regras da mesa." value={tab==='História'?hero.story:tab==='Anotações'?hero.notes:hero.fields[tab]??''} onChange={e=>setHero(tab==='História'?{...hero,story:e.target.value}:tab==='Anotações'?{...hero,notes:e.target.value}:{...hero,fields:{...hero.fields,[tab]:e.target.value}})}/></Field>}
        </div>
      </section>
      <aside className="hero-portrait"><Art src={hero.art} alt={`Ilustração de ${hero.name}`} className="h-full w-full object-cover object-top"/><div><h2>{hero.name}</h2><p>{hero.role||'Viajante'}</p></div></aside>
    </div> : cards.length ? <div className="grid grid-cols-2 gap-4 md:grid-cols-4">{cards.map(h => <Link key={h.id} to={`${base}/${h.id}`} className="group relative isolate flex min-h-[260px] flex-col justify-end overflow-hidden rounded-sm border border-gold/40 bg-ink transition hover:-translate-y-1 hover:border-gold sm:min-h-[450px]">
      <Art src={h.art} className="absolute inset-0 -z-20 size-full object-cover object-center md:object-contain" />
      <div className="absolute inset-0 -z-10 bg-[linear-gradient(0deg,#08141efb,#08141ea0_28%,transparent_55%)]" />
      <div className="p-3 sm:p-5"><p className="text-sm text-gold">{h.hidden ? 'Oculto' : h.current ? 'Em aventura' : 'Sem saúde'}</p><h2 className="font-display text-3xl leading-none font-bold break-words sm:text-4xl">{h.name}</h2><p className="mt-1 text-sm text-parchment">{h.role}</p></div>
    </Link>)}</div> : <Empty>Nenhum herói à vista. Adicione alguém à aventura.</Empty>}
    {edit && <Modal title={edit.name ? 'Editar herói' : 'Novo herói'} close={() => setEdit(undefined)}><HeroForm hero={edit} onSave={h => { setHero(h); setEdit(undefined); if (!hero) go(`${base}/${h.id}`) }} /></Modal>}
  </Shell>
}

function Resources({ game, change, c }: { game: Game; change: (g: Game) => void; c?: Campaign }) {
  const go=useContext(navContext)
  const cats = c ? genres : libraryGenres
  const [cat, setCat] = useState(()=>{const requested=new URLSearchParams(location.search).get('categoria');return requested&&cats.includes(requested)?requested:c?cats[0]:'Todos'})
  const [search, setSearch] = useState('')
  const [fav, setFav] = useState(false)
  const [edit, setEdit] = useState<Resource>()
  const [editCampaign, setEditCampaign] = useState(false)
  const [share, setShare] = useState<Resource>()
  const [target, setTarget] = useState('')
  const [notice, setNotice] = useState('')
  const entries = c?.resources ?? game.library
  const updateCampaign = (value: Campaign) => change({ ...game, campaigns: game.campaigns.map(old => old.id === value.id ? value : old) })
  const setEntries = (value: Resource[]) => c ? updateCampaign({ ...c, resources: value }) : change({ ...game, library: value })
  const matches = entries.filter(r => (cat === 'Todos' || r.category === cat) && (!fav || r.favorite) && `${r.code??''} ${r.name} ${r.description}`.toLocaleLowerCase().includes(search.trim().toLocaleLowerCase()))
  return <Shell title={c ? 'Configurar campanha' : 'Biblioteca'} sub={c ? c.name : 'Biblioteca de recursos'} back={c ? `/campaigns/${c.id}` : '/'}>
    <div className={`grid items-start gap-5 ${c ? 'md:grid-cols-[215px_minmax(0,1fr)]' : ''}`}>
      {c && <nav aria-label="Categorias da campanha" className="grid grid-cols-2 gap-1 rounded-sm border border-line bg-ink/90 p-2 md:sticky md:top-2 md:max-h-[77dvh] md:grid-cols-1 md:overflow-auto">{cats.map(item => <button key={item} aria-pressed={cat === item} onClick={() => setCat(item)} className={`min-h-11 rounded-sm px-3 text-left text-sm ${cat === item ? 'bg-[#483923] text-[#ffe2a7]' : 'text-mist hover:bg-night'}`}>{item}</button>)}</nav>}
      <section className="min-w-0">
        {c && cat === 'Informações da campanha' ? <div className={panel}><h2 className="font-display text-3xl font-bold">{c.name}</h2><p className="my-3 text-mist">{c.description || 'Sem descrição.'}</p><p className="mb-4 text-gold">{c.system}</p><div className="flex flex-wrap gap-2"><button className={primary} onClick={() => setEditCampaign(true)}>Editar informações</button><Link to="/library" className={btn}>Biblioteca compartilhada</Link></div></div> :
          c && cat === 'Heróis' ? <div className={panel}><h2 className="font-display text-3xl font-bold">Elenco da aventura</h2><p className="my-3 text-mist">{c.heroes.filter(h => !h.hidden).length} heróis na seleção.</p><Link to={`/campaigns/${c.id}/heroes`} className={primary}>Abrir heróis</Link></div> :
            <>
              <div className="mb-4 flex flex-wrap items-end gap-3">
                <div className="min-w-36 flex-1"><Field label="Buscar recurso"><input type="search" className={input} placeholder="Código, nome ou descrição" value={search} onChange={e => setSearch(e.target.value)} /></Field></div>
                {!c && <Field label="Categoria"><select className={input} value={cat} onChange={e => setCat(e.target.value)}>{['Todos', ...cats].map(item => <option key={item}>{item}</option>)}</select></Field>}
                <button className={btn} aria-pressed={fav} onClick={() => setFav(!fav)}><Icon name="star" size={16} />{fav ? 'Mostrar todos' : 'Favoritos'}</button>
                <button className={primary} onClick={()=>{const category=cat==='Todos'?cats[0]:cat;if(c)go(`/campaigns/${c.id}/configure/new?categoria=${encodeURIComponent(category)}`);else setEdit({id:uid(),name:'',description:'',category})}}>{cat==='Cenas e mapas'?'Nova cena / mapa':cat==='NPCs'?'Novo NPC':cat==='Inimigos e criaturas'?'Nova criatura':cat==='Objetos'?'Novo objeto':'Novo recurso'}</button>
              </div>
              {matches.length ? <div className={cat === 'Documentos' ? 'grid gap-3' : 'grid gap-3 lg:grid-cols-2'}>{matches.map(r => <article key={r.id} className={`${panel} flex flex-col`}>
                {r.category !== 'Cenas e mapas' && <Art src={r.art} className={r.category==='NPCs'||r.category==='Inimigos e criaturas'?'mb-4 h-52 w-full rounded border border-line object-contain bg-night':'mb-4 h-36 w-full rounded border border-line object-contain bg-night'} />}
                {r.category === 'Cenas e mapas' && <div className="relative mb-4"><Art src={supportsScene(r)?sceneBackground(r):sceneMap(r)} className="aspect-[2/1] w-full rounded-sm border border-line object-cover" />{sceneMap(r)&&<Art src={sceneMap(r)} className="absolute right-2 bottom-2 h-[42%] w-[30%] rounded-sm border-2 border-gold object-cover" alt="Mapa associado"/>}</div>}
                <div className="mb-2 flex items-start justify-between gap-2"><div className="min-w-0"><p className="text-sm text-gold">{r.code} · {r.category}</p><h2 className="font-display text-2xl leading-tight font-bold break-words">{r.name}</h2></div><button className={`${btn} !px-3 ${r.favorite ? '!bg-[#483923] !text-gold' : ''}`} aria-pressed={!!r.favorite} aria-label={r.favorite ? `Remover ${r.name} dos favoritos` : `Favoritar ${r.name}`} onClick={() => setEntries(entries.map(item => item.id === r.id ? { ...item, favorite: !item.favorite } : item))}><Icon name="star" size={17} /></button></div>
                {r.category==='NPCs'&&<div className="mb-3 flex flex-wrap gap-2 text-xs text-gold">{r.fields?.occupation&&<span className="rounded border border-line px-2 py-1">{String(r.fields.occupation)}</span>}{r.fields?.merchant===true&&<span className="rounded border border-line px-2 py-1">Mercador · {r.stock?.length??0} ofertas</span>}{typeof r.fields?.health==='number'&&<span className="rounded border border-line px-2 py-1">Vida {r.fields.health}/{String(r.fields.maxHealth??'—')}</span>}</div>}
                {r.category==='Cenas e mapas'&&<div className="mb-3 flex flex-wrap gap-2 text-xs text-gold">{r.environment?.ledColor&&<span className="flex items-center gap-1"><i className="size-3 rounded-full" style={{background:r.environment.ledColor}}/> LED</span>}<span>{[r.environment?.backgroundTrack,r.environment?.entryTrack,r.environment?.exitTrack].filter(Boolean).length} faixas</span><span>{r.environment?.npcIds?.length??0} NPCs na entrada</span></div>}
                <p className="mb-4 flex-1 whitespace-pre-wrap break-words text-mist">{r.description || 'Sem descrição.'}</p>
                <div className="flex flex-wrap gap-2">{c?<Link className={btn} to={`/campaigns/${c.id}/configure/${r.id}`}>{r.category==='NPCs'?'Abrir ficha':'Abrir cadastro'}</Link>:<button className={btn} onClick={()=>setEdit(r)}>Editar</button>}<button className={btn} onClick={() => setEdit({ ...r, id: uid(), code:undefined, name: `${r.name} — cópia` })}>Duplicar</button>{!c && <button className={btn} onClick={() => { setTarget(game.campaigns.find(item => !item.archived)?.id ?? ''); setShare(r) }}>Adicionar à campanha</button>}</div>
              </article>)}</div> : <Empty>{search || fav ? 'Nenhum recurso corresponde aos filtros.' : 'Nenhum recurso nesta categoria.'}</Empty>}
            </>}
        {notice && <p className="mt-4 text-gold" role="status">{notice}</p>}
      </section>
    </div>
    {edit && <Modal wide title={edit.name||`Cadastrar ${edit.category.toLowerCase()}`} close={()=>setEdit(undefined)}><CatalogEditor resource={edit} resources={entries} categories={cats.filter(item=>!c||!['Informações da campanha','Heróis'].includes(item))} onSave={r=>{setEntries(upsertResource(entries,r));if(cat!=='Todos')setCat(r.category);setEdit(undefined)}}/></Modal>}
    {c && editCampaign && <Modal title="Informações da campanha" close={() => setEditCampaign(false)}><CampaignForm value={c} submit={value => { updateCampaign(value); setEditCampaign(false) }} /></Modal>}
    {share && <Modal title="Adicionar à campanha" close={() => setShare(undefined)}>
      {target ? <form className="grid gap-4" onSubmit={e => { e.preventDefault(); const campaign = game.campaigns.find(item => item.id === target); if (campaign) { updateCampaign({ ...campaign, resources: upsertResource(campaign.resources,{ ...share, id: uid(),code:undefined }) }); setNotice(`Recurso adicionado a ${campaign.name}.`) } setShare(undefined) }}><Field label="Campanha"><select className={input} value={target} onChange={e => setTarget(e.target.value)}>{game.campaigns.filter(item => !item.archived).map(item => <option key={item.id} value={item.id}>{item.name}</option>)}</select></Field><button className={primary}>Adicionar {share.name}</button></form> : <Link to="/campaigns" className={btn}>Crie ou restaure uma campanha primeiro</Link>}
    </Modal>}
  </Shell>
}

function ResourceDetail({c,r,update}:{c:Campaign;r:Resource;update:(c:Campaign)=>void}){
  const go=useContext(navContext)
  const back=`/campaigns/${c.id}/configure?categoria=${encodeURIComponent(r.category)}`
  return <Shell title={r.name||'Novo cadastro'} sub={`${r.code?r.code+' · ':''}${r.category} · ${c.name}`} back={back}>
    <div className="grid items-start gap-5 lg:grid-cols-[minmax(0,1fr)_minmax(240px,310px)]">
      <section className={panel+' catalog-full'}><CatalogEditor resource={r} resources={c.resources} categories={genres.filter(x=>!['Informações da campanha','Heróis'].includes(x))} onSave={value=>{update({...c,resources:upsertResource(c.resources,value)});go(back)}}/></section>
      <aside className="grid gap-3 lg:sticky lg:top-3"><div className="overflow-hidden rounded border border-gold/40 bg-ink"><Art src={r.category==='Cenas e mapas'?sceneBackground(r):r.art} className={r.category==='NPCs'||r.category==='Inimigos e criaturas'?'aspect-[3/4] w-full object-cover object-top':'aspect-[4/3] w-full object-cover'}/><div className="p-4"><p className="text-xs text-gold">{r.code}</p><h2 className="font-display text-2xl">{r.name}</h2>{r.fields?.occupation&&<p className="text-sm text-gold">{String(r.fields.occupation)}</p>}<p className="mt-2 whitespace-pre-wrap text-sm text-mist">{r.description||'Sem resumo.'}</p></div></div>
      {typeof r.fields?.health==='number'&&<div className={panel+' !p-3'}><p className="text-sm text-gold">Saúde</p><p className="font-display text-2xl">{r.fields.health} / {String(r.fields.maxHealth??'—')}</p><progress className="w-full accent-green-400" max={Number(r.fields.maxHealth)||1} value={r.fields.health}/></div>}
      {r.fields?.merchant===true&&<div className={panel+' !p-3'}><p className="font-display text-lg text-gold">Comércio</p><p className="text-sm text-mist">{r.stock?.length??0} mercadorias cadastradas · Caixa: {String(r.fields.wallet??'—')} {String(r.fields.currency??'')}</p></div>}
      </aside>
    </div>
  </Shell>
}

const tableModes = ['Tela única', 'Mapas impressos', 'Notebook e TV', 'Notebook, TV e projetor']
const settingsTabs = ['Interface', 'Dispositivos e telas', 'Áudio', 'Iluminação', 'Dados']
function SettingsView({ game, change }: { game: Game; change: (g: Game) => void }) {
  const [tab, setTab] = useState(settingsTabs[0])
  const [notice, setNotice] = useState('')
  const [restore, setRestore] = useState<Game>()
  const save = (key: keyof Game['settings'], value: string | boolean | number) => change({ ...game, settings: { ...game.settings, [key]: value } })
  return <Shell title="Configurações" sub="Sua mesa, suas escolhas">
    <nav aria-label="Seções de configurações" className="mb-5 flex flex-wrap gap-2">{settingsTabs.map(t => <button key={t} aria-pressed={t === tab} className={`${btn} ${t === tab ? '!bg-[#493820] !text-gold' : ''}`} onClick={() => { setTab(t); setNotice('') }}>{t}</button>)}</nav>
    <section className={`${panel} grid max-w-3xl gap-4`}>
      <h2 className="font-display text-3xl font-bold">{tab}</h2>
      {tab === 'Interface' && <><label className="flex min-h-11 items-center gap-3"><input type="checkbox" className="size-5 accent-gold" checked={game.settings.reduced} onChange={e => save('reduced', e.target.checked)} /> Reduzir animações do menu</label><label className="flex min-h-11 items-center gap-3"><input type="checkbox" className="size-5 accent-gold" checked={game.settings.large} onChange={e => save('large', e.target.checked)} /> Usar texto ampliado</label></>}
      {tab === 'Dispositivos e telas' && <><Field label="Configuração da mesa"><select className={input} value={game.settings.table} onChange={e => save('table', e.target.value)}>{tableModes.map(t => <option key={t}>{t}</option>)}</select></Field><p className="text-mist">O notebook é a central. Na demonstração, a apresentação na TV funciona em outra janela do mesmo navegador. A saída de mapa local pode ser aberta em outra janela e movida para um monitor estendido. Use a mesa real para os dispositivos da sessão.</p></>}
      {tab === 'Áudio' && <><Field label={`Volume do teste: ${game.settings.audio}%`}><input className="h-11 accent-gold" type="range" min={0} max={100} value={game.settings.audio} onChange={e => save('audio', +e.target.value)} /></Field><button className={`${btn} justify-self-start`} onClick={() => testSound(game.settings.audio, setNotice)}>Testar som do navegador</button></>}
      {tab === 'Iluminação' && <p className="text-mist">Controlador WLED opcional: configure BEBOX_WLED_IP no servidor local. A sessão pode ser jogada sem fita LED.</p>}

      {tab === 'Dados' && <><p className="text-mist">Campanhas e sessões são salvas no banco local. O JSON inclui imagens recortadas e referências de áudio; a cópia completa do banco inclui também os arquivos de áudio.</p><div className="flex flex-wrap gap-2"><button className={btn} onClick={() => download('backup-bebox', game)}>Exportar backup</button><label className={`${btn} cursor-pointer focus-within:outline-2 focus-within:outline-gold`}>Restaurar backup<input className="sr-only" aria-label="Restaurar backup JSON" type="file" accept=".json" onChange={async e => { const f = e.target.files?.[0]; e.target.value = ''; if (!f) return; try { setRestore(parseGame(await f.text())) } catch { setNotice('Arquivo inválido. Selecione um backup JSON do Bebox.') } }} /></label></div></>}
      {notice && <p role="status" className="text-gold">{notice}</p>}
    </section>
    {restore && <Modal title="Restaurar backup?" close={() => setRestore(undefined)}><p className="mb-4 text-mist">Os dados locais serão substituídos pelo conteúdo do arquivo.</p><button className={primary} onClick={() => { change(restore); setRestore(undefined); setNotice('Backup restaurado.') }}>Confirmar restauração</button></Modal>}
  </Shell>
}
function testSound(volume: number, notify: (s: string) => void) {
  if (!volume) { notify('Aumente o volume para ouvir o teste.'); return }
  try {
    const context = new AudioContext()
    const tone = context.createOscillator(), gain = context.createGain()
    tone.type = 'sine'; tone.frequency.value = 440; gain.gain.value = volume / 500
    tone.connect(gain); gain.connect(context.destination)
    void context.resume().then(() => {
      tone.start(); gain.gain.exponentialRampToValueAtTime(.001, context.currentTime + .6)
      tone.stop(context.currentTime + .65); tone.onended = () => { void context.close() }
      notify('Tom de teste reproduzido no navegador.')
    }).catch(() => { void context.close(); notify('O navegador não liberou a reprodução.') })
  } catch { notify('A saída de áudio não pôde ser testada neste navegador.') }
}

function Play({game,change}:{game:Game;change:(g:Game)=>void}){
  const go=useContext(navContext),preferred=new URLSearchParams(location.search).get('campanha')
  const active=game.campaigns.filter(c=>!c.archived)
  const [setup,setSetup]=useState<{c:Campaign;s?:Session}>(),[loads,setLoads]=useState<Campaign>(),[table,setTable]=useState(game.settings.table),[notice,setNotice]=useState('')
  const ordered=[...active].sort((a,b)=>Number(b.id===preferred)-Number(a.id===preferred))
  function launch(){
    if(!setup)return
    const existing=setup.s,number=Math.max(0,...game.sessions.filter(s=>s.campaignId===setup.c.id).map(s=>s.number))+1
    const s:Session=existing?{...existing,savedAt:new Date().toISOString()}:{id:uid(),campaignId:setup.c.id,number,title:`Sessão ${number}`,scene:setup.c.resources.find(r=>r.category==='Cenas e mapas'&&supportsScene(r))?.id??'',mapScene:setup.c.resources.find(r=>r.category==='Cenas e mapas'&&supportsMap(r))?.id,savedAt:new Date().toISOString(),notes:''}
    change({...game,settings:{...game.settings,table},sessions:[s,...game.sessions.filter(old=>old.id!==s.id)]});go(`/session/${s.id}/master`)
  }
  return <Shell title="Jogar" sub="Escolha sua campanha" back={preferred?`/campaigns/${preferred}`:'/'} actions={<Link to="/campaigns" className={btn}>Gerenciar campanhas</Link>}>
    {ordered.length?<div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">{ordered.map(c=>{
      const saved=game.sessions.filter(s=>s.campaignId===c.id&&!s.ended),last=saved[0]
      return <article key={c.id} className="overflow-hidden rounded border border-gold/40 bg-ink shadow-lg">
        <div className="relative isolate flex min-h-[280px] flex-col justify-end overflow-hidden p-4"><Art src={c.cover} className="absolute inset-0 -z-20 size-full object-cover"/><div className="absolute inset-0 -z-10 bg-linear-to-t from-night via-night/40 to-transparent"/><h2 className="font-display text-3xl font-bold leading-tight">{c.name}</h2><p className="mt-1 text-sm text-parchment">{c.system}</p></div>
        <div className="grid gap-2 p-4"><p className="mb-1 text-xs text-mist">{last?`Última sessão: ${last.number} · ${formatDate(last.savedAt)}`:'Nenhuma sessão salva'}</p><button className={primary} onClick={()=>{setSetup({c});setNotice('')}}><Icon name="sword" size={17}/> Iniciar nova sessão</button><button className={btn} disabled={!saved.length} onClick={()=>setLoads(c)}>Carregar sessão salva ({saved.length})</button></div>
      </article>
    })}</div>:<Empty><div><p className="mb-3">Nenhuma campanha ativa.</p><Link to="/campaigns" className={primary}>Criar campanha</Link></div></Empty>}
    <div className="mt-6 flex flex-wrap items-center justify-between gap-3 rounded border border-line bg-ink/70 p-3"><p className="text-sm text-mist">As sessões salvam o planejamento e as saídas do notebook. O Vale Estelar inclui um ensaio jogável com o motor de regras.</p><div className="flex gap-2"><a className={btn} href="/studio">Preparar motor</a><a className={primary} href="/operator/desk">Mesa legada →</a></div></div>
    {loads&&<Modal title={`Sessões salvas · ${loads.name}`} close={()=>setLoads(undefined)}><div className="grid gap-2">{game.sessions.filter(s=>s.campaignId===loads.id&&!s.ended).map(s=><button key={s.id} className={btn+' !justify-start text-left'} onClick={()=>{setSetup({c:loads,s});setLoads(undefined);setNotice('')}}>{s.title} · {formatDate(s.savedAt)}</button>)}</div></Modal>}
    {setup && <Modal title="Preparar a mesa" close={() => setSetup(undefined)}>
      <div className="grid gap-4">
        <p className="text-mist"><strong className="text-parchment">{setup.c.name}</strong> · Este notebook é a central do mestre.</p>
        <Field label="Disposição da mesa"><select className={input} value={table} onChange={e => setTable(e.target.value)}>{tableModes.map(mode => <option key={mode}>{mode}</option>)}</select></Field>
        <p className="text-sm text-mist">Áudio usa a saída padrão do navegador. TV e mapa podem ser abertos à parte; mapas ilustrados estão disponíveis em cenas cadastradas. Iluminação LED ainda não conectada.</p>
        <div className="flex flex-wrap gap-2"><button className={btn} onClick={() => testSound(game.settings.audio, setNotice)}>Testar som</button><button className={btn} onClick={() => setNotice('O teste de iluminação depende de um controlador físico, ainda não configurado.')}>Testar iluminação</button><button className={btn} onClick={() => setNotice('Prévia de imagem ativa. A TV poderá ser aberta na central da mesa.')}>Prévia de imagem</button></div>
        {notice && <p role="status" className="text-sm text-gold">{notice}</p>}
        {notice.startsWith('Prévia') && <Art src={setup.c.cover ?? art} className="h-34 w-full rounded-sm object-cover object-[center_33%]" alt="Prévia da ilustração para a TV" />}
        <button className={primary} onClick={launch}>{setup.s ? 'Continuar sessão' : 'Começar sessão'}</button>
      </div>
    </Modal>}
  </Shell>
}

function History({ c, game, change }: { c: Campaign; game: Game; change: (g: Game) => void }) {
  const [entry, setEntry] = useState<Session>()
  const sessions = game.sessions.filter(s => s.campaignId === c.id)
  return <Shell title="Histórico de sessões" sub={c.name} back={`/campaigns/${c.id}`}>
    {sessions.length ? <div className="grid gap-4 md:grid-cols-2">{sessions.map(s => <article key={s.id} className={`${panel} flex items-start gap-4`}>
      <Art src={c.cover} className="hidden h-32 w-20 shrink-0 rounded-sm object-cover sm:block" />
      <div className="min-w-0"><p className="text-sm text-gold">Capítulo {s.number} · {s.ended ? 'Encerrado' : 'Salvo'}</p><h2 className="font-display text-3xl leading-tight font-bold break-words">{s.title}</h2><p className="mt-1 text-sm text-mist">{formatDate(s.savedAt)}</p><div className="mt-3 flex flex-wrap gap-2"><button className={btn} onClick={() => setEntry(s)}>Consultar registro</button>{!s.ended && <Link className={primary} to={`/session/${s.id}/master`}>Continuar</Link>}</div></div>
    </article>)}</div> : <Empty><div><p className="mb-4">Sua história ainda não tem capítulos registrados.</p><Link className={btn} to={`/play?campanha=${c.id}`}>Preparar primeira sessão</Link></div></Empty>}
    {entry && <Modal title="Registro de sessão" close={() => setEntry(undefined)}><form className="grid gap-4" onSubmit={e => { e.preventDefault(); if (!entry.title.trim()) return; change({ ...game, sessions: game.sessions.map(s => s.id === entry.id ? entry : s) }); setEntry(undefined) }}>
      <Field label="Título"><input className={input} value={entry.title} required onChange={e => setEntry({ ...entry, title: e.target.value })} /></Field>
      <Field label="Anotações privadas"><textarea rows={6} className={input} value={entry.notes} onChange={e => setEntry({ ...entry, notes: e.target.value })} /></Field>
      <button className={primary}>Salvar registro</button>
    </form></Modal>}
  </Shell>
}

function MapArt({ scene }: { scene?: string }) {
  const ruins = scene === 'ruinas', woods = scene === 'floresta'
  return <svg role="img" aria-label="Mapa esquemático demonstrativo visto de cima" viewBox="0 0 960 540" className="size-full" preserveAspectRatio="xMidYMid meet">
    <rect width="960" height="540" fill={woods ? '#213e31' : ruins ? '#323b47' : '#302b26'} />
    {woods || ruins ? <><path d="M-20 390Q200 245 400 360T820 235Q900 170 980 205" stroke={woods ? '#7b7951' : '#6f96a0'} strokeWidth="58" fill="none" />{Array.from({ length: 18 }, (_, i) => woods ? <circle key={i} cx={65 + i * 108 % 860} cy={(i % 2 ? 85 : 430) + i * 71 % 92} r={26 + i * 7 % 28} fill={i % 2 ? '#395b39' : '#426641'} stroke="#172b25" strokeWidth="5" /> : <rect key={i} x={45 + i * 137 % 800} y={(i % 2 ? 80 : 410) + i * 29 % 69} width="64" height="34" fill="#647482" stroke="#1b2837" strokeWidth="5" />)}</> : <>
      <rect x="142" y="65" width="675" height="392" rx="12" fill="#70563d" stroke="#191e22" strokeWidth="15" /><path d="M220 162h520v-48H220Z" fill="#90683f" stroke="#342d22" strokeWidth="5" />
      {[270, 480, 690].map(x => <g key={x}><rect x={x - 67} y="258" width="134" height="80" rx="16" fill="#60422d" stroke="#352a21" strokeWidth="5" /><path d={`M${x - 41} 242h82m-82 112h82`} stroke="#a17b53" strokeWidth="12" strokeLinecap="round" /></g>)}
      <path d="M428 455h104" stroke="#ad895a" strokeWidth="16" />
    </>}

  </svg>
}
function getPublic(key: string): PublicPresentation | null {
  try { const raw = localStorage.getItem(key); const data = raw ? JSON.parse(raw) as PublicPresentation : null; return data && typeof data.title === 'string' && typeof data.description === 'string' ? data : null } catch { return null }
}
function PublicScreen({ id, map }: { id: string; map?: boolean }) {
  const key = presentationKey(map ? `${id}-map` : id)
  const bundle = presentationKey(id+'-outputs')
  function read(){try{const raw=localStorage.getItem(bundle);if(raw)return (JSON.parse(raw)[map?'map':'tv']??null) as PublicPresentation|null}catch{}return getPublic(key)}
  const {data,receive,phase,kind}=useOutputTransition(read())
  const [error, setError] = useState('')
  const [localLayout]=useTableLayout(id,data?.mapLayoutId??data?.sceneId??'',data?.mapScope,data?.mapGridColumns);const layout={...localLayout,heroes:false,pins:localLayout.pins??data?.mapPins,routes:localLayout.routes??data?.mapRoutes,layers:localLayout.layers??data?.mapLayers}
  const profile=visualProfile((map?layout.mapVisual:layout.tvVisual)??data?.visual??{title:true})
  useEffect(() => {
    const sync = (e: StorageEvent) => { if (e.key === key || e.key === bundle || e.key === null) receive(read()) }
    window.addEventListener('storage', sync)
    return () => window.removeEventListener('storage', sync)
  }, [key,bundle])
  return <main className="relative isolate grid min-h-dvh place-items-center overflow-hidden bg-[#080e13]">
    {data ? map ? <div className="absolute inset-0"><TacticalMap src={data.map} video={data.video} profile={profile} fallback={['taverna','floresta','ruinas'].includes(data.sceneId??'')?<MapArt scene={data.sceneId}/>:<div className="grid h-full place-items-center text-mist">Nenhum mapa configurado</div>} layout={layout} heroes={[]} elements={data.elements} stageOnly/></div> : <>
      <div className="absolute inset-0 -z-20"><StageMedia image={data.cover} video={data.video} profile={profile} fit="cover"/></div>
      {(profile.title||data.description)&&<div className="absolute inset-0 -z-10 bg-linear-to-t from-black/95 via-transparent to-transparent" />}
      <SceneCast characters={data.npcs??[]}/><StageElements data={data.elements}/>
      {(profile.title||data.description)&&<div className="mt-auto w-full p-[6vw]">{profile.title&&<h1 className="mt-2 font-display text-[clamp(2.5rem,6vw,7rem)] leading-none font-bold break-words">{data.title}</h1>}{data.description && <p className="mt-3 max-w-2xl text-lg text-parchment">{data.description}</p>}</div>}
    </> : <div className="grid place-items-center gap-3 text-center"><span className="text-gold"><Crest size={70} /></span><h1 className="font-display text-4xl font-bold">A aventura vai começar</h1><p className="text-mist">Aguardando {map ? 'o mapa' : 'a apresentação'} do mestre.</p></div>}
    <button className={`${btn} absolute top-3 right-3 opacity-0 hover:opacity-100 focus-visible:opacity-100`} onClick={() => { const task = document.fullscreenElement ? document.exitFullscreen?.() : document.documentElement.requestFullscreen?.(); if (task) void task.catch(() => setError('Tela cheia não disponível.')); else setError('Tela cheia não disponível.') }}>Alternar tela cheia</button>
    <TransitionCurtain phase={phase} kind={kind}/>
    {error && <p role="status" className="absolute top-16 right-3 bg-night p-2 text-gold">{error}</p>}
  </main>
}
function Master({ s, c, game, change, saveStatus }: { s: Session; c: Campaign; game: Game; change: (g: Game) => void; saveStatus: string }) {
  const [mode, setMode] = useState(c.resources.some(r=>r.category==='Cenas e mapas'&&supportsMap(r))?'Mapa':'Cena')
  const [camera,setCamera]=useState<Camera>(fitCamera),[mixerOpen,setMixerOpen]=useState(false),[transitionOverride,setTransitionOverride]=useState<SceneTransition>()
  const [scope,setScope]=useState<'all'|MapScope>('all'),[pinDestination,setPinDestination]=useState(''),[placeLayerId,setPlaceLayerId]=useState(''),[previousFog,setPreviousFog]=useState<string>()
  const [uvttMode,setUvttModeState]=useState<"doors"|"room">(),[pendingRoom,setPendingRoom]=useState<{mask:string;fraction:number}>()
  function setUvttMode(v?:"doors"|"room"){setUvttModeState(v);setPendingRoom(undefined)}
  const [stageMenu,setStageMenu]=useState<'atmosphere'|'map'|undefined>(),[brush,setBrush]=useState<FogBrush>(),[brushSize,setBrushSize]=useState(7),[playerView,setPlayerView]=useState(false)
  useEffect(()=>{setUvttMode(undefined);setBrush(undefined);setPinDestination('');setPlaceLayerId('');setPreviousFog(undefined);setPlayerView(false);setStageMenu(undefined);setEditingMap(false);setCamera(fitCamera);setElementSelected('')},[s.scene,s.mapScene,mode])
  useEffect(()=>setTransitionOverride(undefined),[s.scene,s.mapScene])
  const [editingMap,setEditingMap]=useState(false)
  const [directorPanel,setDirectorPanel]=useState<"cast"|"script"|"elements">()
  const [elementSelected,setElementSelected]=useState('')
  const [notice, setNotice] = useState('')
  const [end, setEnd] = useState(false)
  const [scenesCollapsed,setScenesCollapsed]=useState(false)
  const sessionMenu=useRef<HTMLDetailsElement>(null),outputsMenu=useRef<HTMLDetailsElement>(null)
  const closeSessionMenu=()=>{if(sessionMenu.current)sessionMenu.current.open=false}
  const [search,setSearch]=useState(''),[activeScene,setActiveScene]=useState(''),[activating,setActivating]=useState(false)
  const go = useContext(navContext)
  const scenes = c.resources.filter(r => r.category === 'Cenas e mapas')
  const scene = scenes.find(r => r.id === s.scene&&supportsScene(r))
  const maps=scenes.filter(supportsMap),mapResource=maps.find(r=>r.id===s.mapScene)??maps.find(r=>r.id===s.scene)??maps[0]
  const floors=mapResource?.parentSceneId&&mapResource.mapFloor?maps.filter(r=>r.parentSceneId===mapResource.parentSceneId&&r.mapFloor):[]
  const [sceneLayout,setSceneLayout]=useTableLayout(s.id,scene?.id??'',mapScopeOf(scene))
  const [storedLayout,setLayout]=useTableLayout(s.id,mapResource?.mapUvtt?mapResource.id+'-'+mapResource.mapUvtt.id:mapResource?.id??'',mapScopeOf(mapResource),mapResource?.mapUvtt?.columns)
  const layout={...storedLayout,heroes:false,pins:storedLayout.pins??mapResource?.mapPins,routes:storedLayout.routes??mapResource?.mapRoutes,layers:storedLayout.layers??mapResource?.mapLayers}
  const tvProfile=visualProfile(sceneLayout.tvVisual??scene?.environment?.tvVisual??(game.settings.reduced?{paused:true}:undefined)),mapProfile=visualProfile(layout.mapVisual??mapResource?.environment?.mapVisual??(game.settings.reduced?{paused:true}:undefined))
  const selected=mode==='Mapa'?mapResource:scene
  const library=mode==='Mapa'?maps:scenes.filter(supportsScene)

  const audio=useSceneAudio(c.resources,game.settings.audio,setNotice,c.id==='vale-estelar',s.id)
  useEffect(()=>{if(!notice||notice.toLowerCase().includes('falha'))return;const id=window.setTimeout(()=>setNotice(''),4000);return()=>window.clearTimeout(id)},[notice])
  const characters=characterLibrary(c)
  const cues:CastCue[]=scene?(s.castByScene?.[scene.id]??(scene.environment?.npcIds??[]).map(id=>({id}))).filter(cue=>characters.some(ch=>ch.id===cue.id)):[]
  const assets=stageAssets(c)
  const mapKey='map:'+mapResource?.id,sceneKey='scene:'+scene?.id
  const mapElements=mapResource?(s.elementsByStage?.[mapKey]??mapResource.mapElements??[]):[]
  const sceneElements=scene?(s.elementsByStage?.[sceneKey]??scene.sceneElements??[]):[]
  const currentElements=mode==='Mapa'?mapElements:sceneElements
  const sceneNpcs=resolveCast(characters,cues.filter(cue=>!sceneElements.some(i=>i.sourceId===cue.id)))
  function setElements(items:StageElement[]){if(selected)update({elementsByStage:{...s.elementsByStage,[mode==='Mapa'?mapKey:sceneKey]:items}})}
  function addElement(sourceId:string,x:number,y:number){if(!selected||currentElements.length>=60||!assets.some(a=>a.id===sourceId))return;const id=uid();setElements([...currentElements,{id,sourceId,x,y,size:mode==='Mapa'?Math.max(.5,Math.min(12,100/layout.columns)):24,rotation:0,visible:true}]);setElementSelected(id)}
  function moveElement(id:string,x:number,y:number){setElements(currentElements.map(i=>i.id===id?{...i,x,y}:i))}
  function saveElements(){if(!selected)return;change({...game,campaigns:game.campaigns.map(camp=>camp.id===c.id?{...camp,resources:camp.resources.map(r=>r.id===selected.id?{...r,...(mode==='Mapa'?{mapElements:currentElements}:{sceneElements:currentElements})}:r)}:camp)});setNotice('Composição salva no cadastro.')}
  function openElements(){setDirectorPanel(v=>v==='elements'?undefined:'elements');setStageMenu(undefined);setEditingMap(false);setBrush(undefined);setPinDestination('');setPlaceLayerId('');setUvttMode(undefined);setPlayerView(false)}
  function setCues(next:CastCue[]){if(scene)update({castByScene:{...s.castByScene,[scene.id]:next}})}
  function saveScript(script:string){if(!scene)return;change({...game,campaigns:game.campaigns.map(camp=>camp.id===c.id?{...camp,resources:camp.resources.map(r=>r.id===scene.id?{...r,fields:{...r.fields,script}}:r)}:camp)});setNotice('Roteiro salvo.')}


  const update = (v: Partial<Session>) => change({ ...game, sessions: [{ ...s, ...v, savedAt: new Date().toISOString() }, ...game.sessions.filter(old => old.id !== s.id)] })
  function selectResource(id:string){if(mode==='Mapa')update({mapScene:id});else update({scene:id,mapScene:mapResource?.id});setNotice('')}
  const dest = `/session/${s.id}`
  const bundleKey=presentationKey(s.id+'-outputs')
  function outputs(){try{const raw=localStorage.getItem(bundleKey);if(raw)return JSON.parse(raw) as {tv:PublicPresentation|null;map:PublicPresentation|null}}catch{}return {tv:getPublic(presentationKey(s.id)),map:getPublic(presentationKey(s.id+'-map'))}}
  function snapshot(map:boolean):PublicPresentation {const r=(map?mapResource:scene)!;return {title:r.name,description:'',cover:map?undefined:sceneBackground(r)??c.cover,map:map?sceneMap(r):undefined,sceneId:r.id,mapScope:map?mapScopeOf(r):undefined,video:map?r.mapVideo:r.backgroundVideo,visual:map?mapProfile:tvProfile,mapPins:map?layout.pins:undefined,mapRoutes:map?layout.routes:undefined,mapLayers:map?layout.layers?.filter(l=>l.visible):undefined,mapGridColumns:map?r.mapUvtt?.columns:undefined,mapLayoutId:map&&r.mapUvtt?r.id+'-'+r.mapUvtt.id:undefined,transition:game.settings.reduced?'cut':transitionOverride??r.environment?.transition??'cut',npcs:map?undefined:sceneNpcs,elements:composition(map?mapElements:sceneElements,assets,true)}}
  function publish(map:boolean,clear=false){try{if(!(map?mapResource:scene)&&!clear)return;const out=outputs();out[map?'map':'tv']=clear?null:snapshot(map);localStorage.setItem(bundleKey,JSON.stringify(out));setNotice(clear?'Saída limpa.':map?'Mapa publicado.':'Cena publicada.')}catch{setNotice('Falha ao publicar a saída.')}}
  function applyCast(){if(!scene)return;try{const out=outputs();if(out.tv?.sceneId!==scene.id){publish(false);return}out.tv={...out.tv,npcs:resolveCast(characters,cues.filter(cue=>!out.tv?.elements?.items.some(i=>i.sourceId===cue.id))),shop:undefined,battle:undefined};localStorage.setItem(bundleKey,JSON.stringify(out));setNotice('Elenco atualizado na TV.')}catch{setNotice('Falha ao atualizar o elenco.')}}
  async function activate(){if((!scene&&!mapResource)||activating)return;setActivating(true);try{localStorage.setItem(bundleKey,JSON.stringify({tv:scene?snapshot(false):outputs().tv,map:mapResource?snapshot(true):outputs().map}));setActiveScene((scene?.id??'')+'|'+(mapResource?.id??''));setNotice(scene&&mapResource?'Cena e mapa publicados.':scene?'Cena publicada.':'Mapa publicado.');if(!scene)return;void audio.transition(scene);const color=scene.environment?.ledColor??(c.id==='vale-estelar'?({taverna:'#bc7837',floresta:'#308c6c',ruinas:'#5968bc'} as Record<string,string>)[scene.id]:undefined);if(!color)return;await workbenchRequest('/lighting',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({color,brightness:scene.environment?.brightness??70})})}catch(e){setNotice('Falha de iluminação/publicação: '+(e instanceof Error?e.message:'falha'));}finally{setActivating(false)}}
  return <main className={`master-compact master-hud-v2 director-workspace mx-auto grid min-h-dvh max-w-[1700px] content-start gap-2 p-2 md:h-dvh md:grid-rows-[auto_minmax(0,1fr)] md:content-stretch`}>
    <header className="master-topbar relative z-20 flex flex-wrap items-center justify-between gap-2 border-b border-gold/30 pb-3">
      <div className="flex min-w-0 flex-1 items-center gap-3">
        <details ref={sessionMenu} className="relative shrink-0" onKeyDown={e=>{if(e.key==='Escape'){closeSessionMenu();sessionMenu.current?.querySelector('summary')?.focus()}}}>
          <summary aria-label="Menu da sessão" className={btn+' cursor-pointer list-none !px-3 [&::-webkit-details-marker]:hidden'}><Icon name="menu" size={24}/></summary>
          <div className="absolute left-0 top-full mt-2 grid w-56 gap-2 rounded border border-gold/35 bg-night p-3 shadow-xl">
            <p role="status" className="text-xs text-mist">{saveStatus==='Salvo neste computador'?'Salvo: '+formatDate(s.savedAt):saveStatus}</p>
            <button className={btn+' !justify-start'} onClick={()=>{closeSessionMenu();update({});setNotice('Sessão atualizada.')}}>Salvar agora</button>
            <button className={btn+' !justify-start'} onClick={()=>{closeSessionMenu();update({});go(`/campaigns/${c.id}/history`)}}>Pausar sessão</button>
            <button className={btn+' !justify-start !border-red-400/50'} onClick={()=>{closeSessionMenu();setEnd(true)}}>Encerrar sessão</button>
          </div>
        </details>
        <h1 className="font-display text-2xl leading-tight font-bold break-words xl:text-3xl">{c.name}</h1>
      </div>
      <div className="flex flex-wrap items-center justify-end gap-2">
        <button className={btn} disabled={!scene} title={scene?.name} onClick={()=>publish(false)} aria-label="Publicar cena"><span className="output-command-label">Publicar cena<small>{scene?.name??"Sem cena"}</small></span></button>
        <button className={btn} disabled={!mapResource} title={mapResource?.name} onClick={()=>publish(true)} aria-label="Publicar mapa"><span className="output-command-label">Publicar mapa<small>{mapResource?.name??"Sem mapa"}</small></span></button>
        <details ref={outputsMenu} className="relative" onKeyDown={e=>{if(e.key==='Escape'&&outputsMenu.current){outputsMenu.current.open=false;outputsMenu.current.querySelector('summary')?.focus()}}}>
          <summary className={btn+' cursor-pointer list-none [&::-webkit-details-marker]:hidden'}>Telas <span aria-hidden="true">▾</span></summary>
          <div className="absolute right-0 top-full mt-2 grid w-52 gap-2 rounded border border-gold/35 bg-night p-3 shadow-xl">
            <a href={appPath(`${dest}/presentation`)} target="_blank" rel="noopener" className={btn}>Abrir TV</a><a href={appPath(`${dest}/map`)} target="_blank" rel="noopener" className={btn}>Abrir mapa</a>
            <button className={btn} onClick={()=>publish(false,true)}>Limpar TV</button><button className={btn} onClick={()=>publish(true,true)}>Limpar mapa</button>
            <label className="grid gap-1 text-xs text-mist">Transição<select className={input} aria-label="Transição da publicação" value={transitionOverride??scene?.environment?.transition??'cut'} onChange={e=>setTransitionOverride(e.target.value as SceneTransition)}>{Object.entries(transitionLabels).map(([id,label])=><option key={id} value={id}>{label}</option>)}</select></label>
          </div>
        </details>
        <button className={btn} aria-label="Abrir mixer" aria-expanded={mixerOpen} onClick={()=>{setMixerOpen(v=>!v);setNotice('')}}>Mixer{Object.values(audio.playing).some(Boolean)&&<span className="mixer-indicator" aria-hidden="true"/>}</button>
        <button className={primary+' !min-h-11'} disabled={(!scene&&!mapResource)||activating} onClick={()=>void activate()}><Icon name="star"/>{activating?'Iniciando…':activeScene===(scene?.id??'')+'|'+(mapResource?.id??'')?'Reativar tudo':'Iniciar tudo'}</button>
      </div>
      {mixerOpen&&<MixerFlyout audio={audio} scene={scene} tracks={c.resources.filter(r=>r.category==='Sons e músicas'&&!!r.audioId)} onStart={()=>scene&&void audio.transition(scene)} onClose={()=>setMixerOpen(false)}/>}
    </header>
    <div className={`master-workspace grid min-h-0 gap-3 ${directorPanel&&(directorPanel==='elements'?selected:scene)?'director-panel-open':''} ${scenesCollapsed?'md:grid-cols-[42px_minmax(0,1fr)]':'md:grid-cols-[220px_minmax(0,1fr)]'}`}>
      <aside className={`${panel} !p-2 md:overflow-auto`} aria-label="Cenas e mapas">
        <div className="flex items-center justify-between gap-1">{!scenesCollapsed&&<h2 className="font-display text-xl font-bold">Cenas e mapas</h2>}<button type="button" className={btn+' !min-h-9 !px-2'} title={scenesCollapsed?'Expandir cenas':'Recolher cenas'} aria-label={scenesCollapsed?'Expandir cenas':'Recolher cenas'} aria-expanded={!scenesCollapsed} onClick={()=>setScenesCollapsed(x=>!x)}><Icon name={scenesCollapsed?'arrow':'back'} size={18}/></button></div>
        {!scenesCollapsed&&<><div className="library-tabs">{['Mapa','Cena'].map(m=><button key={m} className={btn} aria-label={m} aria-pressed={mode===m} onClick={()=>{setMode(m);setSearch('');setEditingMap(false)}}>{m==='Mapa'?'Mapas':'Cenas'}</button>)}</div><input className={input+" my-3"} aria-label="Pesquisar cenas e mapas" placeholder="Nome ou código…" value={search} onChange={e=>setSearch(e.target.value)}/>{mode==='Mapa'&&<div className="map-scopes">{(['all','world','region','local'] as const).map(k=><button key={k} className={scope===k?'chosen':''} aria-label={k==='all'?'Todos os mapas':mapScopes[k]} onClick={()=>setScope(k)}>{k==='all'?'Todos':k==='world'?'Mundo':k==='region'?'Regiões':'Locais'}</button>)}</div>}<SceneDirectory key={mode+scope} scenes={library} selected={selected?.id??''} search={search} scope={mode==='Mapa'&&scope!=='all'?scope:undefined} onSelect={selectResource} render={item=><button className={btn+' w-full !justify-start text-left'} key={item.id} aria-pressed={item.id===selected?.id} onClick={()=>selectResource(item.id)}><span className="scene-choice"><Art src={mode==='Mapa'?sceneMap(item):sceneBackground(item)} className="scene-thumb"/><span><span className="scene-code">{item.code}</span><strong>{item.name}</strong>{mode==='Mapa'&&<small className="scene-code">{mapScopes[mapScopeOf(item)]}{maps.some(r=>r.parentSceneId===item.id)?' · ▸':''}</small>}</span></span></button>}/>{!library.length&&<Link className={btn} to={`/campaigns/${c.id}/configure`}>Adicionar {mode==='Mapa'?'mapa':'cena'}</Link>}</>}

      </aside>
      <div className="master-stage grid min-h-0 min-w-0 gap-2 md:flex md:flex-col">
      <section className="master-preview relative isolate flex min-h-48 flex-col overflow-hidden rounded-sm border border-gold/35 bg-ink md:min-h-0 md:flex-1">
        
        <div className="preview-toolbar flex items-center gap-2 bg-night/90 p-2"><div className="mr-auto min-w-0"><span className="preview-label">{mode==='Mapa'?'PROJETOR':'TV'} · PRÉVIA</span><h2 className="preview-name">{selected?.name??'Selecione um recurso'}</h2></div>{mode==='Mapa'&&floors.length>1&&<select aria-label="Andar do mapa" className={input+' !w-auto'} value={mapResource?.id} onChange={e=>selectResource(e.target.value)}>{floors.map(r=><option key={r.id} value={r.id}>{r.mapFloor}</option>)}</select>}{scene&&<><button className={btn} aria-pressed={directorPanel==='script'} onClick={()=>setDirectorPanel(v=>v==='script'?undefined:'script')}><Icon name="book" size={16}/>Roteiro</button><button className={btn} aria-pressed={directorPanel==='cast'} onClick={()=>{setDirectorPanel(v=>v==='cast'?undefined:'cast');setMode('Cena')}}><Icon name="people" size={16}/>Personagens{sceneNpcs.length>0&&<span className="cast-badge">{sceneNpcs.length}</span>}</button></>}{selected&&<button className={btn} aria-pressed={directorPanel==='elements'} onClick={openElements}>Elementos</button>}{selected&&<details className="stage-tool-menu"><summary className={btn+' cursor-pointer list-none'}>Ferramentas ▾</summary><div className="stage-tool-options"><button className={btn} onClick={e=>{e.currentTarget.closest('details')!.open=false;if(directorPanel==='elements')setDirectorPanel(undefined);setStageMenu(stageMenu==='atmosphere'?undefined:'atmosphere');setBrush(undefined);setPinDestination('');setPlaceLayerId('');setUvttMode(undefined)}}>Atmosfera</button>{mode==='Mapa'&&<><button className={btn} onClick={e=>{e.currentTarget.closest('details')!.open=false;if(directorPanel==='elements')setDirectorPanel(undefined);setStageMenu(stageMenu==='map'?undefined:'map');setBrush(undefined);setPinDestination('');setPlaceLayerId('');setUvttMode(undefined)}}>Névoa / escala</button><button className={btn} onClick={e=>{e.currentTarget.closest('details')!.open=false;if(directorPanel==='elements')setDirectorPanel(undefined);setUvttMode(undefined);setEditingMap(!editingMap)}}>{editingMap?'Concluir ajuste':'Ajustar mesa'}</button></>}</div></details>}{(stageMenu||editingMap)&&<button className={btn} onClick={()=>{setStageMenu(undefined);setEditingMap(false);setBrush(undefined);setPinDestination('');setPlaceLayerId('');setUvttMode(undefined)}}>Concluir</button>}</div>
        {stageMenu==='atmosphere'&&selected&&<StageControls map={mode==='Mapa'} value={mode==='Mapa'?mapProfile:tvProfile} onChange={v=>mode==='Mapa'?setLayout({...layout,mapVisual:v}):setSceneLayout({...sceneLayout,tvVisual:v})}/>}
        {mode==='Mapa'&&mapResource&&stageMenu==='map'&&<MapTools key={mapResource.id} layout={layout} change={setLayout} brush={brush} setBrush={setBrush} brushSize={brushSize} setBrushSize={setBrushSize} player={playerView} setPlayer={setPlayerView} scenes={maps.filter(x=>x.id!==mapResource.id)} pinDestination={pinDestination} setPinDestination={setPinDestination} placeLayerId={placeLayerId} setPlaceLayerId={setPlaceLayerId} uvtt={mapResource.mapUvtt} uvttMode={uvttMode} setUvttMode={setUvttMode} pendingRoom={pendingRoom} confirmRoom={()=>{if(pendingRoom){setPreviousFog(layout.fog??clearFog);setLayout({...layout,fog:pendingRoom.mask});setUvttMode('doors')}}} previous={previousFog} setPrevious={setPreviousFog} onSavePins={()=>{change({...game,campaigns:game.campaigns.map(camp=>camp.id===c.id?{...camp,resources:camp.resources.map(r=>r.id===mapResource.id?{...r,mapPins:layout.pins??[],mapRoutes:layout.routes??[],mapLayers:layout.layers??[]}:r)}:camp)});setNotice('Configuração de mapa salva.')}}/>}
        {mode==='Mapa'&&mapResource&&<div className="relative flex-1 min-h-0"><TacticalMap key={mapResource.id} src={sceneMap(mapResource)} video={mapResource.mapVideo} profile={mapProfile} fallback={['taverna','floresta','ruinas'].includes(mapResource.id)?<MapArt scene={mapResource.id}/>:<div className="grid h-full place-items-center text-mist">Nenhum mapa configurado</div>} layout={layout} heroes={[]} stageOnly elements={composition(mapElements,assets)} elementEditing={directorPanel==='elements'} elementSelected={elementSelected} selectElement={setElementSelected} addElement={addElement} moveElement={moveElement} uvtt={mapResource.mapUvtt} uvttMode={uvttMode} previewFog={pendingRoom?.mask} onRegion={(x,y)=>{if(mapResource.mapUvtt)setPendingRoom(revealRegion(mapResource.mapUvtt,layout.portalStates,layout.fog??clearFog,x,y))}} onChange={setLayout} editing={editingMap&&!brush} brush={brush} brushSize={brushSize} gm={!playerView} master camera={camera} onCamera={setCamera} onPublishCamera={view=>{setLayout({...layout,publicCamera:view});setNotice(outputs().map?.sceneId===mapResource.id?'Enquadramento enviado.':'Enquadramento preparado para este mapa.')}} placeLayer={placeLayerId?(x,y)=>{setLayout({...layout,layers:layout.layers?.map(l=>l.id===placeLayerId?{...l,x,y}:l)});setPlaceLayerId('')}:undefined} onStrokeStart={()=>setPreviousFog(layout.fog??clearFog)} onPin={id=>{if(!brush&&!pinDestination&&maps.some(x=>x.id===id)){update({mapScene:id});setScope('all')}}} placePin={pinDestination?(x,y)=>{const target=maps.find(r=>r.id===pinDestination);if(target){setLayout({...layout,pins:[...(layout.pins??[]),{id:uid(),sceneId:target.id,label:target.name,x,y,visible:false}]});setPinDestination('');setPlaceLayerId('');setUvttMode(undefined)}}:undefined}/></div>}
        {mode==='Cena'&&scene&&<div className="scene-director-canvas relative isolate flex-1 min-h-0"><div className="scene-director-frame"><StageMedia image={sceneBackground(scene)??c.cover} video={scene.backgroundVideo} profile={tvProfile} fit="cover"/><SceneCast characters={sceneNpcs}/><StageElements data={composition(sceneElements,assets)} edit={directorPanel==='elements'} selected={elementSelected} select={setElementSelected} add={addElement} move={moveElement}/></div></div>}
      </section>
      </div>
      {directorPanel==='elements'&&selected?<aside className="director-side-panel" aria-label="Biblioteca de elementos"><div className="director-panel-header"><h2>Elementos</h2><button className={btn} aria-label="Fechar painel" onClick={()=>setDirectorPanel(undefined)}><Icon name="cross" size={18}/></button></div><ElementPanel key={mode+selected.id} assets={assets} items={currentElements} selected={elementSelected} select={setElementSelected} add={addElement} change={setElements} save={saveElements} publish={()=>publish(mode==='Mapa')} map={mode==='Mapa'}/></aside>:directorPanel&&scene&&<aside className="director-side-panel" aria-label={directorPanel==='cast'?'Controle de personagens':'Roteiro privado'}><div className="director-panel-header"><h2>{directorPanel==='cast'?'Personagens':'Roteiro'}</h2><button className={btn} aria-label="Fechar painel" onClick={()=>setDirectorPanel(undefined)}><Icon name="cross" size={18}/></button></div>{directorPanel==='cast'?<CastPanel key={scene.id} characters={characters} cues={cues} onChange={setCues} onApply={applyCast} live={outputs().tv?.sceneId===scene.id}/>:<ScriptPanel key={scene.id} scene={scene} onSave={saveScript}/>}</aside>}
    </div>
    {notice&&<div role="status" className="publication-event"><span>{notice}</span><button className="rounded px-2 text-mist hover:text-parchment" aria-label="Dispensar aviso" onClick={()=>setNotice('')}>×</button></div>}
    {end && <Modal title="Encerrar a sessão?" close={() => setEnd(false)}><p className="mb-4 text-mist">O capítulo será preservado no histórico.</p><button className={primary} onClick={() => { update({ ended: true }); go(`/campaigns/${c.id}/history`) }}>Encerrar e salvar</button></Modal>}
  </main>
}

function PrivateApp({ path }: { path: string }) {
  const {game,change,ready,status,failure,retry}=useWorkbench()
  useEffect(() => {
    document.documentElement.style.fontSize = game.settings.large ? '18px' : ''
    return () => { document.documentElement.style.fontSize = '' }
  }, [game.settings.large])
  const [, section, id, page, detail] = path.split('/')
  const campaign = section === 'campaigns' ? game.campaigns.find(c => c.id === id) : undefined
  const session = section === 'session' ? game.sessions.find(s => s.id === id) : undefined
  const sessionCampaign = game.campaigns.find(c => c.id === session?.campaignId)
  const updateCampaign = (c: Campaign) => change({ ...game, campaigns: game.campaigns.map(old => old.id === c.id ? c : old) })
  let view: ReactNode
  if (!section) view = <Home reduced={game.settings.reduced} />
  else if (section === 'play') view = <Play game={game} change={change} />
  else if (section === 'campaigns' && !id) view = <Campaigns game={game} change={change} />
  else if (campaign && !page) view = <CampaignView campaign={campaign} game={game} change={change} />
  else if (campaign && page === 'heroes') view = <Heroes c={campaign} heroId={detail} update={updateCampaign} />
  else if (campaign && page === 'configure' && detail==='new') { const requested=new URLSearchParams(location.search).get('categoria');const category=requested&&genres.includes(requested)&&!['Heróis','Informações da campanha'].includes(requested)?requested:'Cenas e mapas'; view=<ResourceDetail c={campaign} r={{id:uid(),name:'',category,description:''}} update={updateCampaign}/> }
  else if (campaign && page === 'configure' && detail && campaign.resources.some(r=>r.id===detail)) view=<ResourceDetail c={campaign} r={campaign.resources.find(r=>r.id===detail)!} update={updateCampaign}/>
  else if (campaign && page === 'configure') view = <Resources game={game} change={change} c={campaign} />
  else if (campaign && page === 'history') view = <History c={campaign} game={game} change={change} />
  else if (session && sessionCampaign && !session.ended && page === 'master') view = <Master key={session.id} s={session} c={sessionCampaign} game={game} change={change} saveStatus={status} />
  else if (section === 'library') view = <Resources game={game} change={change} />
  else if (section === 'settings') view = <SettingsView game={game} change={change} />
  else view = <Shell title="Trilha não encontrada"><Empty>Este capítulo não existe no banco local ou foi encerrado. <Link className={`${btn} mt-3`} to="/">Voltar ao início</Link></Empty></Shell>
  if(!ready)return <main className="grid min-h-dvh place-items-center px-6"><div className={panel}><h1 className="font-display text-3xl">Bebox RPG</h1><p className="my-4" role="status">{status}</p>{failure&&<button className={primary} onClick={retry}>Tentar novamente</button>}</div></main>
  return <>{failure&&<div role="alert" className="flex flex-wrap items-center justify-center gap-2 border-b border-gold bg-[#583b24] p-3 text-parchment">{status}<button className={btn} onClick={retry}>Tentar salvar</button><button className={btn} onClick={()=>download('rascunho-bebox',game)}>Exportar rascunho</button></div>}{!failure&&path!=='/'&&!(section==='session'&&page==='master')&&<span role="status" className="fixed top-1 right-1 z-50 rounded border border-line bg-night/95 px-2 py-1 text-[10px] text-mist pointer-events-none">{status}</span>}<div key={path}>{view}</div></>
}
export default function App() {
  const [locationKey, setLocation] = useState(() => location.pathname + location.search)
  useEffect(() => {
    const route = () => setLocation(location.pathname + location.search)
    window.addEventListener('popstate', route)
    return () => window.removeEventListener('popstate', route)
  }, [])
  const firstRoute = useRef(locationKey)
  useEffect(() => {
    if (firstRoute.current === locationKey) return
    firstRoute.current = locationKey
    const heading = document.querySelector('main h1') as HTMLElement | null
    heading?.setAttribute('tabindex', '-1')
    heading?.focus({ preventScroll: true })
  }, [locationKey])
  const go = (to: string) => {
    if (to === locationKey) return
    history.pushState({}, '', appPath(to))
    setLocation(appPath(to))
    window.scrollTo(0, 0)
  }
  const path = locationKey.split('?')[0].replace(/^\/game(?=\/|$)/, '').replace(/\/+$/, '') || '/'
  const match = path.match(/^\/session\/([^/]+)\/(map|presentation)$/)
  return <navContext.Provider value={go}>{match ? <PublicScreen key={path} id={match[1]} map={match[2] === 'map'} /> : <PrivateApp path={path} />}</navContext.Provider>
}
