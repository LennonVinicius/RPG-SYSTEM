from uuid import uuid4
from test_world_clock import client,setup,BASE
from test_operator import issue
from backend.core.config import Settings
from backend.core.database import upgrade_database

ADMIN=BASE+'/guided'
OP='/api/v1/operator/campaign'


def option(kind='theft',**kw):
    return dict(id='offer',actor_id='hero',kind=kind,label='Interagir com mapa',counterparty_id='merchant',item_id='map',quantity=1)|kw


def configure(c,h,w,offers):
    return c.put(ADMIN,headers=h,json=dict(world_id=w.rsplit('/',1)[1],actors=['hero'],context='Contexto público',confirmed=True,opportunities=offers))


def begin(c,op,kind,test):
    revision=c.get(OP,headers=op).json()['revision']
    rid=str(uuid4())
    r=c.post(OP+'/attempt',headers=op,json=dict(revision=revision,request_id=rid,actor_id='hero',attempt='Tento a interação',opportunity_id='offer'))
    assert r.status_code==200,r.text
    rev=r.json()['revision']
    plan=dict(category='theft' if kind=='theft' else 'commerce',instruction='Resolver',test=test)
    return rid,c.post(OP+'/plan',headers=op,json=dict(revision=rev,request_id=rid,plan=plan))


def finish(c,op,rid):
    state=c.get(OP,headers=op).json()
    r=c.post(OP+'/finish',headers=op,json=dict(revision=state['revision'],request_id=rid,confirmed=True,narration=dict(speaker='Narrador',narration='A interação terminou.')))
    assert r.status_code==200,r.text


def stock(c,h,w,aid,iid):
    rows=c.get(w,headers=h).json()['inventory']
    return next((r['quantity'] for r in rows if r['actor_id']==aid and r['item_id']==iid),0)


def inspect(c,h,w,aid,iid):
    return c.post(w+'/inspect',headers=h,json=dict(request_id=str(uuid4()),confirmed=True,actor_id=aid,item=iid)).json()


def test_undetected_theft_atomic_persisted_and_no_private_projection(tmp_path):
    s=Settings(tmp_path/'effects.db');upgrade_database(s)
    with client(s) as c:
        h,v,w=setup(c);op=issue(c,h)
        assert configure(c,h,w,[option()]).status_code==200
        p=c.get(OP,headers=op).json()
        assert p['opportunities']==[dict(id='offer',actor_id='hero',kind='theft',label='Interagir com mapa',quantity=1)]
        rid,r=begin(c,op,'theft',dict(pool=2,difficulty=1,threshold=4))
        assert r.status_code==200,r.text
        b=dict(revision=r.json()['revision'],request_id=rid,confirmed=True,roll=dict(pool=2,difficulty=1,threshold=4,initial=[4,6]))
        assert c.post(OP+'/roll',headers=op,json=b).json()['pending']['effect']['status']=='applied'
        assert c.post(OP+'/roll',headers=op,json=b).status_code==409
        assert 'merchant' not in str(c.get(OP+'/prompt',headers=op).json())
        assert stock(c,h,w,'hero','map')==1 and stock(c,h,w,'merchant','map')==0
        assert c.get(w+'/knowledge/merchant',headers=h).json()['observations']==[]
        assert inspect(c,h,w,'merchant','map')['difference']==-1
        assert inspect(c,h,w,'hero','map')['difference']==0
    with client(s) as c:
        assert c.get(OP,headers=op).json()['pending']['effect']['status']=='applied'
        finish(c,op,rid)
        assert stock(c,h,w,'hero','map')==1


def test_purchase_and_gift_and_blocked_payment(tmp_path):
    s=Settings(tmp_path/'effects.db');upgrade_database(s)
    with client(s) as c:
        h,v,w=setup(c);op=issue(c,h)
        assert configure(c,h,w,[option('purchase',unit_price=5)]).status_code==200
        rid,r=begin(c,op,'purchase',None)
        assert r.status_code==200 and r.json()['pending']['effect']['status']=='applied'
        assert stock(c,h,w,'hero','coin')==15 and stock(c,h,w,'merchant','coin')==105
        finish(c,op,rid)
        # The second leg lacks stock; both legs must roll back.
        rid,r=begin(c,op,'purchase',None)
        assert r.json()['pending']['effect']['status']=='blocked'
        assert stock(c,h,w,'hero','coin')==15 and stock(c,h,w,'merchant','coin')==105
        finish(c,op,rid)
        assert configure(c,h,w,[option('gift')]).status_code==200
        rid,r=begin(c,op,'gift',None)
        assert r.json()['pending']['effect']['status']=='applied'
        finish(c,op,rid)
        assert stock(c,h,w,'hero','map')==0 and stock(c,h,w,'merchant','map')==1
        assert inspect(c,h,w,'hero','map')['difference']==0
        assert inspect(c,h,w,'merchant','map')['difference']==0


def test_theft_requires_roll_and_failed_roll_no_transfer(tmp_path):
    s=Settings(tmp_path/'effects.db');upgrade_database(s)
    with client(s) as c:
        h,v,w=setup(c);op=issue(c,h)
        assert configure(c,h,w,[option()]).status_code==200
        rid,r=begin(c,op,'theft',None)
        assert r.status_code==422
        rev=c.get(OP,headers=op).json()['revision']
        p=dict(category='theft',instruction='Teste',test=dict(pool=1,difficulty=1,threshold=4))
        r=c.post(OP+'/plan',headers=op,json=dict(revision=rev,request_id=rid,plan=p))
        b=dict(revision=r.json()['revision'],request_id=rid,confirmed=True,roll=dict(pool=1,difficulty=1,threshold=4,initial=[4]))
        assert c.post(OP+'/roll',headers=op,json=b).json()['pending']['effect']['status']=='failed'
        assert stock(c,h,w,'merchant','map')==1
        assert c.get(w+'/knowledge/merchant',headers=h).json()['observations']==[]
        finish(c,op,rid)
