from uuid import uuid4
from test_world_clock import client, setup, BASE
from backend.core.config import Settings
from backend.core.database import upgrade_database


def body(**kw):
    return dict(request_id=str(uuid4()),confirmed=True)|kw


def test_campaign_continuity_and_recap(tmp_path):
    s=Settings(tmp_path/'campaign.db');upgrade_database(s)
    with client(s) as c:
        h,v,w=setup(c);path=w+'/campaign-sessions';b=body(title='Chegada')
        r=c.post(path,headers=h,json=b);assert r.status_code==201
        sid=r.json()['session_id'];assert r.json()['number']==1
        assert c.post(path,headers=h,json=b).json()['replayed'] is True
        assert c.post(path,headers=h,json=body(title='Outra')).status_code==409
        assert c.post(path+'/'+sid+'/publish',headers=h,json=body(target='tv')).status_code==409
        assert c.post(w+'/clock/advance',headers=h,json=body(revision=0,minutes=90)).status_code==200
        assert c.delete(BASE+'/sessions/current',headers=h).status_code==200
    with client(s) as c:
        auth=c.post(BASE+'/sessions',json={}).json();h,v=({'Authorization':'Bearer '+t} for t in (auth['master_token'],auth['viewers']['tv']))
        assert c.get(path,headers=h).json()[0]['ended_minute'] is None
        b=body(public_summary='Encontramos um mapa.',private_notes='PRIVATE_SENTINEL')
        assert c.post(path+'/'+sid+'/finish',headers=h,json=b).json()['minute']==570
        assert c.post(path+'/'+sid+'/finish',headers=h,json=b).json()['replayed'] is True
        assert c.post(path+'/'+sid+'/finish',headers=h,json=body(public_summary='Outra')).status_code==409
        p=body(target='tv');assert c.post(path+'/'+sid+'/publish',headers=h,json=p).status_code==200
        public=c.get(BASE+'/display/tv',headers=v).json()
        assert public['snapshot']['document_view']['sections']==['Encontramos um mapa.']
        assert 'PRIVATE_SENTINEL' not in str(public) and sid not in str(public)
        assert c.post(path+'/'+sid+'/publish',headers=h,json=p).json()['replayed'] is True
        assert c.get(BASE+'/display/tv',headers=v).json()==public
        assert c.post(path,headers=h,json=body(title='Retorno')).json()['number']==2
        assert c.get(w+'/clock',headers=h).json()['minute']==570


def test_campaign_permissions_and_world_scope(tmp_path):
    s=Settings(tmp_path/'campaign.db');upgrade_database(s)
    with client(s) as c:
        h,v,w=setup(c);_,_,other=setup(c);path=w+'/campaign-sessions'
        assert c.get(path,headers=v).status_code==401
        assert c.post(path,headers=v,json=body(title='x')).status_code==401
        assert c.post(path,headers=h,json=body(title=' ',confirmed=False)).status_code==422
        sid=c.post(path,headers=h,json=body(title='x')).json()['session_id']
        assert c.post(other+'/campaign-sessions/'+sid+'/finish',headers=h,json=body(public_summary='x')).status_code==404
        assert c.post(path+'/'+sid+'/finish',headers=v,json=body(public_summary='x')).status_code==401
        assert c.get(other+'/campaign-sessions',headers=h).json()==[]
        assert c.get('/studio/campaign').status_code==200
        assert c.get('/live/assets/campaign.js').status_code==200
