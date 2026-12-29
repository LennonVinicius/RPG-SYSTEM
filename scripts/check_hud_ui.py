"""Optional Chromium smoke test. Use only an isolated Bebox demo database.

Install playwright into a test environment; run the server with a temporary
BEBOX_DATABASE. Open a fresh demo session, never a real campaign.
"""
import argparse
from pathlib import Path
from playwright.sync_api import sync_playwright

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--base-url", default="http://127.0.0.1:8765")
parser.add_argument("--browser", help="Path to Chromium executable (optional)")
parser.add_argument("--screenshots", type=Path)
args = parser.parse_args()
if args.screenshots:
    args.screenshots.mkdir(parents=True, exist_ok=True)

def snapshot(page, name):
    if args.screenshots:
        page.screenshot(path=str(args.screenshots / name))

with sync_playwright() as p:
    b=p.chromium.launch(executable_path=args.browser, args=['--disable-dev-shm-usage'])
    ctx=b.new_context(viewport={'width':1366,'height':768})
    page=ctx.new_page(); errors=[]; page.on('pageerror',lambda e: errors.append(str(e)))
    page.goto(args.base_url.rstrip('/') + '/game/play')
    page.get_by_role('button',name='Iniciar nova sessão').click();page.get_by_role('button',name='Começar sessão').click()
    page.wait_for_url('**/master')
    page.locator('footer').get_by_role('button',name='Ações',exact=True).click()
    page.get_by_role('button',name='Preparar exemplo jogável').click()
    page.get_by_role('button',name='Recolher painel de ações').click()
    page.get_by_role('button',name='Mapa',exact=True).click()
    page.get_by_role('button',name='Publicar mapa',exact=True).click()
    proj=ctx.new_page();proj.goto(page.url.replace('master','map'));proj.locator('.table-hero').first.wait_for()
    page.locator('footer').get_by_role('button',name='Combate',exact=True).click()
    page.get_by_role('button',name='Iniciar batalha de exemplo').click()
    page.get_by_role('heading',name='Turno de Luma').wait_for()
    guard=page.locator('.target-card').filter(has_text='Guardião de treino')
    guard.click()
    page.wait_for_timeout(400)
    def check_deck():
        box=page.locator('.master-deck').bounding_box()
        button=page.get_by_role('button',name='Registrar dados do ataque').bounding_box()
        assert button['y']+button['height']<=box['y']+box['height']+1,(box,button)
        assert page.evaluate('document.documentElement.scrollWidth <= window.innerWidth')
    check_deck()
    snapshot(page,'hud-v2-combat.png')
    page.set_viewport_size({'width':1280,'height':720})
    check_deck()
    page.set_viewport_size({'width':1366,'height':768})
    page.get_by_role('button',name='Registrar dados do ataque').click()
    d=page.get_by_role('dialog',name='Registrar ataque')
    d.wait_for()
    d.get_by_role('button',name='Dados de ataque: 5',exact=True).click()
    d.get_by_role('button',name='Dados de ataque: 4',exact=True).click()
    d.get_by_role('button',name='Dados de ataque: 2',exact=True).click()
    snapshot(page,'hud-v2-dice.png')
    d.get_by_role('button',name='Resolver sem reação registrada').click()
    page.locator('.combat-result').wait_for()
    assert not page.get_by_role('dialog').count()
    page.get_by_role('button',name='Estados e efeitos',exact=True).click()
    page.locator('.effect-roster').get_by_role('button',name='Bento',exact=False).click()
    page.get_by_role('button',name='+ Adicionar estado').click()
    page.get_by_role('textbox',name='Nome do estado').fill('Protegido')
    page.get_by_role('button',name='Fim do combate').click()
    page.get_by_role('button',name='Aplicar estado').click()
    page.locator('.effects-tag').get_by_text('Protegido').wait_for()
    proj.get_by_text('Protegido',exact=True).wait_for()
    page.get_by_role('button',name='Remover Protegido').click()
    proj.get_by_text('Protegido',exact=True).wait_for(state='detached')
    page.get_by_role('button',name='Voltar ao combate').click()
    page.once('dialog',lambda dd:dd.accept())
    page.get_by_role('button',name='Encerrar combate').click()
    page.get_by_role('button',name='Negociar',exact=False).click()
    page.locator('.shop-hud').wait_for()
    page.get_by_role('button',name='Comprar · 3 moedas').click()
    page.get_by_role('button',name='Mapa de treino × 1').wait_for()
    page.get_by_text('7 moedas',exact=True).wait_for()
    snapshot(page,'hud-v2-shop.png')
    assert not errors,errors
    print('PASS: command visible at 1366x768 and 1280x720; attack physical dice, effects target/end/remove and projector, merchant purchase and real inventory',flush=True)
    b.close()
