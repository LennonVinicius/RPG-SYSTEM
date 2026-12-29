"""Chromium regression for the physical-session direction desk (isolated DB)."""
import argparse
import base64
import re
from pathlib import Path
from playwright.sync_api import sync_playwright, expect

parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--base-url',default='http://127.0.0.1:8765')
parser.add_argument('--browser')
parser.add_argument('--screenshots',type=Path)
args=parser.parse_args()
if args.screenshots: args.screenshots.mkdir(parents=True,exist_ok=True)
with sync_playwright() as p:
    browser=p.chromium.launch(executable_path=args.browser,args=['--no-sandbox','--disable-dev-shm-usage'])
    ctx=browser.new_context(viewport={'width':1280,'height':720})
    master=ctx.new_page(); errors=[]; master.on('pageerror',lambda e:errors.append(str(e)))
    master.goto(args.base_url+'/game/play')
    expect(master.get_by_role('button',name='Iniciar nova sessão')).to_be_visible()
    # Set up a small original demo cast and an explicitly private script.
    assert master.evaluate("""async()=>{
        const h={Authorization:'Bearer '+sessionStorage.getItem('bebox-workbench-master-v2')};
        const url='/api/v1/director/workbench';const state=await (await fetch(url,{headers:h})).json();
        const c=state.game.campaigns.find(c=>c.id==='vale-estelar');
        const scene=c.resources.find(r=>r.id==='taverna');
        scene.environment={...scene.environment,npcIds:['vespa']};
        scene.fields={...scene.fields,script:'ROTEIRO PRIVADO: apresentar a vila',privateNotes:'SEGREDO PRIVADO: o farol'};
        c.resources.find(r=>r.id==='vespa').expressions=[{name:'Outra aparência',art:'/game/art/luma.webp'}];
        c.resources.push({id:'creature-test',category:'Inimigos e criaturas',name:'Criatura de ensaio',description:'',art:'/game/art/mosslings.webp'});
        return (await fetch(url,{method:'PUT',headers:{...h,'Content-Type':'application/json'},body:JSON.stringify({revision:state.revision,game:state.game})})).ok;
    }""")
    master.reload()
    master.get_by_role('button',name='Iniciar nova sessão').click()
    master.get_by_role('button',name='Começar sessão').click()
    master.wait_for_url('**/master')
    for name in ['Preparar exemplo jogável','Combate','Inventário','Ações','Ação livre / IA']:
        expect(master.get_by_role('button',name=name,exact=True)).to_have_count(0)
    expect(master.locator('.party-card,.table-hero,.hud-commandbar')).to_have_count(0)
    assert master.locator('.master-preview').bounding_box()['height'] > 540
    if args.screenshots:master.screenshot(path=str(args.screenshots/'direcao-mapa.png'))
    master.get_by_role('button',name='Publicar mapa',exact=True).click()
    projector=ctx.new_page();projector.goto(master.url.replace('/master','/map'))
    expect(projector.locator('.tactical-grid')).to_be_visible()
    expect(projector.locator('.table-hero')).to_have_count(0)
    master.get_by_role('button',name='Personagens',exact=False).click()
    expect(master.get_by_label('Controle de personagens')).to_be_visible()
    expect(master.locator('.scene-cast figcaption')).to_have_text(['Vespa do Lampião'])
    master.get_by_role('button',name='Publicar cena na TV',exact=True).click()
    tv=ctx.new_page();tv.goto(master.url.replace('/master','/presentation'))
    expect(tv.locator('.scene-cast figcaption')).to_have_text(['Vespa do Lampião'])
    master.get_by_role('button',name='Colocar Criatura de ensaio em cena').click()
    expect(master.locator('.scene-cast figcaption')).to_have_count(2)
    expect(tv.locator('.scene-cast figcaption')).to_have_count(1)
    master.get_by_label('Aparência de Vespa do Lampião').select_option('0')
    master.get_by_role('button',name='Atualizar elenco na TV').click()
    expect(tv.locator('.scene-cast figcaption')).to_have_count(2)
    expect(tv.locator('.scene-cast img').first).to_have_attribute('src','/game/art/luma.webp')
    expect(projector.locator('.scene-cast,.table-hero')).to_have_count(0)
    if args.screenshots:
        master.screenshot(path=str(args.screenshots/'direcao-elenco.png'))
        tv.screenshot(path=str(args.screenshots/'direcao-tv.png'))
    master.get_by_role('button',name='Retirar todos').click()
    master.get_by_role('button',name='Atualizar elenco na TV').click()
    expect(tv.locator('.scene-cast')).to_have_count(0)
    master.get_by_role('button',name='Roteiro',exact=True).click()
    expect(master.get_by_text('ROTEIRO PRIVADO: apresentar a vila',exact=True)).to_be_visible()
    expect(master.get_by_text('SEGREDO PRIVADO: o farol',exact=True)).to_be_visible()
    expect(tv.get_by_text('ROTEIRO PRIVADO',exact=False)).to_have_count(0)
    expect(projector.get_by_text('SEGREDO PRIVADO',exact=False)).to_have_count(0)
    master.get_by_role('button',name='Editar roteiro').click()
    master.get_by_label('Roteiro da cena',exact=True).fill('Roteiro editado: depois, seguir para a floresta.')
    master.get_by_role('button',name='Salvar roteiro').click()
    expect(master.get_by_text('Roteiro editado: depois, seguir para a floresta.',exact=True)).to_be_visible()
    if args.screenshots:master.screenshot(path=str(args.screenshots/'direcao-roteiro.png'))
    master.get_by_role('button',name='Fechar painel').click()
    master.get_by_label('Menu da sessão').click()
    expect(master.get_by_role('status').filter(has_text='Salvo:')).to_be_visible()
    master.reload()
    master.get_by_role('button',name='Personagens',exact=False).click()
    expect(master.locator('.scene-cast')).to_have_count(0) # explicit empty cast survives reload
    master.get_by_role('button',name='Roteiro',exact=True).click()
    expect(master.get_by_text('Roteiro editado: depois, seguir para a floresta.',exact=True)).to_be_visible()
    # An old saved battle or shop must not reintroduce UI on public displays.
    tv.evaluate("""()=>{const id=location.pathname.split('/')[3],k='bebox-workbench-public-'+id+'-outputs';const d=JSON.parse(localStorage.getItem(k));d.tv.shop={name:'Loja antiga',items:['item']};d.tv.battle={round:1,turn:'Teste'};localStorage.setItem(k,JSON.stringify(d));}""")
    tv.reload()
    expect(tv.get_by_text('Loja antiga',exact=True)).to_have_count(0)
    expect(tv.get_by_text('Combate · Rodada',exact=False)).to_have_count(0)
    assert master.evaluate('document.documentElement.scrollWidth<=innerWidth')
    # The character crop pipeline must preserve transparency.
    master.goto(args.base_url+'/game/campaigns/vale-estelar/configure/vespa')
    master.get_by_role('button',name='Aparências',exact=True).click()
    png=master.evaluate("""()=>{const c=document.createElement('canvas');c.width=60;c.height=80;const x=c.getContext('2d');x.fillStyle='red';x.fillRect(20,20,20,40);return c.toDataURL('image/png').split(',')[1]}""")
    master.get_by_label('Retrato principal do personagem — arquivo').set_input_files({'name':'transparent-test.png','mimeType':'image/png','buffer':base64.b64decode(png)})
    master.get_by_role('button',name='Aplicar recorte').click()
    img=master.get_by_role('img',name='Retrato principal do personagem',exact=True)
    expect(img).to_have_attribute('src',re.compile('^data:image/'))
    assert img.evaluate("""async img=>{await img.decode();const c=document.createElement('canvas');c.width=img.naturalWidth;c.height=img.naturalHeight;const x=c.getContext('2d');x.drawImage(img,0,0);return x.getImageData(0,0,1,1).data[3]===0}""")
    assert not errors,errors
    print('PASS: clean desk, independent physical map, private script + saved edit, cast cues + appearance + explicit update, legacy combat/shop hidden, transparent crop')
    browser.close()
