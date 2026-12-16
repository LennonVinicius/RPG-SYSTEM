from backend.core.config import Settings
from backend.core.database import upgrade_database
from test_world_clock import client, BASE
from test_audio_cues import wav

PATH = BASE + "/workbench"


def sample():
    return {"campaigns":[{"id":"campaign", "name":"Teste", "description":"", "system":"Mesa",
            "heroes":[], "resources":[{"id":"scene","name":"Cena","category":"Cenas e mapas","description":"reservado",
            "code":"CM-00001","environment":{"ledColor":"#3388ff","npcIds":[]}},
            {"id":"npc","name":"NPC","category":"NPCs","description":"", "code":"NPC-00001",
            "fields":{"merchant":True,"privateNotes":"MESTRE_PRIVADO"}}]}],
            "library":[], "sessions":[], "settings":{}}


def test_private_persistence_revision_and_viewer_separation(tmp_path):
    settings = Settings(tmp_path / "workbench.sqlite")
    upgrade_database(settings)
    with client(settings) as c:
        keys=c.post(BASE+"/sessions",json={}).json()
        h={"Authorization":"Bearer "+keys["master_token"]}
        v={"Authorization":"Bearer "+keys["viewers"]["tv"]}
        assert c.get(PATH).status_code==401
        assert c.get(PATH,headers=v).status_code==401
        assert c.get(PATH,headers=h|{"Origin":"https://unrelated.invalid"}).status_code==403
        assert c.get(PATH,headers=h).json()=={"revision":0,"game":None}
        game=sample()
        assert c.put(PATH,headers=h,json={"revision":0,"game":game}).json()=={"revision":1}
        assert c.put(PATH,headers=h,json={"revision":0,"game":game}).status_code==409
        assert c.put(PATH,headers=v,json={"revision":1,"game":game}).status_code==401
        assert c.put(PATH,headers=h,json={"revision":1,"game":game|{"sessions":[{"id":"s","campaignId":"missing","title":"Title","scene":"","savedAt":"","notes":"","number":1}]}}).status_code==422
        assert "MESTRE_PRIVADO" not in c.get(BASE+"/display/tv",headers=v).text
        assert c.get(PATH,headers=h).json()["game"]==game
    with client(settings) as c:
        assert c.get(PATH,headers=h).json()=={"revision":1,"game":game}
        assert c.get("/health/ready").status_code==200


def test_audio_private_deduplicated_and_retrievable(tmp_path):
    settings=Settings(tmp_path/"audio.sqlite")
    upgrade_database(settings)
    with client(settings) as c:
        keys=c.post(BASE+"/sessions",json={}).json()
        h={"Authorization":"Bearer "+keys["master_token"]}
        v={"Authorization":"Bearer "+keys["viewers"]["projector"]}
        track=wav()
        assert c.post(PATH+"/audio?label=invalid",headers=h,content=b"not audio").status_code==422
        assert c.post(PATH+"/audio?label=secret",headers=v,content=track).status_code==401
        res=c.post(PATH+"/audio?label=ambiente.wav",headers=h,content=track)
        assert res.status_code==201,res.text
        audio=res.json()
        assert audio["mime"]=="audio/wav"
        assert c.post(PATH+"/audio?label=duplicate",headers=h,content=track).json()["id"]==audio["id"]
        assert c.get(PATH+"/audio",headers=h).json()==[audio]
        assert c.get(PATH+"/audio/"+audio["id"],headers=h).content==track
        assert c.get(PATH+"/audio/"+audio["id"],headers=v).status_code==401
        assert c.get(PATH+"/audio/"+audio["id"],headers=h).headers["cache-control"]=="no-store"


def test_lighting_requires_master_and_explicit_private_address(tmp_path, monkeypatch):
    settings=Settings(tmp_path/"lighting.sqlite")
    upgrade_database(settings)
    monkeypatch.delenv("BEBOX_WLED_IP",raising=False)
    with client(settings) as c:
        keys=c.post(BASE+"/sessions",json={}).json()
        h={"Authorization":"Bearer "+keys["master_token"]}
        payload={"color":"#bc7837","brightness":70}
        assert c.post(PATH+"/lighting",json=payload).status_code==401
        assert c.post(PATH+"/lighting",headers=h,json=payload).json()=={"status":"unconfigured"}
        assert c.post(PATH+"/lighting",headers=h,json=payload|{"brightness":101}).status_code==422
        monkeypatch.setenv("BEBOX_WLED_IP","169.254.169.254")
        assert c.post(PATH+"/lighting",headers=h,json=payload).status_code==503
        monkeypatch.setenv("BEBOX_WLED_IP","192.168.1.20")
        import http.client
        import json
        sent={}
        class Fake:
            def __init__(self,host,port,timeout):
                sent["host"]=host
            def request(self,method,path,body,headers):
                sent.update(method=method,path=path,body=json.loads(body))
            def getresponse(self):
                class R:
                    status=200
                    def read(self,n):return b'{"success":true}'
                return R()
            def close(self):pass
        monkeypatch.setattr(http.client,"HTTPConnection",Fake)
        assert c.post(PATH+"/lighting",headers=h,json=payload).json()=={"status":"applied"}
        assert sent["host"]=="192.168.1.20" and sent["path"]=="/json/state"
        assert sent["body"]["seg"][0]["col"]==[[188,120,55]]
