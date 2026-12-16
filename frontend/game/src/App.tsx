import { createContext, useContext, useEffect, useRef, useState } from 'react'
import type { ReactNode } from 'react'
import { art, sceneArt, download, formatDate, gameStorage, genres, libraryGenres, newCampaign, newHero, parseCampaign, parseGame, presentationKey, uid } from './game'
import type { Campaign, Game, Hero, PublicPresentation, Resource, Session } from './game'

const icons: Record<string, ReactNode> = {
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
function Modal({ title, children, close }: { title: string; children: ReactNode; close: () => void }) {
  const ref = useRef<HTMLDialogElement>(null)
  useEffect(() => { const dialog = ref.current; dialog?.showModal(); return () => dialog?.close() }, [])
  return <dialog ref={ref} aria-labelledby="modal-title" onCancel={e => { e.preventDefault(); close() }} className="m-auto max-h-[85dvh] w-[min(92vw,36rem)] overflow-y-auto rounded-md border border-gold/50 bg-ink p-5 text-parchment shadow-2xl backdrop:bg-black/75 sm:p-7">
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
  { name: 'Organizar', detail: 'Prepare o seu mundo', icon: 'book', path: '/library' },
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
        {closed ? <div className={panel}><h2 className="mb-2 font-display text-2xl">Até a próxima aventura</h2><p className="mb-4 text-mist">Suas crônicas continuam neste navegador.</p><button className={primary} onClick={() => { setClosed(false); setFocus(0) }}>Voltar ao menu</button></div> :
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
            <button className={`flex min-h-11 items-center gap-3.5 border px-3.5 text-left transition-colors ${focus === 4 ? 'border-gold/90 bg-[#534128e8]' : 'border-[#b1bea92e] bg-[#0a1924d9]'}`} onFocus={() => setFocus(4)} onMouseEnter={() => setFocus(4)} onClick={() => setExit(true)}><span className="grid size-[34px] shrink-0 place-items-center text-gold"><Icon name="door" size={19} /></span><span className="font-display text-[21px] leading-tight font-bold">Sair</span></button>
          </nav>}
      </section>
    </div>
    <footer className="flex min-h-22 flex-wrap items-center justify-between gap-3 py-5 text-sm text-parchment">
      <div className="flex items-center gap-2 text-[#e4d8ba]"><span className="text-gold"><Icon name="star" size={14} /></span> Bebox RPG <span className="mx-1 text-gold">·</span> v0.2</div>
      <div className="hidden items-center gap-3 border-r border-gold/70 bg-night/75 py-1.5 pr-4 pl-3 sm:flex"><span className="text-gold"><Icon name="pin" size={17} /></span><div><p className="text-xs font-semibold tracking-[.18em] text-gold uppercase">Nos confins do reino</p><p className="font-display text-[19px] leading-tight font-bold">O Vale Estelar</p></div></div>
    </footer>
    {exit && <Modal title="Sair do Bebox?" close={() => setExit(false)}><p className="mb-5 text-mist">As alterações salvas continuarão neste navegador. Você poderá fechar a aba com segurança.</p><div className="flex justify-end gap-2"><button className={btn} onClick={() => setExit(false)}>Cancelar</button><button className={primary} onClick={() => { setExit(false); setClosed(true) }}>Encerrar menu</button></div></Modal>}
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
    <Field label="Capa personalizada"><input className={input} type="file" accept="image/*" onChange={async e => { const f = e.target.files?.[0]; if (!f) return; if (f.size > 900_000) { e.target.setCustomValidity('Escolha uma imagem com até 900 KB.'); e.target.reportValidity(); return } e.target.setCustomValidity(''); const reader = new FileReader(); reader.onload = () => set(prev => ({ ...prev, cover: String(reader.result) })); reader.readAsDataURL(f) }} /></Field>
    <button className={`${primary} justify-self-end`}>Salvar campanha</button>
  </form>
}
function Campaigns({ game, change }: { game: Game; change: (g: Game) => void }) {
  const [archived, setArchived] = useState(false)
  const [edit, setEdit] = useState<Campaign>()
  const [message, setMessage] = useState('')
  const go = useContext(navContext)
  const shown = game.campaigns.filter(c => c.archived === archived)
  return <Shell title="Campanhas" sub="Planejamento local · demonstração" actions={<div className="flex flex-wrap gap-2"><button className={btn} aria-pressed={archived} onClick={() => setArchived(!archived)}>{archived ? 'Ver campanhas ativas' : 'Ver arquivadas'}</button><label className={`${btn} cursor-pointer focus-within:outline-2 focus-within:outline-gold`}>Importar<input className="sr-only" aria-label="Importar campanha JSON" type="file" accept=".json" onChange={async e => { const f = e.target.files?.[0]; e.target.value = ''; if (!f) return; try { const c = parseCampaign(JSON.parse(await f.text())); change({ ...game, campaigns: [...game.campaigns, { ...c, archived: false, id: uid() }] }); setArchived(false); setMessage('Campanha importada.') } catch { setMessage('Não foi possível importar. Selecione um arquivo de campanha do Bebox.') } }} /></label></div>}>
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
  return <Shell title={c.name} sub={c.archived ? 'Campanha arquivada' : 'Planejamento local'} back="/campaigns">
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
    {confirm && <Modal title="Excluir campanha?" close={() => setConfirm(false)}><p className="mb-5 text-mist">A crônica e suas sessões serão removidas deste navegador. Exporte um backup antes se quiser preservá-las.</p><div className="flex justify-end gap-2"><button className={btn} onClick={() => setConfirm(false)}>Cancelar</button><button className={primary} onClick={() => { for (const session of game.sessions.filter(s => s.campaignId === c.id)) { try { localStorage.removeItem(presentationKey(session.id)); localStorage.removeItem(presentationKey(`${session.id}-map`)) } catch { /* storage may be unavailable */ } } change({ ...game, campaigns: game.campaigns.filter(item => item.id !== c.id), sessions: game.sessions.filter(s => s.campaignId !== c.id) }); go('/campaigns') }}>Excluir campanha</button></div></Modal>}
  </Shell>
}

const heroTabs = ['Visão geral', 'História', 'Personalidade', 'Atributos', 'Saúde e recursos', 'Proezas e habilidades', 'Magias', 'Equipamentos', 'Inventário', 'Armas', 'Condições e efeitos', 'Transformações', 'Experiência e evolução', 'Relacionamentos', 'Histórico pessoal', 'Anotações']
function HeroForm({ hero, onSave }: { hero: Hero; onSave: (h: Hero) => void }) {
  const [value, set] = useState(hero)
  return <form className="grid gap-4" onSubmit={e => { e.preventDefault(); if (value.name.trim()) onSave({ ...value, name: value.name.trim() }) }}>
    <Field label="Nome"><input required className={input} value={value.name} onChange={e => set({ ...value, name: e.target.value })} /></Field>
    <Field label="Título ou papel na aventura"><input className={input} value={value.role} onChange={e => set({ ...value, role: e.target.value })} /></Field>
    <Field label="História"><textarea className={input} rows={3} value={value.story} onChange={e => set({ ...value, story: e.target.value })} /></Field>
    <Field label="Ilustração"><input className={input} type="file" accept="image/*" onChange={e => { const f = e.target.files?.[0]; if (!f) return; if (f.size > 900_000) { e.target.setCustomValidity('Escolha uma imagem com até 900 KB.'); e.target.reportValidity(); return } e.target.setCustomValidity(''); const r = new FileReader(); r.onload = () => set(prev => ({ ...prev, art: String(r.result) })); r.readAsDataURL(f) }} /></Field>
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
    {hero ? <div className="grid items-start gap-5 md:grid-cols-[2fr_minmax(230px,1fr)]">
      <div className="overflow-hidden rounded-sm border border-gold/40 bg-ink md:order-2"><Art src={hero.art} alt={`Ilustração de ${hero.name}`} className="h-[min(65dvh,560px)] w-full bg-night object-contain" /></div>
      <section className={panel}>
        <label className="mb-5 flex flex-wrap items-center gap-3 text-sm text-gold">Seção da ficha <select className={`${input} max-w-xs`} value={tab} onChange={e => setTab(e.target.value)}>{heroTabs.map(t => <option key={t}>{t}</option>)}</select></label>
        <h2 className="mb-4 font-display text-3xl font-bold">{tab}</h2>
        {tab === 'Visão geral' ? <><p className="font-display text-xl text-gold">{hero.role || 'Viajante'}</p><p className="mt-2 max-w-prose text-mist">{hero.story || 'A história deste herói ainda está em branco.'}</p><button className={`${btn} mt-5`} onClick={() => setTab('Saúde e recursos')}>Saúde: {hero.current} / {hero.max}</button>{hero.hidden && <p className="mt-3 text-sm text-gold">Oculto na seleção de heróis.</p>}</> :
          tab === 'Saúde e recursos' ? <><div className="mb-5 grid grid-cols-2 gap-3"><Field label="Saúde atual"><input type="number" min={0} max={hero.max} className={input} value={hero.current} onChange={e => setHero({ ...hero, current: Math.max(0, Math.min(hero.max, Number(e.target.value))) })} /></Field><Field label="Saúde máxima"><input type="number" min={1} className={input} value={hero.max} onChange={e => { const max = Math.max(1, Number(e.target.value)); setHero({ ...hero, max, current: Math.min(max, hero.current) }) }} /></Field></div><Field label="Recursos personalizados"><textarea rows={3} className={input} value={hero.fields[tab] ?? ''} onChange={e => setHero({ ...hero, fields: { ...hero.fields, [tab]: e.target.value } })} /></Field></> :
          <Field label={tab === 'História' ? 'História do herói' : 'Registros da mesa'}><textarea rows={8} className={input} placeholder="Preencha de acordo com as regras da sua mesa." value={tab === 'História' ? hero.story : tab === 'Anotações' ? hero.notes : hero.fields[tab] ?? ''} onChange={e => setHero(tab === 'História' ? { ...hero, story: e.target.value } : tab === 'Anotações' ? { ...hero, notes: e.target.value } : { ...hero, fields: { ...hero.fields, [tab]: e.target.value } })} /></Field>}
      </section>
    </div> : cards.length ? <div className="grid grid-cols-2 gap-4 md:grid-cols-4">{cards.map(h => <Link key={h.id} to={`${base}/${h.id}`} className="group relative isolate flex min-h-[260px] flex-col justify-end overflow-hidden rounded-sm border border-gold/40 bg-ink transition hover:-translate-y-1 hover:border-gold sm:min-h-[450px]">
      <Art src={h.art} className="absolute inset-0 -z-20 size-full object-cover object-center md:object-contain" />
      <div className="absolute inset-0 -z-10 bg-[linear-gradient(0deg,#08141efb,#08141ea0_28%,transparent_55%)]" />
      <div className="p-3 sm:p-5"><p className="text-sm text-gold">{h.hidden ? 'Oculto' : h.current ? 'Em aventura' : 'Sem saúde'}</p><h2 className="font-display text-3xl leading-none font-bold break-words sm:text-4xl">{h.name}</h2><p className="mt-1 text-sm text-parchment">{h.role}</p></div>
    </Link>)}</div> : <Empty>Nenhum herói à vista. Adicione alguém à aventura.</Empty>}
    {edit && <Modal title={edit.name ? 'Editar herói' : 'Novo herói'} close={() => setEdit(undefined)}><HeroForm hero={edit} onSave={h => { setHero(h); setEdit(undefined); if (!hero) go(`${base}/${h.id}`) }} /></Modal>}
  </Shell>
}

function ResourceForm({ resource, categories, onSave }: { resource: Resource; categories: string[]; onSave: (r: Resource) => void }) {
  const [r, set] = useState(resource)
  return <form className="grid gap-4" onSubmit={e => { e.preventDefault(); if (r.name.trim()) onSave({ ...r, name: r.name.trim() }) }}>
    <Field label="Nome"><input className={input} required value={r.name} onChange={e => set({ ...r, name: e.target.value })} /></Field>
    <Field label="Categoria"><select className={input} value={r.category} onChange={e => set({ ...r, category: e.target.value })}>{categories.map(cat => <option key={cat}>{cat}</option>)}</select></Field>
    <Field label="Descrição"><textarea className={input} rows={5} value={r.description} onChange={e => set({ ...r, description: e.target.value })} /></Field>
    {r.category === 'Cenas e mapas' && <div className="grid gap-3 sm:grid-cols-2">{([['background','Cenário para TV'],['map','Mapa para projetor']] as const).map(([key,label]) => <div key={key} className="min-w-0 rounded-sm border border-line p-2"><Art src={r[key]} className="h-32 w-full object-contain" alt={label}/><Field label={label}><input type="file" accept="image/png,image/jpeg,image/webp" className="w-full text-xs" onChange={e => {const file=e.target.files?.[0]; if (!file) return; if (file.size>700000) {e.target.setCustomValidity('Imagem deve ter até 700 KB.');e.target.reportValidity();return} e.target.setCustomValidity('');const reader=new FileReader();reader.onload=()=>set(old=>({...old,[key]:String(reader.result)}));reader.readAsDataURL(file)}}/></Field>{r[key] && <button type="button" className={btn} onClick={()=>set(old=>({...old,[key]:undefined}))}>Remover imagem</button>}</div>)}</div>}

    <button className={`${primary} justify-self-end`}>Salvar recurso</button>
  </form>
}
function Resources({ game, change, c }: { game: Game; change: (g: Game) => void; c?: Campaign }) {
  const cats = c ? genres : libraryGenres
  const [cat, setCat] = useState(c ? cats[0] : 'Todos')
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
  const matches = entries.filter(r => (cat === 'Todos' || r.category === cat) && (!fav || r.favorite) && `${r.name} ${r.description}`.toLocaleLowerCase().includes(search.trim().toLocaleLowerCase()))
  return <Shell title={c ? 'Configurar campanha' : 'Organizar'} sub={c ? c.name + ' · planejamento local' : 'Biblioteca local de recursos'} back={c ? `/campaigns/${c.id}` : '/'}>
    <div className={`grid items-start gap-5 ${c ? 'md:grid-cols-[230px_minmax(0,1fr)]' : ''}`}>
      {c && <nav aria-label="Categorias da campanha" className="grid grid-cols-2 gap-1 rounded-sm border border-line bg-ink/90 p-2 md:grid-cols-1">{cats.map(item => <button key={item} aria-pressed={cat === item} onClick={() => setCat(item)} className={`min-h-11 rounded-sm px-3 text-left text-sm ${cat === item ? 'bg-[#483923] text-[#ffe2a7]' : 'text-mist hover:bg-night'}`}>{item}</button>)}</nav>}
      <section className="min-w-0">
        {c && cat === 'Informações da campanha' ? <div className={panel}><h2 className="font-display text-3xl font-bold">{c.name}</h2><p className="my-3 text-mist">{c.description || 'Sem descrição.'}</p><p className="mb-4 text-gold">{c.system}</p><button className={primary} onClick={() => setEditCampaign(true)}>Editar informações</button></div> :
          c && cat === 'Heróis' ? <div className={panel}><h2 className="font-display text-3xl font-bold">Elenco da aventura</h2><p className="my-3 text-mist">{c.heroes.filter(h => !h.hidden).length} heróis na seleção.</p><Link to={`/campaigns/${c.id}/heroes`} className={primary}>Abrir heróis</Link></div> :
            <>
              <div className="mb-4 flex flex-wrap items-end gap-3">
                <div className="min-w-36 flex-1"><Field label="Buscar recurso"><input type="search" className={input} placeholder="Nome ou descrição" value={search} onChange={e => setSearch(e.target.value)} /></Field></div>
                {!c && <Field label="Categoria"><select className={input} value={cat} onChange={e => setCat(e.target.value)}>{['Todos', ...cats].map(item => <option key={item}>{item}</option>)}</select></Field>}
                <button className={btn} aria-pressed={fav} onClick={() => setFav(!fav)}><Icon name="star" size={16} />{fav ? 'Mostrar todos' : 'Favoritos'}</button>
                <button className={primary} onClick={() => setEdit({ id: uid(), name: '', description: '', category: cat === 'Todos' ? cats[0] : cat })}>Novo recurso</button>
              </div>
              {matches.length ? <div className={cat === 'Documentos' ? 'grid gap-3' : 'grid gap-3 lg:grid-cols-2'}>{matches.map(r => <article key={r.id} className={`${panel} flex flex-col`}>
                {r.category === 'Cenas e mapas' && <div className="relative mb-4"><Art src={sceneBackground(r)} className="aspect-[2/1] w-full rounded-sm border border-line object-cover" />{sceneMap(r)&&<Art src={sceneMap(r)} className="absolute right-2 bottom-2 h-[42%] w-[30%] rounded-sm border-2 border-gold object-cover" alt="Mapa associado"/>}</div>}
                <div className="mb-2 flex items-start justify-between gap-2"><div className="min-w-0"><p className="text-sm text-gold">{r.category}</p><h2 className="font-display text-2xl leading-tight font-bold break-words">{r.name}</h2></div><button className={`${btn} !px-3 ${r.favorite ? '!bg-[#483923] !text-gold' : ''}`} aria-pressed={!!r.favorite} aria-label={r.favorite ? `Remover ${r.name} dos favoritos` : `Favoritar ${r.name}`} onClick={() => setEntries(entries.map(item => item.id === r.id ? { ...item, favorite: !item.favorite } : item))}><Icon name="star" size={17} /></button></div>
                <p className="mb-4 flex-1 whitespace-pre-wrap break-words text-mist">{r.description || 'Sem descrição.'}</p>
                <div className="flex flex-wrap gap-2"><button className={btn} onClick={() => setEdit(r)}>Editar</button><button className={btn} onClick={() => setEdit({ ...r, id: uid(), name: `${r.name} — cópia` })}>Duplicar</button>{!c && <button className={btn} onClick={() => { setTarget(game.campaigns.find(item => !item.archived)?.id ?? ''); setShare(r) }}>Adicionar à campanha</button>}</div>
              </article>)}</div> : <Empty>{search || fav ? 'Nenhum recurso corresponde aos filtros.' : 'Nenhum recurso nesta categoria.'}</Empty>}
            </>}
        {notice && <p className="mt-4 text-gold" role="status">{notice}</p>}
      </section>
    </div>
    {edit && <Modal title={edit.name ? 'Editar recurso' : 'Novo recurso'} close={() => setEdit(undefined)}><ResourceForm resource={edit} categories={cats.filter(item => !c || !['Informações da campanha', 'Heróis'].includes(item))} onSave={r => { setEntries(entries.some(item => item.id === r.id) ? entries.map(item => item.id === r.id ? r : item) : [...entries, r]); if (cat !== 'Todos') setCat(r.category); setEdit(undefined) }} /></Modal>}
    {c && editCampaign && <Modal title="Informações da campanha" close={() => setEditCampaign(false)}><CampaignForm value={c} submit={value => { updateCampaign(value); setEditCampaign(false) }} /></Modal>}
    {share && <Modal title="Adicionar à campanha" close={() => setShare(undefined)}>
      {target ? <form className="grid gap-4" onSubmit={e => { e.preventDefault(); const campaign = game.campaigns.find(item => item.id === target); if (campaign) { updateCampaign({ ...campaign, resources: [...campaign.resources, { ...share, id: uid() }] }); setNotice(`Recurso adicionado a ${campaign.name}.`) } setShare(undefined) }}><Field label="Campanha"><select className={input} value={target} onChange={e => setTarget(e.target.value)}>{game.campaigns.filter(item => !item.archived).map(item => <option key={item.id} value={item.id}>{item.name}</option>)}</select></Field><button className={primary}>Adicionar {share.name}</button></form> : <Link to="/campaigns" className={btn}>Crie ou restaure uma campanha primeiro</Link>}
    </Modal>}
  </Shell>
}

const tableModes = ['Tela única', 'Mapas impressos', 'Notebook e TV', 'Notebook, TV e projetor']
const settingsTabs = ['Interface', 'Dispositivos e telas', 'Áudio', 'Iluminação', 'Inteligência artificial', 'Dados']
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
      {tab === 'Iluminação' && <p className="text-mist">Nenhum controlador conectado. A sessão pode ser jogada sem fita LED.</p>}
      {tab === 'Inteligência artificial' && <><Field label="Modo de mestragem preferido"><select className={input} value={game.settings.mode} onChange={e => save('mode', e.target.value)}>{['Mestre manual', 'Mestre assistido por IA', 'Mestre IA'].map(m => <option key={m}>{m}</option>)}</select></Field><label className="flex min-h-11 items-center gap-3"><input type="checkbox" className="size-5 accent-gold" checked={game.settings.spoilers} onChange={e => save('spoilers', e.target.checked)} /> Ocultar anotações privadas na mesa</label><p className="text-mist">Preferências locais. A demonstração não está conectada a um serviço de IA.</p></>}
      {tab === 'Dados' && <><p className="text-mist">Campanhas e sessões ficam neste navegador. Exporte um backup antes de limpar os dados do site ou trocar de computador.</p><div className="flex flex-wrap gap-2"><button className={btn} onClick={() => download('backup-bebox', game)}>Exportar backup</button><label className={`${btn} cursor-pointer focus-within:outline-2 focus-within:outline-gold`}>Restaurar backup<input className="sr-only" aria-label="Restaurar backup JSON" type="file" accept=".json" onChange={async e => { const f = e.target.files?.[0]; e.target.value = ''; if (!f) return; try { setRestore(parseGame(await f.text())) } catch { setNotice('Arquivo inválido. Selecione um backup JSON do Bebox.') } }} /></label></div></>}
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

function Play({ game, change }: { game: Game; change: (g: Game) => void }) {
  const go = useContext(navContext)
  const preferred = new URLSearchParams(location.search).get('campanha')
  const active = game.campaigns.filter(c => !c.archived)
  const [campaignId, setCampaignId] = useState(active.find(c => c.id === preferred)?.id ?? active[0]?.id ?? '')
  const [setup, setSetup] = useState<{ c: Campaign; s?: Session }>()
  const [loads, setLoads] = useState(false)
  const [table, setTable] = useState(game.settings.table)
  const [notice, setNotice] = useState('')
  const c = active.find(item => item.id === campaignId)
  const saved = game.sessions.filter(s => active.some(item => item.id === s.campaignId) && !s.ended)
  const last = saved.find(s => !preferred || s.campaignId === c?.id)
  const lastCampaign = active.find(item => item.id === last?.campaignId)
  const demo = active.find(item => item.id === 'vale-estelar')
  function launch() {
    if (!setup) return
    const existing = setup.s
    const number = Math.max(0, ...game.sessions.filter(s => s.campaignId === setup.c.id).map(s => s.number)) + 1
    const s: Session = existing ? { ...existing, savedAt: new Date().toISOString() } : {
      id: uid(), campaignId: setup.c.id, number, title: `Capítulo ${number}`, scene: setup.c.resources.find(r => r.category === 'Cenas e mapas')?.id ?? '', savedAt: new Date().toISOString(), notes: '',
    }
    change({ ...game, settings: { ...game.settings, table }, sessions: [s, ...game.sessions.filter(old => old.id !== s.id)] })
    go(`/session/${s.id}/master`)
  }
  return <Shell title="Jogar" sub="Mesa presencial" back={c && preferred ? `/campaigns/${c.id}` : '/'}>
    <div className="mb-5 flex flex-wrap items-center justify-between gap-3 rounded-sm border border-gold/60 bg-ink p-4"><div><h2 className="font-display text-2xl font-bold">Mesa conectada ao motor RPG</h2><p className="text-sm text-mist">Sessão real, ações, combate, dados e saídas do servidor local.</p></div><div className="flex flex-wrap gap-2"><a href="/operator/desk" className={primary}>Abrir mesa real →</a><a href="/studio" className={btn}>Preparar campanha real</a></div></div>
    <p className="mb-3 text-sm text-gold">Abaixo: bancada de demonstração e planejamento local (não envia dados ao motor).</p>
    {c ? <div className="grid items-start gap-5 lg:grid-cols-[1.4fr_1fr]">
      <div className="relative isolate flex min-h-[340px] flex-col justify-end overflow-hidden rounded-sm border border-gold/40 bg-ink p-6 sm:p-8">
        <Art src={lastCampaign?.cover ?? c.cover} className="absolute inset-0 -z-20 size-full object-cover object-[center_34%]" />
        <div className="absolute inset-0 -z-10 bg-[linear-gradient(0deg,#06131c,#06131cb0_46%,transparent)]" />
        <p className={eyebrow}>{last ? 'Último ponto de salvamento' : 'Uma nova história'}</p><h2 className="mt-1 font-display text-4xl font-bold">{lastCampaign?.name ?? c.name}</h2>
        {last && lastCampaign ? <><p className="mt-1 text-mist">Sessão {last.number} · {formatDate(last.savedAt)}</p><p className="mt-1 text-mist">{lastCampaign.resources.find(r => r.id === last.scene)?.name}</p><button className={`${primary} mt-4 self-start`} onClick={() => { setNotice(''); setSetup({ c: lastCampaign, s: last }) }}>Continuar última sessão</button></> : <p className="mt-2 max-w-md text-parchment">{c.description || 'Ainda não há sessão salva para esta campanha.'}</p>}
      </div>
      <div className={`${panel} grid gap-3`}>
        <Field label="Selecionar campanha"><select className={input} value={campaignId} onChange={e => setCampaignId(e.target.value)}>{active.map(item => <option key={item.id} value={item.id}>{item.name}</option>)}</select></Field>
        <button className={primary} onClick={() => { setNotice(''); setSetup({ c }) }}><Icon name="sword" size={17} /> Iniciar nova sessão</button>
        <button className={btn} onClick={() => setLoads(true)}>Carregar sessão salva</button>
        {demo && <button className={btn} onClick={() => { setNotice(''); setSetup({ c: demo }) }}>Modo demonstração</button>}
      </div>
    </div> : <Empty><div><p className="mb-4">Nenhuma campanha ativa para jogar.</p><Link className={btn} to="/campaigns">Abrir campanhas</Link></div></Empty>}
    {loads && <Modal title="Sessões salvas" close={() => setLoads(false)}>
      <div className="grid gap-2">{saved.length ? saved.map(s => <button className={`${btn} !justify-start text-left`} key={s.id} onClick={() => { const item = active.find(value => value.id === s.campaignId); if (item) { setLoads(false); setNotice(''); setSetup({ c: item, s }) } }}>{active.find(value => value.id === s.campaignId)?.name} · {s.title} · {formatDate(s.savedAt)}</button>) : <Empty>Nenhum ponto de salvamento ainda.</Empty>}</div>
    </Modal>}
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
    <defs><pattern id="grid" width="40" height="40" patternUnits="userSpaceOnUse"><path d="M40 0H0v40" fill="none" stroke="#f4e7cb" strokeOpacity=".16" /></pattern></defs>
    <rect width="960" height="540" fill={woods ? '#213e31' : ruins ? '#323b47' : '#302b26'} />
    {woods || ruins ? <><path d="M-20 390Q200 245 400 360T820 235Q900 170 980 205" stroke={woods ? '#7b7951' : '#6f96a0'} strokeWidth="58" fill="none" />{Array.from({ length: 18 }, (_, i) => woods ? <circle key={i} cx={65 + i * 108 % 860} cy={(i % 2 ? 85 : 430) + i * 71 % 92} r={26 + i * 7 % 28} fill={i % 2 ? '#395b39' : '#426641'} stroke="#172b25" strokeWidth="5" /> : <rect key={i} x={45 + i * 137 % 800} y={(i % 2 ? 80 : 410) + i * 29 % 69} width="64" height="34" fill="#647482" stroke="#1b2837" strokeWidth="5" />)}</> : <>
      <rect x="142" y="65" width="675" height="392" rx="12" fill="#70563d" stroke="#191e22" strokeWidth="15" /><path d="M220 162h520v-48H220Z" fill="#90683f" stroke="#342d22" strokeWidth="5" />
      {[270, 480, 690].map(x => <g key={x}><rect x={x - 67} y="258" width="134" height="80" rx="16" fill="#60422d" stroke="#352a21" strokeWidth="5" /><path d={`M${x - 41} 242h82m-82 112h82`} stroke="#a17b53" strokeWidth="12" strokeLinecap="round" /></g>)}
      <path d="M428 455h104" stroke="#ad895a" strokeWidth="16" />
    </>}
    <rect width="960" height="540" fill="url(#grid)" />
  </svg>
}
function getPublic(key: string): PublicPresentation | null {
  try { const raw = localStorage.getItem(key); const data = raw ? JSON.parse(raw) as PublicPresentation : null; return data && typeof data.title === 'string' && typeof data.description === 'string' ? data : null } catch { return null }
}
function PublicScreen({ id, map }: { id: string; map?: boolean }) {
  const key = presentationKey(map ? `${id}-map` : id)
  const [data, setData] = useState(() => getPublic(key))
  const [error, setError] = useState('')
  useEffect(() => {
    const sync = (e: StorageEvent) => { if (e.key === key || e.key === null) setData(getPublic(key)) }
    window.addEventListener('storage', sync)
    return () => window.removeEventListener('storage', sync)
  }, [key])
  return <main className="relative isolate grid min-h-dvh place-items-center overflow-hidden bg-[#080e13]">
    {data ? map ? <div className="absolute inset-0">{data.map ? <img src={data.map} className="size-full object-contain" alt="Mapa público" /> : <MapArt scene={data.sceneId} />}</div> : <>
      <Art src={data.cover} className="absolute inset-0 -z-20 size-full object-contain" />
      <div className="absolute inset-0 -z-10 bg-linear-to-t from-black/95 via-transparent to-transparent" />
      <div className="mt-auto w-full p-[6vw]"><p className={eyebrow}>Bebox RPG</p><h1 className="mt-2 font-display text-[clamp(2.5rem,6vw,7rem)] leading-none font-bold break-words">{data.title}</h1>{data.description && <p className="mt-3 max-w-2xl text-lg text-parchment">{data.description}</p>}</div>
    </> : <div className="grid place-items-center gap-3 text-center"><span className="text-gold"><Crest size={70} /></span><h1 className="font-display text-4xl font-bold">A aventura vai começar</h1><p className="text-mist">Aguardando {map ? 'o mapa' : 'a apresentação'} do mestre.</p></div>}
    <button className={`${btn} absolute top-3 right-3 opacity-0 hover:opacity-100 focus-visible:opacity-100`} onClick={() => { const task = document.fullscreenElement ? document.exitFullscreen?.() : document.documentElement.requestFullscreen?.(); if (task) void task.catch(() => setError('Tela cheia não disponível.')); else setError('Tela cheia não disponível.') }}>Alternar tela cheia</button>
    {error && <p role="status" className="absolute top-16 right-3 bg-night p-2 text-gold">{error}</p>}
  </main>
}
function Master({ s, c, game, change }: { s: Session; c: Campaign; game: Game; change: (g: Game) => void }) {
  const [mode, setMode] = useState('Cena')
  const [notice, setNotice] = useState('')
  const [end, setEnd] = useState(false)
  const [publicText, setPublicText] = useState('')
  const go = useContext(navContext)
  const scenes = c.resources.filter(r => r.category === 'Cenas e mapas')
  const scene = scenes.find(r => r.id === s.scene)
  const update = (v: Partial<Session>) => change({ ...game, sessions: [{ ...s, ...v, savedAt: new Date().toISOString() }, ...game.sessions.filter(old => old.id !== s.id)] })
  const dest = `/session/${s.id}`
  function publish(map: boolean, clear = false) {
    const key = presentationKey(map ? `${s.id}-map` : s.id)
    try {
      if (clear) localStorage.removeItem(key)
      else {
        if (!scene) return
        const value: PublicPresentation = { title: scene.name, description: map ? '' : publicText.trim(), cover: map ? undefined : sceneBackground(scene) ?? c.cover, map: map ? sceneMap(scene) : undefined, sceneId: map ? scene.id : undefined }
        localStorage.setItem(key, JSON.stringify(value))
      }
      setNotice(clear ? 'Saída pública limpa.' : map ? 'Mapa publicado na saída local.' : 'Cena publicada na TV local.')
    } catch { setNotice('O navegador bloqueou a sincronização local.') }
  }
  return <main className="mx-auto grid min-h-dvh max-w-[1700px] content-start gap-3 p-4 lg:h-dvh lg:grid-rows-[auto_minmax(0,1fr)_auto] lg:content-stretch">
    <header className="flex flex-wrap items-center justify-between gap-2 border-b border-gold/30 pb-3"><div className="min-w-0"><p className="text-sm text-gold">{c.name} · Sessão {s.number} · Exploração local · demonstração</p><h1 className="font-display text-3xl leading-tight font-bold break-words">{scene?.name ?? 'Sem cena selecionada'}</h1></div><div className="flex flex-wrap items-center gap-2"><p className="text-sm text-mist">Salvo: {formatDate(s.savedAt)}</p><button className={btn} onClick={() => { update({}); go(`/campaigns/${c.id}/history`) }}>Pausar sessão</button></div></header>
    <div className="grid min-h-0 gap-3 lg:grid-cols-[220px_minmax(0,1fr)_250px]">
      <aside className={`${panel} !p-3 lg:overflow-auto`}><h2 className="mb-3 font-display text-2xl font-bold">Cenas e mapas</h2><div className="grid gap-2">{scenes.map(item => <button className={`${btn} !justify-start text-left ${item.id === s.scene ? '!bg-[#463522] !text-gold' : ''}`} key={item.id} aria-pressed={item.id === s.scene} onClick={() => { update({ scene: item.id }); setPublicText(''); setNotice('') }}>{item.name}</button>)}</div>{!scenes.length && <Link className={btn} to={`/campaigns/${c.id}/configure`}>Adicionar cena</Link>}<Link className={`${btn} mt-4 w-full`} to={`/campaigns/${c.id}/heroes`}>Consultar heróis</Link></aside>
      <section className="relative isolate flex min-h-80 flex-col overflow-hidden rounded-sm border border-gold/35 bg-ink lg:min-h-0">
        {mode === 'Mapa' && scene ? <div className="absolute inset-0 -z-10">{sceneMap(scene) ? <img src={sceneMap(scene)} className="size-full object-contain" alt="Mapa da cena" /> : <MapArt scene={scene.id} />}</div> : <Art src={sceneBackground(scene) ?? c.cover} className="absolute inset-0 -z-10 size-full object-cover object-center" />}
        <div className="flex flex-wrap items-center gap-2 bg-night/90 p-2"><p className="mr-auto px-2 text-sm text-gold">Prévia privada</p>{['Cena', 'Mapa'].map(m => <button className={`${btn} ${m === mode ? '!bg-[#463522] !text-gold' : ''}`} key={m} aria-pressed={mode === m} onClick={() => setMode(m)}>{m}</button>)}</div>
        {scene && <p className="mt-auto bg-night/90 p-3 text-parchment">{scene.description}</p>}
      </section>
      <aside className={`${panel} !p-3 lg:overflow-auto`}><h2 className="mb-3 font-display text-2xl font-bold">Mesa do mestre</h2>
        {!game.settings.spoilers && <Field label="Anotações privadas"><textarea className={input} rows={5} value={s.notes} onChange={e => update({ notes: e.target.value })} /></Field>}
        <div className="mt-4"><Field label="Texto para a TV (opcional)"><textarea className={input} rows={3} value={publicText} onChange={e => setPublicText(e.target.value)} /></Field></div>
        <div className="mt-3 grid gap-2"><button className={primary} disabled={!scene} onClick={() => publish(false)}>Publicar cena na TV</button><button className={btn} disabled={!scene} onClick={() => publish(true)}>Publicar mapa</button><button className={btn} onClick={() => publish(false, true)}>Limpar TV</button></div>
      </aside>
    </div>
    <footer className="flex flex-wrap items-center gap-2 border-t border-gold/30 pt-3"><a href="/operator/desk" className={primary}>Mesa real</a><a href={appPath(`${dest}/presentation`)} target="_blank" rel="noopener" className={btn}>Abrir TV</a><a href={appPath(`${dest}/map`)} target="_blank" rel="noopener" className={btn}>Abrir mapa</a><button className={btn} onClick={() => { update({}); setNotice('Sessão atualizada.') }}>Salvar agora</button><button className={btn} onClick={() => setEnd(true)}>Encerrar sessão</button><p role="status" className="text-sm text-gold">{notice}</p></footer>
    {end && <Modal title="Encerrar a sessão?" close={() => setEnd(false)}><p className="mb-4 text-mist">O capítulo será preservado no histórico.</p><button className={primary} onClick={() => { update({ ended: true }); go(`/campaigns/${c.id}/history`) }}>Encerrar e salvar</button></Modal>}
  </main>
}

function PrivateApp({ path }: { path: string }) {
  const [game, setGame] = useState(gameStorage.load)
  const [warning, setWarning] = useState('')
  function change(value: Game) {
    try { gameStorage.save(value); setWarning('') } catch { setWarning('O navegador não conseguiu salvar. Exporte um backup antes de fechar a aba.') }
    setGame(value)
  }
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
  else if (campaign && page === 'configure') view = <Resources game={game} change={change} c={campaign} />
  else if (campaign && page === 'history') view = <History c={campaign} game={game} change={change} />
  else if (session && sessionCampaign && !session.ended && page === 'master') view = <Master s={session} c={sessionCampaign} game={game} change={change} />
  else if (section === 'library') view = <Resources game={game} change={change} />
  else if (section === 'settings') view = <SettingsView game={game} change={change} />
  else view = <Shell title="Trilha não encontrada"><Empty>Este capítulo não existe neste navegador ou foi encerrado. <Link className={`${btn} mt-3`} to="/">Voltar ao início</Link></Empty></Shell>
  return <>{warning && <p role="alert" className="border-b border-gold bg-[#583b24] p-3 text-center text-parchment">{warning}</p>}<div key={path}>{view}</div></>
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
