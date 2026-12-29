"""Browser test for UVTT import, private geometry and room reveal (disposable DB)."""
import argparse, base64, io, json, re
from PIL import Image
from playwright.sync_api import sync_playwright, expect

p=argparse.ArgumentParser(description=__doc__)
p.add_argument('--base-url',default='http://127.0.0.1:8765')
p.add_argument('--browser')
args=p.parse_args()
buf=io.BytesIO()
Image.new('RGB',(1000,800),'#486d53').save(buf,'PNG')
def pt(x,y): return {'x':x,'y':y}
fixture={'format':.3,'resolution':{'map_origin':pt(2,3),'map_size':pt(10,8),'pixels_per_grid':100},
    'line_of_sight':[[pt(7,3),pt(7,11)]],'portals':[{'position':pt(7,7),'bounds':[pt(7,6),pt(7,8)],'closed':True}],
    'image':base64.b64encode(buf.getvalue()).decode()}
with sync_playwright() as pw:
    browser=pw.chromium.launch(executable_path=args.browser,args=['--no-sandbox','--disable-dev-shm-usage'])
    ctx=browser.new_context(viewport={'width':1280,'height':720})
    master=ctx.new_page()
    errors=[]
    master.on('pageerror',lambda e:errors.append(str(e)))
    master.goto(args.base_url+'/game/campaigns/vale-estelar/configure/taverna')
    master.get_by_role('button',name='Ambiente e saídas').click()
    master.get_by_label('Importar Universal VTT').set_input_files({'name':'fixture.dd2vtt','mimeType':'application/json','buffer':json.dumps(fixture).encode()})
    expect(master.get_by_text('Universal VTT · 10 × 8 células',exact=False)).to_be_visible()
    expect(master.get_by_role('img',name='Mapa original para projetor')).to_have_attribute('src',re.compile('/map-image/'))
    master.get_by_role('button',name='Salvar cena',exact=True).click()
    master.wait_for_timeout(800)
    master.goto(args.base_url+'/game/play')
    master.get_by_role('button',name='Iniciar nova sessão').click()
    master.get_by_role('button',name='Começar sessão').click()
    master.get_by_role('button',name='Publicar mapa',exact=True).click()
    projector=ctx.new_page()
    projector.on('pageerror',lambda e:errors.append(str(e)))
    projector.goto(master.url.replace('/master','/map'))
    expect(projector.locator('.tactical-columns span')).to_have_count(10)
    master.get_by_text('Ferramentas ▾',exact=True).click()
    master.get_by_role('button',name='Névoa / escala').click()
    master.get_by_role('button',name='Ambientes VTT').click()
    expect(master.get_by_role('button',name='Passagem 1: fechada')).to_be_visible()
    expect(projector.locator('.uvtt-overlay')).to_have_count(0)
    master.get_by_role('button',name='Ocultar tudo').click()
    expect(projector.locator('canvas.stage-fog')).to_be_visible()
    def alpha(x,y):
        return projector.locator('canvas.stage-fog').evaluate('(c,xy)=>c.getContext("2d").getImageData(xy[0],xy[1],1,1).data[3]',[x,y])
    master.get_by_role('button',name='Selecionar ambiente').click()
    mark=master.get_by_role('button',name='Selecionar ambiente para revelar')
    b=mark.bounding_box();mark.click(position={'x':b['width']*.25,'y':b['height']*.5})
    expect(master.get_by_text('50% do mapa conectado')).to_be_visible()
    assert alpha(16,32)==255 and alpha(48,32)==255
    master.get_by_role('button',name='Confirmar revelação').click()
    projector.wait_for_function('document.querySelector("canvas.stage-fog").getContext("2d").getImageData(16,32,1,1).data[3]===0')
    assert alpha(48,32)==255
    master.get_by_role('button',name='Passagem 1: fechada').click()
    expect(master.get_by_role('button',name='Passagem 1: aberta')).to_be_visible()
    master.get_by_role('button',name='Selecionar ambiente').click()
    mark=master.get_by_role('button',name='Selecionar ambiente para revelar')
    b=mark.bounding_box();mark.click(position={'x':b['width']*.75,'y':b['height']*.5})
    expect(master.get_by_text('100% do mapa conectado')).to_be_visible()
    master.get_by_role('button',name='Confirmar revelação').click()
    projector.wait_for_function('document.querySelector("canvas.stage-fog").getContext("2d").getImageData(48,32,1,1).data[3]===0')
    master.get_by_role('button',name='Desfazer').click()
    projector.wait_for_function('document.querySelector("canvas.stage-fog").getContext("2d").getImageData(48,32,1,1).data[3]===255')
    master.reload();projector.reload()
    expect(projector.locator('.tactical-columns span')).to_have_count(10)
    master.get_by_text('Ferramentas ▾',exact=True).click()
    master.get_by_role('button',name='Névoa / escala').click()
    master.get_by_role('button',name='Ambientes VTT').click()
    expect(master.get_by_role('button',name='Passagem 1: aberta')).to_be_visible()
    assert not errors,errors
    print('PASS: UVTT import, automatic grid, private walls/doors, closed room isolation, open passage, confirm reveal, undo, reload')
    browser.close()
