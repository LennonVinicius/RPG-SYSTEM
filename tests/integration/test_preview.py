from scripts.preview import prepare,BASE,OP
from backend.core.config import Settings
from backend.core.database import upgrade_database
from test_world_clock import client

def test_real_preview_bootstrap(tmp_path):
    s=Settings(tmp_path/'preview.db');upgrade_database(s)
    with client(s) as c:
        def call(method,path,body=None,token=None):
            r=c.request(method,path,json=body,headers={'Authorization':'Bearer '+token} if token else {})
            assert r.status_code in (200,201), (path,r.status_code,r.text)
            return r.json()
        session,token,wid=prepare(call,combat=True)
        assert len(call('GET',OP+'/table',token=token)['party'])==4
        assert call('GET',OP+'/table',token=token)['quests'][0]['status']=='active'
        assert call('GET',OP+'/combat',token=token)['active']
        assert call('GET',BASE+'/display/tv',token=session['viewers']['tv'])['snapshot']['kind']=='dialogue'
        assert call('GET',BASE+'/display/projector',token=session['viewers']['projector'])['snapshot']['kind']=='map'
        assert c.get(BASE+'/worlds/'+wid,headers={'Authorization':'Bearer '+token}).status_code==401


def test_preview_trade_updates_only_purchaser_seat_and_preserves_map(tmp_path,monkeypatch):
    from uuid import uuid4
    from backend.director import party_display
    s=Settings(tmp_path/'preview-shop.db');upgrade_database(s)
    with client(s) as c:
        def call(method,path,body=None,token=None):
            r=c.request(method,path,json=body,headers={'Authorization':'Bearer '+token} if token else {})
            assert r.status_code in (200,201),(path,r.status_code,r.text)
            return r.json()
        session,token,wid=prepare(call)
        desk=call('GET',OP+'/desk',token=token)
        call('POST',OP+'/desk/show',dict(token=desk['token'],npc_id='merchant',kind='shop',confirmed=True),token)
        projector=session['viewers']['projector'];tv=session['viewers']['tv']
        before=call('GET',BASE+'/display/projector',token=projector)
        body=dict(token=desk['token'],actor_id='scout',npc_id='merchant',item_id='map',direction='buy',quantity=1,unit_price=3,request_id=str(uuid4()),confirmed=True)
        result=call('POST',OP+'/desk/deal',body,token)
        assert result['balance_before']==10 and result['coins']==7
        after=call('GET',BASE+'/display/projector',token=projector)
        assert before['snapshot']==after['snapshot'] and before['revision']==after['revision']
        assert after['party_view'][1]['coins']==7 and after['party_view'][1]['trade']['balance_before']==10
        assert len([a for a in after['party_view'] if 'trade' in a])==1
        assert all('trade' not in a and 'coins' not in a for a in call('GET',BASE+'/display/tv',token=tv)['party_view'])
        assert call('GET',OP+'/desk',token=token)['actors'][1]['items']['map']==1
        monkeypatch.setattr(party_display,'time',lambda:result['trade_at']+20)
        assert all('trade' not in a for a in call('GET',BASE+'/display/projector',token=projector)['party_view'])


def test_browser_sample_workflow_opens_real_shop_and_map(tmp_path):
    from uuid import uuid4
    s=Settings(tmp_path/'browser-sample.db');upgrade_database(s)
    with client(s) as c:
        def call(method,path,body=None,token=None):
            r=c.request(method,path,json=body,headers={'Authorization':'Bearer '+token} if token else {})
            assert r.status_code in (200,201),(path,r.status_code,r.text)
            return r.json()
        session=call('POST',BASE+'/sessions',{})
        m=session['master_token'];p=call('GET',BASE+'/sample-package',token=m)
        token=call('POST',BASE+'/operator',{},m)['operator_token']
        wid=call('POST',BASE+'/campaign-import',dict(package=p,request_id=str(uuid4()),confirmed=True),m)['world_id']
        call('PUT',BASE+'/guided',dict(world_id=wid,confirmed=True,**p['configuration']),m)
        state=call('GET',OP+'/desk',token=token)
        call('POST',OP+'/campaign/map',dict(token=state['map_token'],target='projector',confirmed=True),token)
        call('POST',OP+'/desk/show',dict(token=state['token'],npc_id='merchant',kind='shop',confirmed=True),token)
        state=call('GET',OP+'/desk',token=token)
        assert len(state['actors'])==4 and state['preview']['snapshot']['kind']=='shop'
        assert call('GET',BASE+'/display/projector',token=session['viewers']['projector'])['snapshot']['kind']=='map'
        assert len(call('GET',BASE+'/display/tv',token=session['viewers']['tv'])['party_view'])==4
