import sqlite3
from contextlib import closing
from uuid import uuid4
import pytest
from test_world_clock import client,setup,BASE
from test_operator import issue
from test_guided_combat import cmd
from backend.core.config import Settings
from backend.core.database import upgrade_database
from backend.core.backup import restore_database,backup_database

REC=BASE+'/recovery/backup'
OP='/api/v1/operator/campaign'


def test_restore_keeps_pending_action_and_campaign_revokes_old_pairing(tmp_path):
    original=Settings(tmp_path/'original.sqlite3');upgrade_database(original)
    with client(original) as c:
        h,v,w=setup(c);op=issue(c,h)
        cfg=dict(world_id=w.rsplit('/',1)[1],actors=['hero'],context='Contexto conhecido',confirmed=True)
        assert c.put(BASE+'/guided',headers=h,json=cfg).status_code==200
        assert c.put(w+'/combat/sheets/hero',headers=h,json=dict(revision=0,hp=3,max_hp=5,hero_points=2)).status_code==200
        assert c.post(w+'/clock/advance',headers=h,json=cmd(revision=0,minutes=60)).status_code==200
        assert c.post('/api/v1/operator/table/start',headers=op,json=cmd()).status_code==201
        d=c.get(OP,headers=op).json()
        rid=str(uuid4())
        r=c.post(OP+'/attempt',headers=op,json=dict(revision=d['revision'],request_id=rid,actor_id='hero',attempt='Vou observar.'))
        assert r.status_code==200,r.text
        state=r.json()
        assert c.post(REC,headers=v,json=dict(confirmed=True)).status_code==401
        assert c.post(REC,headers=op,json=dict(confirmed=True)).status_code==401
        assert c.post(REC,headers=h,json=dict(confirmed=False)).status_code==422
        r=c.post(REC,headers=h,json=dict(confirmed=True));assert r.status_code==201,r.text
        backup=tmp_path/'backups'/r.json()['filename']
        assert backup.is_file()
        assert c.get(OP,headers=op).json()==state
    restored=Settings(tmp_path/'restored.sqlite3')
    restore_database(backup,restored.database)
    with client(restored) as c:
        assert c.get('/health/ready').status_code==200
        assert c.get(OP,headers=op).status_code==401
        assert c.get(w,headers=h).status_code==401
        assert c.get(BASE+'/display/tv',headers=v).status_code==401
        auth=c.post(BASE+'/sessions',json={}).json()
        fresh={'Authorization':'Bearer '+auth['master_token']}
        newop=issue(c,fresh)
        assert c.put(BASE+'/guided',headers=fresh,json=cfg).status_code==200
        after=c.get(OP,headers=newop).json()
        assert after['pending']==state['pending']
        assert after['revision']>state['revision']
        assert c.get(w+'/clock',headers=fresh).json()['minute']==540
        table=c.get('/api/v1/operator/table',headers=newop).json()
        assert table['session']['number']==1
        assert table['party'][0]['sheet']['hp']==3
        assert table['party'][0]['sheet']['hero_points']==2
        assert c.get('/api/v1/operator',headers=newop).json()['handoff'] is None
        r=c.post(OP+'/plan',headers=newop,json=dict(revision=after['revision'],request_id=rid,plan=dict(category='inspection',instruction='Observar',test=None)))
        assert r.status_code==200,r.text
    with client(original) as c:
        assert c.get(OP,headers=op).json()==state
    with client(Settings(backup)) as c:
        assert c.get(OP,headers=op).json()==state


def test_restore_rejects_existing_invalid_and_incompatible_files(tmp_path):
    source=Settings(tmp_path/'source.sqlite3');upgrade_database(source)
    target=tmp_path/'target.sqlite3'
    target.write_bytes(b'do not overwrite')
    with pytest.raises(FileExistsError):restore_database(source.database,target)
    assert target.read_bytes()==b'do not overwrite'
    target.unlink()
    sidecar=tmp_path/'target.sqlite3-wal';sidecar.write_bytes(b'preserve')
    with pytest.raises(FileExistsError):restore_database(source.database,target)
    assert not target.exists() and sidecar.read_bytes()==b'preserve'
    sidecar.unlink()
    wrong=tmp_path/'wrong.sqlite3'
    with closing(sqlite3.connect(wrong)) as conn:
        conn.execute('CREATE TABLE unrelated (id INTEGER)')
        conn.commit()
    with pytest.raises(ValueError):restore_database(wrong,target)
    assert not target.exists()
    bad=tmp_path/'bad.sqlite3';bad.write_bytes(b'invalid database')
    with pytest.raises(sqlite3.DatabaseError):restore_database(bad,target)
    assert not target.exists()
    assert not list(tmp_path.glob('.bebox-restore-*'))
    copy=tmp_path/'copy.sqlite3';backup_database(source.database,copy)
    restore_database(copy,target)
    assert target.is_file()
    assert not (tmp_path/'target.sqlite3-wal').exists()
