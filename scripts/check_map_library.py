"""Physical-table library regression (isolated database)."""
import argparse
from pathlib import Path
from playwright.sync_api import sync_playwright, expect

parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--base-url',default='http://127.0.0.1:8765')
parser.add_argument('--browser')
parser.add_argument('--screenshots',type=Path)
args=parser.parse_args()
with sync_playwright() as p:
    browser=p.chromium.launch(executable_path=args.browser,args=['--no-sandbox','--disable-dev-shm-usage'])
    ctx=browser.new_context(viewport={'width':1280,'height':720})
    page=ctx.new_page();errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
    page.goto(args.base_url+'/game/play')
    expect(page.get_by_role('button',name='Iniciar nova sessão')).to_be_visible()
    assert page.evaluate("""async()=>{
      const h={Authorization:'Bearer '+sessionStorage.getItem('bebox-workbench-master-v2')};
      const url='/api/v1/director/workbench';const state=await (await fetch(url,{headers:h})).json();
      const c=state.game.campaigns.find(c=>c.id==='vale-estelar');
      c.resources.unshift(
      {id:'world-fixture',code:'CM-90001',name:'Mapa mundial de teste',category:'Cenas e mapas',description:'',presentationKind:'map',mapScope:'world',map:'/game/art/map-forest.webp'},
      {id:'town-fixture',code:'CM-90002',name:'Vila de teste',category:'Cenas e mapas',description:'',presentationKind:'map',mapScope:'region',parentSceneId:'world-fixture',map:'/game/art/map-tavern.webp'},
      {id:'home-fixture',code:'CM-90003',name:'Casa de teste',category:'Cenas e mapas',description:'',presentationKind:'map',mapScope:'local',parentSceneId:'town-fixture',map:'/game/art/map-tavern.webp'},
      {id:'tv-fixture',code:'CM-90004',name:'Cenário de teste',category:'Cenas e mapas',description:'',presentationKind:'scene',background:'/game/art/tavern.webp'}
      );
      return (await fetch(url,{method:'PUT',headers:{...h,'Content-Type':'application/json'},body:JSON.stringify({revision:state.revision,game:state.game})})).ok
    }""")
    page.reload()
    page.get_by_role('button',name='Iniciar nova sessão').click()
    page.get_by_role('button',name='Começar sessão').click()
    expect(page.get_by_role('heading',name='Mapa mundial de teste')).to_be_visible()
    expect(page.get_by_role('button',name='Ação livre / IA')).to_have_count(0)
    expect(page.get_by_role('button',name='Ampliar palco')).to_have_count(0)
    expect(page.get_by_label('Painel de ações',exact=True)).to_have_count(0)
    expect(page.locator('.tactical-grid')).to_have_count(0)
    assert page.locator('.master-preview').bounding_box()['height']>=430
    if args.screenshots:
        args.screenshots.mkdir(parents=True,exist_ok=True)
        page.screenshot(path=str(args.screenshots/'map-world.png'))
    page.get_by_role('button',name='Publicar mapa',exact=True).click()
    proj=ctx.new_page();proj.goto(page.url.replace('/master','/map'))
    expect(proj.locator('.tactical-image')).to_be_visible()
    expect(proj.locator('.tactical-grid')).to_have_count(0)
    page.get_by_role('button',name='Cena',exact=True).click()
    page.get_by_role('button',name='Publicar cena',exact=True).click()
    tv=ctx.new_page();tv.goto(page.url.replace('/master','/presentation'))
    expect(tv.locator('.stage-media')).to_be_visible()
    before=tv.locator('.stage-media').inner_html()
    page.get_by_role('button',name='Mapa',exact=True).click()
    page.get_by_role('button',name='Vilas e regiões',exact=True).click()
    page.locator('.scene-directory').get_by_role('button',name='Vila de teste',exact=False).click()
    expect(page.get_by_role('heading',name='Vila de teste')).to_be_visible()
    page.get_by_role('button',name='Publicar mapa',exact=True).click()
    expect(proj.locator('.tactical-grid')).to_have_count(0)
    page.get_by_role('button',name='Locais e interiores',exact=True).click()
    page.locator('.scene-directory').get_by_role('button',name='Casa de teste',exact=False).click()
    expect(page.get_by_role('heading',name='Casa de teste')).to_be_visible()
    expect(page.locator('.tactical-grid')).to_be_visible()
    page.get_by_role('button',name='Publicar mapa',exact=True).click()
    expect(proj.locator('.tactical-grid')).to_be_visible()
    assert tv.locator('.stage-media').inner_html()==before
    page.get_by_label('Menu da sessão').click()
    expect(page.get_by_role('status').filter(has_text='Salvo:')).to_be_visible()
    page.reload()
    expect(page.get_by_role('heading',name='Casa de teste')).to_be_visible()
    if args.screenshots:page.screenshot(path=str(args.screenshots/'map-local.png'))
    assert not errors,errors
    assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
    print('PASS: map hierarchy, scale presets, independent TV/projector, saved selection, clean HUD')
    browser.close()
