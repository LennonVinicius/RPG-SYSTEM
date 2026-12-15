"""Run the real application with a fresh, synthetic, loopback-only rehearsal."""
import argparse
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import time
from urllib.request import Request, urlopen, ProxyHandler, build_opener
from urllib.error import URLError
from uuid import uuid4
import webbrowser

ROOT=Path(__file__).resolve().parents[1]
BASE='/api/v1/director'
OP='/api/v1/operator'

def command(**fields):
    return dict(request_id=str(uuid4()),confirmed=True,**fields)

def package():
    players=['hero','scout','mage','bard']
    actors=[dict(id=aid,name=name,kind='pc',sheet=dict(hp=5,max_hp=5,hero_points=5,attributes={'Teimosia':3,'Esperteza':3,'Confusão':3}))
            for aid,name in zip(players,['Viajante','Exploradora','Mago','Barda'])]
    actors.extend([
        dict(id='merchant',name='Mercador',kind='npc',profile=dict(name='Mercador',occupation='Comerciante',public_description='Vende mapas e provisões.')),
        dict(id='guardian',name='Guardião de treino',kind='npc',sheet=dict(hp=5,max_hp=5))])
    layout=dict(areas=[dict(id='entry',name='Entrada',x=125,y=225),dict(id='hall',name='Praça',x=400,y=225),dict(id='shop',name='Balcão',x=675,y=225)],edges=[['entry','hall'],['hall','shop']])
    opportunities=[dict(id='buy_'+aid,actor_id=aid,kind='purchase',label='Comprar mapa (3 moedas)',counterparty_id='merchant',item_id='map',quantity=1,unit_price=3) for aid in players]
    return dict(version=1,name='Bebox RPG — ensaio fictício',actors=actors,
        items=[dict(id='coin',name='Moedas'),dict(id='map',name='Mapa de treino')],
        stock=[dict(actor_id=aid,item_id='coin',quantity=10) for aid in players]+[dict(actor_id='merchant',item_id='map',quantity=8),dict(actor_id='merchant',item_id='coin',quantity=40)],
        locations=[dict(id='square',name='Praça de ensaio',scene_id='bakery',layout=layout,positions={**{aid:'entry' for aid in players},'merchant':'shop','guardian':'hall'})],
        quests=[dict(id='practice',title='Conheça a praça',description='Converse com o mercador e explore as áreas.',private_notes='Missão fictícia de ensaio.',objectives=['Conversar com o mercador','Visitar a praça'])],
        documents=[dict(id='welcome',title='Bilhete de boas-vindas',category='letter',sections=['Este é um mundo fictício de ensaio. Explore livremente!'])],
        start_location='square',start_minute=600,
        configuration=dict(actors=players,seats=players,context='Uma praça tranquila, com um mercador de mapas e um guardião de treino. Este mundo não faz parte da campanha.',scene='bakery',
            exploration=dict(location_id='square',areas=['entry','hall','shop']),contacts=[dict(actor_id='merchant',location_id='square')],
            opportunities=opportunities,shops=[dict(location_id='square',npc_id='merchant',item_id='map',buy_price=3,sell_price=2)],combat_access=dict(npcs=['guardian'],defeat_condition='Derrotado',bosses=[dict(actor_id='guardian',attack=dict(name='Golpe de treino',test=dict(pool=2,difficulty=0,threshold=4)),phases=[dict(at_or_below_percent=60,name='Resistência',narration='O guardião muda de postura.',attack=dict(name='Golpe firme',test=dict(pool=3,difficulty=1,threshold=4)))])])))

