import io

from fastapi.testclient import TestClient
from PIL import Image, PngImagePlugin
from backend.core.config import Settings
from backend.core.database import upgrade_database
from backend.core.backup import backup_database
from backend.main import create_app
from backend.cinema import art

BASE = '/api/v1/director'
ART = BASE + '/art'


def client(settings):
    return TestClient(create_app(settings), base_url='http://localhost', client=('127.0.0.1', 12345))


def session(c):
    s = c.post(BASE+'/sessions', json={}).json()
    return tuple({'Authorization':'Bearer '+t} for t in (s['master_token'], s['viewers']['tv'], s['viewers']['projector']))


def png(size=(32,24)):
    b=io.BytesIO(); meta=PngImagePlugin.PngInfo();meta.add_text('Comment','PRIVATE_SENTINEL')
    Image.new('RGBA',size,(240,100,60,128)).save(b,format='PNG',pnginfo=meta)
    return b.getvalue()


def create(c,h,**kw):
    r=c.post(ART,headers=h,json=dict(title='Arte teste',scene_id='bakery',rights_note='RIGHTS_SENTINEL') | kw)
    assert r.status_code==201,r.text
    return r.json()['id']


def attach(c,h,aid,data=None,mime='image/png'):
    return c.put(ART+'/'+aid+'/image',headers={**h,'Content-Type':mime},content=png() if data is None else data)


def publication(bg,portrait=None,**kw):
    return dict(scene_id='bakery',background=bg,portrait=portrait,line='Olá!',target='tv',confirmed=True) | kw


def test_import_normalizes_and_persists_in_backup(tmp_path):
    s=Settings(tmp_path/'art.sqlite3');upgrade_database(s)
    with client(s) as c:
        h,_,_=session(c);aid=create(c,h)
        assert attach(c,h,aid).status_code==200
        data=c.get(ART+'/'+aid+'/image',headers=h).content
        with Image.open(io.BytesIO(data)) as im:
            assert im.size==(32,24) and im.getpixel((0,0))==(240,100,60,128)
            assert 'Comment' not in im.info
        assert b'PRIVATE_SENTINEL' not in data
        assert attach(c,h,aid).status_code==409
    backup=tmp_path/'backup.sqlite3';backup_database(s.database,backup)
    with client(Settings(backup)) as c:
        h,_,_=session(c)
        assert c.get(ART+'/'+aid+'/image',headers=h).content==data


def test_only_current_published_images_are_accessible(tmp_path):
    s=Settings(tmp_path/'art.sqlite3');upgrade_database(s)
    with client(s) as c:
        h,tv,projector=session(c)
        bg=create(c,h);portrait=create(c,h,scene_id=None,character_id='baker',expression='neutro');hidden=create(c,h,title='Oculto')
        for aid in (bg,portrait,hidden):assert attach(c,h,aid).status_code==200
        url=lambda target,aid,revision=1:BASE+'/display/'+target+'/art/'+aid+'?revision='+str(revision)
        assert c.get(url('tv',bg,0),headers=tv).status_code==404
        assert c.post(ART+'/publish',headers=h,json=publication(bg,portrait)).status_code==200
        view=c.get(BASE+'/display/tv',headers=tv).json()
        assert view['snapshot']['art_view']=={'background':bg,'portrait':portrait}
        assert hidden not in str(view) and 'RIGHTS_SENTINEL' not in str(view)
        assert c.get(url('tv',bg),headers=tv).status_code==200
        assert c.get(url('tv',portrait),headers=tv).status_code==200
        assert c.get(url('tv',hidden),headers=tv).status_code==404
        assert c.get(url('tv',bg),headers=projector).status_code==401
        assert c.get(url('projector',bg),headers=projector).status_code==404
        assert c.get(ART,headers=tv).status_code==401
        assert c.get(ART+'/'+bg+'/image',headers=tv).status_code==401
        assert c.put(BASE+'/displays',headers=h,json={'targets':['tv'],'snapshot':{'kind':'blank'}}).status_code==200
        assert c.get(url('tv',bg),headers=tv).status_code==404
        assert c.get(url('tv',bg,2),headers=tv).status_code==404


def test_invalid_assets_and_limits(tmp_path,monkeypatch):
    s=Settings(tmp_path/'art.sqlite3');upgrade_database(s)
    with client(s) as c:
        h,tv,_=session(c);aid=create(c,h)
        assert c.post(ART,headers=h,json={'title':'x','scene_id':'bakery','character_id':'baker','rights_note':'x'}).status_code==422
        assert c.post(ART,headers=h,json={'title':'x','character_id':'baker','expression':'unknown','rights_note':'x'}).status_code==422
        assert attach(c,h,aid,b'not an image').status_code==422
        assert attach(c,h,aid,b'<svg/>','image/svg+xml').status_code==415
        assert attach(c,tv,aid).status_code==401
        with monkeypatch.context() as mp:
            mp.setattr(art,'MAX_PIXELS',100)
            assert attach(c,h,aid).status_code==422
        with monkeypatch.context() as mp:
            mp.setattr(art,'MAX_TOTAL',1)
            assert attach(c,h,aid).status_code==409
        assert c.post(ART+'/publish',headers=h,json=publication(aid)).status_code==422
        assert attach(c,h,aid).status_code==200
        assert c.post(ART+'/publish',headers=h,json=publication(aid,scene_id='tavern')).status_code==422
        assert c.post(ART+'/publish',headers=h,json=publication(aid,aid)).status_code==422
        assert c.post(ART+'/publish',headers=h,json=publication(aid,confirmed=False)).status_code==422
        assert c.get('/studio/art').status_code==200
        assert c.get('/live/assets/art.js').status_code==200
