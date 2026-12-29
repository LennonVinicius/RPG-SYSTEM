from uuid import uuid4
from backend.core.config import Settings
from backend.core.database import upgrade_database
from test_world_clock import client,setup,BASE


def request(**kw):
    return {'request_id':str(uuid4()),'confirmed':True,**kw}


def post(c,h,w,path,**kw):
    return c.post(w+'/inventory/'+path,headers=h,json=request(**kw))


def define(c,h,w,name,category,**kw):
    r=post(c,h,w,'items',name=name,category=category,**kw)
    assert r.status_code==200,r.text
    return r.json()['item_id']


def stock(c,h,w,aid,iid):
    return next((x['quantity'] for x in c.get(w+'/inventory',headers=h).json()['stock'] if x['actor_id']==aid and x['item_id']==iid),0)


def recipe(c,h,w,ingredient,product,**kw):
    r=post(c,h,w,'recipes',**({'name':'Receita de treino','output_id':product,'quantity':1,'materials':[{'item_id':ingredient,'quantity':2}],
                              'known_by':['hero'],'test':{'pool':2,'difficulty':1,'threshold':4},'consume_on_failure':False}|kw))
    assert r.status_code==200,r.text
    return r.json()['recipe_id']


def roll(a,b):
    return {'pool':2,'difficulty':1,'threshold':4,'initial':[a,b],'extra':[]}


def test_craft_atomically_delivers_to_maker_respects_space_and_idempotency(tmp_path):
    s=Settings(tmp_path/'craft.db');upgrade_database(s)
    with client(s) as c:
        h,v,w=setup(c);_,_,other=setup(c)
        i=define(c,h,w,'Erva','ingredient')
        o=define(c,h,w,'Tônico','potion',spaces=2,effect={'kind':'heal','hp':1})
        assert post(c,h,w,'acquire',actor_id='hero',item_id=i,quantity=4,source='gather',reason='Coleta confirmada.').status_code==200
        assert post(c,h,w,'capacity',actor_id='hero',spaces=4).status_code==200
        assert post(c,h,w,'capacity',actor_id='hero',spaces=3).status_code==409
        r=recipe(c,h,w,i,o)
        assert post(c,h,w,'craft',actor_id='merchant',recipe_id=r,safe_scene=True,roll=roll(5,5)).status_code==409
        assert post(c,h,w,'craft',actor_id='hero',recipe_id=r,safe_scene=True,roll=roll(5,5)|{'difficulty':0}).status_code==422
        assert post(c,h,w,'craft',actor_id='hero',recipe_id=r,safe_scene=True,roll=roll(2,2)).json()['success'] is False
        assert stock(c,h,w,'hero',i)==4 and stock(c,h,w,'hero',o)==0
        b=request(actor_id='hero',recipe_id=r,safe_scene=True,roll=roll(5,5))
        result=c.post(w+'/inventory/craft',headers=h,json=b)
        assert result.status_code==200 and result.json()['success'] is True
        assert result.json()['actor_id']=='hero'
        assert c.post(w+'/inventory/craft',headers=h,json=b).json()['replayed'] is True
        assert c.post(w+'/inventory/craft',headers=h,json=b|{'roll':roll(6,5)}).status_code==409
        assert stock(c,h,w,'hero',i)==2 and stock(c,h,w,'hero',o)==1
        assert stock(c,h,w,'merchant',o)==0
        assert post(c,h,w,'acquire',actor_id='hero',item_id=i,quantity=1,source='gather',reason='Coleta').status_code==409
        assert post(c,h,w,'craft',actor_id='hero',recipe_id=r,safe_scene=True,roll=roll(5,5)).status_code==200
        assert stock(c,h,w,'hero',i)==0 and stock(c,h,w,'hero',o)==2
        assert post(c,h,w,'craft',actor_id='hero',recipe_id=r,safe_scene=True,roll=roll(5,5)).status_code==409
        assert c.get(w+'/inventory',headers=v).status_code==401
        assert post(c,v,w,'craft',actor_id='hero',recipe_id=r,safe_scene=True,roll=roll(5,5)).status_code==401
        assert post(c,h,other,'craft',actor_id='hero',recipe_id=r,safe_scene=True,roll=roll(5,5)).status_code==404
        assert c.get(BASE+'/display/tv',headers=v).json()['revision']==0
    with client(s) as c:
        assert stock(c,h,w,'hero',o)==2