def prepare(call,combat=False):
    # Uses the same HTTP endpoints as the application, not browser mock data.
    session=call('POST',BASE+'/sessions',{})
    master=session['master_token']
    token=call('POST',BASE+'/operator',{},master)['operator_token']
    p=package()
    wid=call('POST',BASE+'/campaign-import',command(package=p),master)['world_id']
    w=BASE+'/worlds/'+wid
    call('PUT',BASE+'/guided',dict(world_id=wid,confirmed=True,**p['configuration']),master)
    call('POST',w+'/quests/practice/command',command(revision=1,operation='offer'),master)
    call('POST',w+'/quests/practice/command',command(revision=2,operation='accept'),master)
    call('POST',w+'/quests/practice/command',command(revision=3,operation='reveal',objective=0),master)
    call('POST',w+'/documents/welcome/command',command(revision=1,operation='reveal',section=0),master)
    call('POST',OP+'/table/start',command(),token)
    view=call('GET',OP+'/campaign',None,token)
    call('POST',OP+'/campaign/map',dict(token=view['exploration']['token'],target='projector',confirmed=True),token)
    revision=call('GET',OP,None,token)['revision']
    call('PUT',BASE+'/operator/handoff',dict(revision=revision,title='Praça de ensaio',speaker='Narrador',line='Bem-vindos! Escolham uma ação e experimentem a mesa.',scene='bakery',targets=['tv'],confirmed=True),master)
    call('POST',OP+'/publish',dict(revision=revision+1,target='tv',confirmed=True),token)
    if combat:
        call('POST',w+'/combat/start',command(revision=0,name='Treino',participants=[dict(actor_id=aid,initiative=5-i) for i,aid in enumerate(['hero','guardian','scout','mage','bard'])]),master)
    return session,token,wid

def main():
    parser=argparse.ArgumentParser(description='Bebox RPG: ensaio local sem spoilers')
    parser.add_argument('--combat',action='store_true',help='Iniciar com combate de treino')
    args=parser.parse_args()
    from backend.core.config import Settings
    from backend.core.database import upgrade_database
    # Bind only loopback; refuse an existing listener rather than touching it.
    port=8765
    with socket.socket() as sock:
        try:
            sock.bind(('127.0.0.1',port))
        except OSError:
            raise SystemExit('Porta 8765 ocupada. Encerre o ensaio anterior antes de iniciar outro.') from None
    (ROOT/'data').mkdir(exist_ok=True)
    directory=Path(tempfile.mkdtemp(prefix='ensaio-',dir=ROOT/'data'))
    database=directory/'ensaio.sqlite3'
    upgrade_database(Settings(database))
    env={**os.environ,'BEBOX_DATABASE':str(database)}
    origin=f'http://127.0.0.1:{port}'
    opener=build_opener(ProxyHandler({}))
    def call(method,path,body=None,token=None):
        headers={'Content-Type':'application/json'}
        if token:headers['Authorization']='Bearer '+token
        request=Request(origin+path,data=json.dumps(body).encode() if body is not None else None,headers=headers,method=method)
        with opener.open(request,timeout=10) as response:
            return json.load(response)
    proc=subprocess.Popen([sys.executable,'-m','uvicorn','backend.main:app','--host','127.0.0.1','--port',str(port)],cwd=ROOT,env=env)
    try:
        for _ in range(100):
            if proc.poll() is not None:
                raise RuntimeError('Servidor encerrou antes de iniciar')
            try:
                if call('GET','/health/ready')['status']=='ready':break
            except (URLError,OSError):
                time.sleep(.2)
        else:raise RuntimeError('Servidor não ficou disponível')
        session,token,_=prepare(call,args.combat)
        controller=origin+'/operator/desk#'+token
        print('\nBebox RPG real — mundo de ensaio separado.\nControle: '+controller,flush=True)
        for target in ['tv','projector']:
            print(target.upper()+': '+origin+'/display/'+target+'#'+session['viewers'][target],flush=True)
        print('Banco do ensaio: '+str(database)+'\nMantenha este terminal aberto. Ctrl+C encerra. Cada execução cria um novo ensaio.',flush=True)
        webbrowser.open(controller)
        proc.wait()
    except KeyboardInterrupt:
        pass
    finally:
        if proc.poll() is None:
            proc.terminate()
            try:proc.wait(timeout=10)
            except subprocess.TimeoutExpired:proc.kill();proc.wait()

if __name__=='__main__':
    main()
