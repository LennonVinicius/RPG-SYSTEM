from uuid import uuid4
from test_world_clock import client,setup
from backend.core.config import Settings
from backend.core.database import upgrade_database


def body(**kw):return dict(request_id=str(uuid4()),confirmed=True)|kw


def test_player_sheet_and_equipment_cards(tmp_path):
    s=Settings(tmp_path/'print.db');upgrade_database(s)
    with client(s) as c:
        h,v,w=setup(c);p=w+'/print'
        assert c.put(w+'/combat/sheets/hero',headers=h,json=dict(revision=0,hp=3,max_hp=5,hero_points=4,attributes={'Teimosia':5})).status_code==200
        assert c.post(w+'/equipment/abilities',headers=h,json=body(actor_id='hero',name='Passo',attribute='Esperteza',weight=1,effect='<teste>',cost='1 PH')).status_code==201
        iid=c.post(w+'/equipment',headers=h,json=body(name='Espada',owner_id='hero',slot='weapon',properties='+1',history='SECRET_LORE')).json()['item_id']
        r=c.get(p+'/sheet/hero?revision=1',headers=h)
        assert r.status_code==200 and 'Teimosia' in r.text and '&lt;teste&gt;' in r.text
        assert 'SECRET_LORE' not in r.text and 'Mercador' not in r.text
        assert c.get(p+'/sheet/hero?revision=0',headers=h).status_code==409
        assert c.get(p+'/sheet/merchant?revision=1',headers=h).status_code==422
        assert c.get(p+'/sheet/hero?revision=1',headers=v).status_code==401
        b={'actor_id':'hero','items':[iid],'confirmed':True}
        r=c.post(p+'/cards',headers=h,json=b)
        assert r.status_code==200 and 'Espada' in r.text and '+1' in r.text and 'SECRET_LORE' not in r.text
        assert c.post(p+'/cards',headers=h,json=b|{'confirmed':False}).status_code==422
        assert c.post(p+'/cards',headers=v,json=b).status_code==401


def test_print_map_only_selected_areas(tmp_path):
    s=Settings(tmp_path/'print.db');upgrade_database(s)
    with client(s) as c:
        h,v,w=setup(c);p=w+'/print/map'
        layout={'revision':0,'confirmed':True,'areas':[{'id':'a','name':'Praça','x':125,'y':225},{'id':'b','name':'Loja','x':400,'y':225},{'id':'c','name':'SECRET_ROOM','x':675,'y':225}],'edges':[['a','b'],['b','c']]}
        assert c.put(w+'/map/layout',headers=h,json=layout).status_code==200
        before=c.get(w+'/map',headers=h).json()
        b={'revision':1,'areas':['a','b'],'confirmed':True}
        r=c.post(p,headers=h,json=b)
        assert r.status_code==200 and 'Praça' in r.text and 'Loja' in r.text
        assert 'SECRET_ROOM' not in r.text and r.text.count('<line ')==1 and r.text.count('<rect ')==2
        assert c.post(p,headers=h,json=b|{'revision':0}).status_code==409
        assert c.post(p,headers=h,json=b|{'areas':['a','missing']}).status_code==422
        assert c.post(p,headers=v,json=b).status_code==401
        assert c.get(w+'/map',headers=h).json()==before
        assert c.get('/studio/print').status_code==200
