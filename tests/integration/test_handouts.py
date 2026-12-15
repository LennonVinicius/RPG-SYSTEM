from uuid import uuid4
from test_world_clock import client, setup, BASE
from backend.core.config import Settings
from backend.core.database import upgrade_database


def body(**kw):return dict(request_id=str(uuid4()),confirmed=True)|kw


def create(c,h,w,**kw):
    return c.post(w+'/documents',headers=h,json=body(title='Carta <antiga>',category='letter',sections=['Olá! <script>alert(1)</script>', 'SECRET_SECTION'],private_notes='PRIVATE_NOTE')|kw)


def command(c,h,path,rev,op,**kw):
    return c.post(path+'/command',headers=h,json=body(revision=rev,operation=op)|kw)


def test_discovered_only_print_and_public_snapshot(tmp_path):
    s=Settings(tmp_path/'documents.db');upgrade_database(s)
    with client(s) as c:
        h,v,w=setup(c);r=create(c,h,w);assert r.status_code==201
        did=r.json()['document_id'];path=w+'/documents/'+did
        assert c.get(path+'/print?revision=1',headers=h).status_code==409
        assert command(c,h,path,1,'publish',target='tv').status_code==409
        b=body(revision=1,operation='reveal',section=0)
        assert c.post(path+'/command',headers=h,json=b).json()['revision']==2
        assert c.post(path+'/command',headers=h,json=b).json()['replayed'] is True
        assert command(c,h,path,2,'reveal',section=0).status_code==409
        page=c.get(path+'/print?revision=2',headers=h)
        assert page.status_code==200 and '&lt;script&gt;' in page.text and '<script>' not in page.text
        assert 'SECRET_SECTION' not in page.text and 'PRIVATE_NOTE' not in page.text
        assert 'size:A4' in page.text and 'attachment' in page.headers['content-disposition']
        assert command(c,h,path,2,'publish',target='tv').status_code==200
        public=c.get(BASE+'/display/tv',headers=v).json()
        assert public['snapshot']['document_view']['sections']==['Olá! <script>alert(1)</script>']
        assert 'SECRET_SECTION' not in str(public) and 'PRIVATE_NOTE' not in str(public) and did not in str(public)
        assert command(c,h,path,2,'reveal',section=1).status_code==200
        assert c.get(BASE+'/display/tv',headers=v).json()==public
        assert c.get(path+'/print?revision=2',headers=h).status_code==409
        assert 'SECRET_SECTION' in c.get(path+'/print?revision=3',headers=h).text
    with client(s) as c:
        assert c.get(w+'/documents',headers=h).json()[0]['revealed']==[0,1]


def test_prerequisite_permissions_and_validation(tmp_path):
    s=Settings(tmp_path/'documents.db');upgrade_database(s)
    with client(s) as c:
        h,v,w=setup(c);_,_,other=setup(c)
        event=c.post(w+'/story-events',headers=h,json=body(title='Chegada',private_plan='Plano')).json()['event_id']
        assert create(c,h,other,prerequisite_id=event).status_code==404
        assert create(c,h,w,sections=[]).status_code==422
        assert create(c,h,w,sections=['x'*1501]).status_code==422
        assert create(c,v,w).status_code==401
        did=create(c,h,w,prerequisite_id=event).json()['document_id'];path=w+'/documents/'+did
        assert command(c,h,path,1,'reveal',section=0).status_code==409
        assert c.post(w+'/story-events/'+event+'/resolve',headers=h,json=body(decision='fire',private_result='Ocorreu')).status_code==200
        assert command(c,h,path,1,'reveal',section=7).status_code==422
        assert command(c,h,path,1,'reveal',section=0).status_code==200
        assert c.get(path+'/print?revision=2',headers=v).status_code==401
        assert c.get(w+'/documents',headers=v).status_code==401
        assert c.get(other+'/documents',headers=h).json()==[]
        assert c.get('/studio/documents').status_code==200 and c.get('/live/assets/documents.js').status_code==200
