from uuid import uuid4
from test_world_clock import client,BASE
from test_guided_npc import setup_contact
from test_guided_effects import stock,inspect
from backend.core.config import Settings
from backend.core.database import upgrade_database

PATH='/api/v1/operator/desk'

def test_prepared_shop_buy_sell_and_display(tmp_path):
    s=Settings(tmp_path/'shop.db');upgrade_database(s)
    with client(s) as c:
        h,v,w,op,lid=setup_contact(c)
        cfg=c.get(BASE+'/guided/'+w.rsplit('/',1)[1],headers=h).json()['configuration']
        cfg.update(world_id=w.rsplit('/',1)[1],confirmed=True,seats=['hero',None,None,None],shops=[dict(location_id=lid,npc_id='merchant',item_id='map',buy_price=5,sell_price=3)])
        assert c.put(BASE+'/guided',headers=h,json=cfg).status_code==200
        d=c.get(PATH,headers=op).json()
        assert d['contacts']==[dict(id='merchant',name='Mercador',shop=True)]
        assert c.post(PATH+'/show',headers=op,json=dict(token=d['token'],npc_id='merchant',kind='shop',confirmed=True)).status_code==200
        display=c.get(BASE+'/display/tv',headers=v).json()
        assert display['snapshot']['kind']=='shop'
        assert display['party_view'][0]['name']=='Viajante'
        assert 'coins' not in display['party_view'][0]
        body=dict(token=d['token'],actor_id='hero',npc_id='merchant',item_id='map',direction='buy',quantity=1,unit_price=5,request_id=str(uuid4()),confirmed=True)
        assert c.post(PATH+'/deal',headers=op,json=body|{'unit_price':1}).status_code==409
        assert c.post(PATH+'/deal',headers=op,json=body).status_code==200
        assert c.post(PATH+'/deal',headers=op,json=body).json()['replayed']
        assert stock(c,h,w,'hero','coin')==15 and stock(c,h,w,'hero','map')==1
        assert c.post(PATH+'/deal',headers=op,json=body|{'request_id':str(uuid4())}).status_code==409
        assert stock(c,h,w,'hero','coin')==15
        assert c.post(PATH+'/deal',headers=op,json=body|dict(direction='sell',unit_price=3,request_id=str(uuid4()))).status_code==200
        assert stock(c,h,w,'hero','coin')==18 and stock(c,h,w,'hero','map')==0
        assert inspect(c,h,w,'hero','coin')['difference']==0
        assert inspect(c,h,w,'merchant','map')['difference']==0
        assert c.get(PATH,headers=v).status_code==401


def test_desk_small_portraits_and_scene_thumbnails_are_scoped(tmp_path):
    import io
    from PIL import Image
    from test_art_assets import create,attach,png
    s=Settings(tmp_path/'thumbs.db');upgrade_database(s)
    with client(s) as c:
        h,v,w,op,lid=setup_contact(c)
        ready=create(c,h,scene_id=None,character_id='smith',expression='neutro')
        hidden=create(c,h,scene_id=None,character_id='baker',expression='neutro')
        for aid in (ready,hidden):
            assert attach(c,h,aid,png((640,480))).status_code==200
        cfg=c.get(BASE+'/guided/'+w.rsplit('/',1)[1],headers=h).json()['configuration']
        cfg.update(world_id=w.rsplit('/',1)[1],confirmed=True,hero_portraits={'hero':ready})
        assert c.put(BASE+'/guided',headers=h,json=cfg|{'hero_portraits':{'merchant':hidden}}).status_code==422
        assert c.put(BASE+'/guided',headers=h,json=cfg).status_code==200
        data=c.get(PATH,headers=op).json()
        assert data['actors'][0]['portrait']==ready and hidden not in str(data)
        path=PATH+'/thumbnail/'
        r=c.get(path+ready,headers=op)
        assert r.status_code==200 and r.headers['content-type']=='image/webp'
        with Image.open(io.BytesIO(r.content)) as image:
            assert image.size==(256,192)
        assert c.get(path+hidden,headers=op).status_code==404
        assert c.get(path+ready,headers=v).status_code==401
        cfg['seats']=['hero',None,None,None]
        assert c.put(BASE+'/guided',headers=h,json=cfg).status_code==200
        d=c.get(PATH,headers=op).json()
        assert c.post(PATH+'/show',headers=op,json=dict(token=d['token'],npc_id='merchant',kind='scene',confirmed=True)).status_code==200
        display=c.get(BASE+'/display/tv',headers=v).json()
        assert display['party_view'][0]['portrait']==ready
        viewer_path=BASE+'/display/tv/portrait/'
        suffix='?revision='+str(display['revision'])
        assert c.get(viewer_path+ready+suffix,headers=v).status_code==200
        assert c.get(viewer_path+hidden+suffix,headers=v).status_code==404
        assert c.put(BASE+'/guided',headers=h,json=cfg|{'hero_portraits':{}}).status_code==200
        assert c.get(viewer_path+ready+suffix,headers=v).status_code==404
        assert c.get(path+ready,headers=op).status_code==404


def test_desk_manual_conversation_persists_once_and_preserves_map(tmp_path):
    s=Settings(tmp_path/'desk-talk.db');upgrade_database(s)
    with client(s) as c:
        h,v,w,op,lid=setup_contact(c)
        d=c.get(PATH,headers=op).json()
        b=dict(token=d['token'],actor_id='hero',npc_id='merchant',player_line='Bom dia!',reply_line='Bem-vindo à loja.',request_id=str(uuid4()),confirmed=True)
        assert c.post(PATH+'/dialogue',headers=op,json=b|{'npc_id':'witness'}).status_code==403
        r=c.post(PATH+'/dialogue',headers=op,json=b)
        assert r.status_code==200,r.text
        assert c.post(PATH+'/dialogue',headers=op,json=b).json()['replayed']
        assert c.post(PATH+'/dialogue',headers=op,json=b|{'reply_line':'Outra fala'}).status_code==409
        assert c.get(BASE+'/display/tv',headers=v).json()['snapshot']['line']=='Bem-vindo à loja.'
        assert 'Bem-vindo à loja.' in str(c.get(w+'/knowledge/hero',headers=h).json())
        assert 'Bem-vindo à loja.' in str(c.get(w+'/knowledge/merchant',headers=h).json())
        assert 'Bem-vindo à loja.' not in str(c.get(w+'/knowledge/witness',headers=h).json())
        assert c.get('/api/v1/operator/campaign',headers=op).json()['pending'] is None
