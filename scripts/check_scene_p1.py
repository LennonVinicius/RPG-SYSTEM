"""Isolated browser test for P1: private camera, world links, transitions, audio mixer.
Only point this script at a disposable database: it seeds the demo campaign."""
import argparse
import base64
import io
import wave
from pathlib import Path
from playwright.sync_api import sync_playwright, expect

parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--base-url',default='http://127.0.0.1:8765')
parser.add_argument('--browser')
parser.add_argument('--screenshots',type=Path)
args=parser.parse_args()

# A silent test clip, not a music asset. Verify real HTMLAudioElement playback.
stream=io.BytesIO()
with wave.open(stream,'wb') as w:
    w.setnchannels(1);w.setsampwidth(2);w.setframerate(8000);w.writeframes(b'\x00\x00'*8000*8)
wav=base64.b64encode(stream.getvalue()).decode()

with sync_playwright() as p:
    browser=p.chromium.launch(executable_path=args.browser,args=['--no-sandbox','--disable-dev-shm-usage'])
    context=browser.new_context(viewport={'width':1280,'height':720})
    master=context.new_page()
    errors=[]
    master.on('pageerror',lambda e:errors.append(str(e)))
    master.add_init_script("""(()=>{const Original=window.Audio;window.__testAudio=[];window.Audio=function(...args){const a=new Original(...args);window.__testAudio.push(a);return a};window.Audio.prototype=Original.prototype})()""")
    master.goto(args.base_url+'/game/play')
    expect(master.get_by_role('button',name='Iniciar nova sessão')).to_be_visible()
    master.wait_for_timeout(500)
    # Fixture via the same authenticated workbench API used by the catalog.
    result=master.evaluate("""async wav=>{
      const h={Authorization:'Bearer '+sessionStorage.getItem('bebox-workbench-master-v2')};
      const base='/api/v1/director/workbench';
      const res=await fetch(base,{headers:h});const state=await res.json();
      const bytes=Uint8Array.from(atob(wav),s=>s.charCodeAt(0));
      const response=await fetch(base+'/audio?label=fixture.wav',{method:'POST',headers:{...h,'Content-Type':'audio/wav'},body:bytes});
      if(!response.ok)throw Error(await response.text());
      const record=await response.json();
      const camp=state.game.campaigns.find(c=>c.id==='vale-estelar');
      for(const [id,name] of [['m1','Faixa de teste'],['a1','Ambiente de teste'],['e1','Efeito de teste']]) camp.resources.push({id,name,category:'Sons e músicas',description:'Teste',audioId:record.id});
      const t=camp.resources.find(r=>r.id==='taverna');
      t.environment={...t.environment,backgroundTrack:'m1',ambientTrack:'a1',effectTracks:['e1']};
      for(const [id,transition] of [['floresta','fade'],['ruinas','wipe']]){const r=camp.resources.find(r=>r.id===id);r.parentSceneId='taverna';r.environment={...r.environment,transition};}
      const put=await fetch(base,{method:'PUT',headers:{...h,'Content-Type':'application/json'},body:JSON.stringify({revision:state.revision,game:state.game})});return put.status;
    }""",wav)
    assert result==200,result
    master.reload()
    master.get_by_role('button',name='Iniciar nova sessão').click()
    master.get_by_role('button',name='Começar sessão').click()
    master.wait_for_url('**/master')
    master.get_by_role('button',name='Mapa',exact=True).click()
    master.get_by_role('button',name='Publicar mapa',exact=True).click()
    projector=context.new_page()
    projector.on('pageerror',lambda e:errors.append(str(e)))
    projector.goto(master.url.replace('/master','/map'))
    expect(projector.locator('.tactical-image')).to_have_attribute('data-zoom','1')
    master.get_by_role('button',name='Aumentar zoom').click()
    expect(master.locator('.tactical-image')).to_have_attribute('data-zoom','1.25')
    expect(projector.locator('.tactical-image')).to_have_attribute('data-zoom','1')
    master.get_by_role('button',name='Aumentar zoom').click()
    master.get_by_role('button',name='Aumentar zoom').click()
    # Drag the camera without moving pixels/pins in world coordinates.
    old=master.locator('.tactical-image').evaluate('(e)=>e.style.left')
    frame=master.locator('.tactical-frame').bounding_box()
    master.get_by_role('button',name='Mover',exact=True).click()
    master.mouse.move(frame['x']+frame['width']/2,frame['y']+frame['height']/2)
    master.mouse.down();master.mouse.move(frame['x']+frame['width']/2+70,frame['y']+frame['height']/2,steps=6);master.mouse.up()
    assert old!=master.locator('.tactical-image').evaluate('(e)=>e.style.left')
    master.get_by_role('button',name='Mover',exact=True).click()
    master.get_by_role('button',name='Enviar visão').click()
    expect(projector.locator('.tactical-image')).to_have_attribute('data-zoom','1.953125')
    projector.reload()
    expect(projector.locator('.tactical-image')).to_have_attribute('data-zoom','1.953125')
    master.get_by_role('button',name='Enquadrar mapa').click()
    master.get_by_role('button',name='Enviar visão').click()
    expect(projector.locator('.tactical-image')).to_have_attribute('data-zoom','1')
    master.get_by_text('Ferramentas ▾',exact=True).click()
    master.get_by_role('button',name='Névoa / escala').click()
    master.get_by_role('button',name='Escala física').click()
    master.get_by_role('button',name='Calibrar').click()
    master.get_by_role('button',name='Aumentar zoom').click()
    expect(master.get_by_role('button',name='Enviar visão')).to_be_disabled()
    expect(projector.locator('.tactical-image')).to_have_attribute('data-zoom','1')
    master.get_by_role('button',name='Enquadrar mapa').click()
    master.get_by_role('button',name='Exibição',exact=True).click()
    master.get_by_role('button',name='Mapa de viagem').click()
    master.get_by_role('button',name='Locais',exact=True).click()
    for target,x,y in [('floresta',.25,.3),('ruinas',.72,.65)]:
        master.get_by_role('combobox',name='Cena de destino').select_option(target)
        marker=master.get_by_role('button',name='Posicionar local no mapa')
        b=marker.bounding_box();marker.click(position={'x':b['width']*x,'y':b['height']*y})
    master.get_by_role('button',name='Mostrar Bosque das Luzes Errantes').click()
    master.get_by_role('button',name='Mostrar Ruínas do Vale Estelar').click()
    expect(projector.locator('.map-pin')).to_have_count(2)
    master.get_by_role('button',name='Rotas',exact=True).click()
    origin=master.get_by_role('combobox',name='Origem da rota')
    destination=master.get_by_role('combobox',name='Destino da rota')
    origin.select_option(index=1);destination.select_option(index=1)
    master.get_by_role('button',name='Ligar locais').click()
    expect(projector.locator('.map-route')).to_have_count(0)
    master.get_by_role('button',name='Rota privada').click()
    expect(projector.locator('.map-route')).to_have_count(1)
    master.get_by_role('button',name='Salvar rotas na cena').click()
    master.get_by_role('button',name='Névoa',exact=True).click()
    master.get_by_role('button',name='Ocultar tudo').click()
    expect(projector.locator('.map-route')).to_have_count(0)
    master.get_by_role('button',name='Revelar tudo').click()
    expect(projector.locator('.map-route')).to_have_count(1)
    master.get_by_text('Ferramentas ▾',exact=True).click()
    master.get_by_role('button',name='Névoa / escala').click()
    if args.screenshots:
        args.screenshots.mkdir(parents=True,exist_ok=True)
        master.wait_for_timeout(150)
        master.screenshot(path=str(args.screenshots/'p1-mapa.png'))
        master.wait_for_timeout(150)
        projector.screenshot(path=str(args.screenshots/'p1-projetor.png'))
    # Mixer operates without changing the public outputs.
    master.get_by_role('button',name='Abrir mixer').click()
    d=master.get_by_role('dialog',name='Mixer de som')
    d.get_by_role('button',name='Ativar ambiente').click()
    expect(d.locator('.mixer-channel small').filter(has_text='Faixa de teste')).to_be_visible()
    expect(d.locator('.mixer-channel small').filter(has_text='Ambiente de teste')).to_be_visible()
    master.wait_for_function('window.__testAudio.filter(a=>!a.paused&&a.loop).length===2')
    d.get_by_label('Volume geral').fill('50')
    master.wait_for_function('window.__testAudio.filter(a=>!a.paused&&a.loop).every(a=>a.volume>0.35&&a.volume<0.41)')
    d.get_by_role('button',name='▶ Efeito de teste').click()
    master.wait_for_function('window.__testAudio.filter(a=>!a.paused).length===3')
    d.get_by_role('button',name='Silenciar música').click()
    assert master.evaluate('window.__testAudio.filter(a=>!a.paused&&a.loop).some(a=>a.volume===0)')
    assert master.evaluate('window.__testAudio.filter(a=>!a.paused&&a.loop).some(a=>a.volume>0)')
    if args.screenshots:master.screenshot(path=str(args.screenshots/'p1-mixer.png'))
    d.get_by_role('button',name='Parar tudo').click()
    master.wait_for_function('window.__testAudio.every(a=>a.paused)')
    d.get_by_role('button',name='Fechar janela').click()
    master.get_by_role('button',name='Publicar cena',exact=True).click()
    tv=context.new_page();tv.on('pageerror',lambda e:errors.append(str(e)))
    tv.goto(master.url.replace('/master','/presentation'))
    expect(tv.locator('.stage-media')).to_be_visible()
    # Select a world destination privately; TV and projector remain on tavern.
    master.locator('.map-pin').filter(has_text='Bosque das Luzes Errantes').click()
    expect(master.get_by_role('heading',name='Bosque das Luzes Errantes',exact=True)).to_be_visible()
    expect(projector.locator('.map-route')).to_have_count(1)
    master.get_by_role('button',name='Cena',exact=True).click()
    master.locator('.scene-directory').get_by_role('button',name='Bosque',exact=False).click()
    master.get_by_role('button',name='Publicar cena',exact=True).click()
    expect(tv.locator('.output-transition')).to_have_attribute('data-kind','fade')
    expect(tv.locator('.output-transition')).to_have_attribute('data-phase','cover')
    expect(tv.locator('.output-transition')).to_have_attribute('data-phase','idle')
    # Return to parent through hierarchy, then select second child for wipe.
    master.locator('.scene-back').filter(has_text='Taverna do Lampião Torto').click()
    master.locator('.scene-directory').get_by_role('button',name='Ruínas',exact=False).click()
    master.get_by_role('button',name='Publicar cena',exact=True).click()
    expect(tv.locator('.output-transition')).to_have_attribute('data-kind','wipe')
    expect(tv.locator('.output-transition')).to_have_attribute('data-phase','idle')
    assert not errors,errors
    assert master.evaluate('document.documentElement.scrollWidth<=innerWidth')
    print('PASS: private camera + explicit publication, calibrated lock, world routes + fog, 3 audio channels + mute/stop, hierarchical preview, fade and wipe')
    browser.close()
