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