def test_capacity_protected_stock_consumable_and_timed_condition(tmp_path):
    s=Settings(tmp_path/'effects.db');upgrade_database(s)
    with client(s) as c:
        h,v,w=setup(c)
        assert c.put(w+'/combat/sheets/hero',headers=h,json={'revision':0,'hp':2,'max_hp':5,'hero_points':5}).status_code==200
        assert c.put(w+'/combat/sheets/merchant',headers=h,json={'revision':0,'hp':5,'max_hp':5}).status_code==200
        tonic=define(c,h,w,'Tônico','potion',effect={'kind':'heal','hp':2})
        focus=define(c,h,w,'Infusão','potion',effect={'kind':'condition','name':'Foco','duration':'turns','turns':1})
        quest=define(c,h,w,'Documento','quest')
        for iid in (tonic,focus,quest):
            assert post(c,h,w,'acquire',actor_id='hero',item_id=iid,quantity=1,source='loot',reason='Achado confirmado').status_code==200
        assert post(c,h,w,'capacity',actor_id='hero',spaces=3).status_code==200
        # Legacy gift/purchase respect capacity and leave money untouched on refusal.
        assert c.post(w+'/transfer',headers=h,json=request(kind='gift',source='merchant',destination='hero',item='map',quantity=1,success=True,witnesses=[])).status_code==409
        assert c.post(w+'/purchase',headers=h,json=request(buyer='hero',seller='merchant',item='map',quantity=1,unit_price=3)).status_code==409
        assert stock(c,h,w,'hero','coin')==20 and stock(c,h,w,'merchant','map')==1
        assert post(c,h,w,'discard',actor_id='hero',item_id=quest,quantity=1).status_code==409
        assert c.post(w+'/purchase',headers=h,json=request(buyer='merchant',seller='hero',item=quest,quantity=1,unit_price=3)).status_code==409
        b=request(actor_id='hero',target_id='hero',item_id=tonic,combat_revision=None)
        assert c.post(w+'/inventory/use',headers=h,json=b).json()['hp_recovered']==2
        assert c.post(w+'/inventory/use',headers=h,json=b).json()['replayed'] is True
        assert stock(c,h,w,'hero',tonic)==0
        assert next(a for a in c.get(w+'/combat',headers=h).json()['actors'] if a['id']=='hero')['sheet']['hp']==4
        assert post(c,h,w,'use',actor_id='hero',target_id='hero',item_id=focus,combat_revision=None).status_code==409
        assert c.post(w+'/combat/start',headers=h,json=request(revision=0,name='Teste',participants=[{'actor_id':'hero','initiative':4},{'actor_id':'merchant','initiative':1}])).status_code==200
        assert post(c,h,w,'acquire',actor_id='hero',item_id=tonic,quantity=1,source='loot',reason='Achado').status_code==409
        assert post(c,h,w,'use',actor_id='hero',target_id='hero',item_id=focus,combat_revision=1).status_code==200
        state=c.get(w+'/combat',headers=h).json()
        assert state['combat']['timed_conditions'][0]['remaining_turns']==1
        assert 'Foco' in next(a for a in state['actors'] if a['id']=='hero')['sheet']['conditions']
        assert stock(c,h,w,'hero',focus)==0
        assert c.post(w+'/combat/command',headers=h,json=request(revision=state['combat']['revision'],operation='advance')).status_code==200
        assert 'Foco' not in next(a for a in c.get(w+'/combat',headers=h).json()['actors'] if a['id']=='hero')['sheet']['conditions']


def test_failure_policy_and_output_capacity(tmp_path):
    s=Settings(tmp_path/'failure.db');upgrade_database(s)
    with client(s) as c:
        h,v,w=setup(c)
        m=define(c,h,w,'Pó','material')
        p=define(c,h,w,'Vidro','material',spaces=3)
        assert post(c,h,w,'acquire',actor_id='hero',item_id=m,quantity=2,source='reward',reason='Confirmado').status_code==200
        r=recipe(c,h,w,m,p,consume_on_failure=True)
        assert post(c,h,w,'capacity',actor_id='hero',spaces=2).status_code==200
        assert post(c,h,w,'craft',actor_id='hero',recipe_id=r,safe_scene=True,roll=roll(5,5)).status_code==409
        assert stock(c,h,w,'hero',m)==2
        assert post(c,h,w,'capacity',actor_id='hero',spaces=3).status_code==200
        failed=post(c,h,w,'craft',actor_id='hero',recipe_id=r,safe_scene=True,roll=roll(1,2))
        assert failed.status_code==200 and failed.json()['materials_consumed'] is True
        assert stock(c,h,w,'hero',m)==0 and stock(c,h,w,'hero',p)==0
        # A real world is never seeded with demo assets.
        assert post(c,h,w,'rehearsal-kit').status_code==409
