from fastapi.testclient import TestClient
from backend.core.config import Settings
from backend.core.database import upgrade_database
from backend.main import create_app

BASE = '/api/v1/director'


def client(settings):
    return TestClient(create_app(settings), base_url='http://localhost', client=('127.0.0.1', 12345))


def setup(c):
    s = c.post(BASE + '/sessions', json={}).json()
    h = {'Authorization': 'Bearer ' + s['master_token']}
    viewer = {'Authorization': 'Bearer ' + s['viewers']['projector']}
    wid = c.post(BASE + '/worlds', headers=h, json={'name': 'Mapa teste'}).json()['id']
    return h, viewer, BASE + '/worlds/' + wid + '/map'


def move(c, h, path, revision, aid='hero', area='entrance', operation='place', confirmed=True):
    return c.put(path + '/position', headers=h, json=dict(revision=revision, actor_id=aid, area=area, operation=operation, confirmed=confirmed))


def publish(c, h, path, revision, visible):
    return c.post(path + '/publish', headers=h, json=dict(revision=revision, target='projector', visible=visible, confirmed=True))


def test_positions_adjacency_and_persistence(tmp_path):
    settings = Settings(tmp_path / 'map.sqlite3'); upgrade_database(settings)
    with client(settings) as c:
        h, _, path = setup(c)
        assert c.get(path, headers=h).json()['positions'] == {}
        assert move(c, h, path, 0, operation='move', area='hall').status_code == 409
        assert move(c, h, path, 0).json()['revision'] == 1
        assert move(c, h, path, 1, operation='move', area='exit').status_code == 409
        assert move(c, h, path, 1, operation='move', area='hall').json()['positions'] == {'hero': 'hall'}
        assert move(c, h, path, 1, operation='move', area='counter').status_code == 409
        assert move(c, h, path, 2, operation='move', area='counter').json()['revision'] == 3
    with client(settings) as c:
        assert c.get(path, headers=h).json()['positions'] == {'hero': 'counter'}
        assert c.get(path, headers=h).json()['revision'] == 3


def test_public_map_hides_unselected_actors_and_freezes_snapshot(tmp_path):
    settings = Settings(tmp_path / 'map.sqlite3'); upgrade_database(settings)
    with client(settings) as c:
        h, viewer, path = setup(c)
        assert move(c, h, path, 0).status_code == 200
        assert move(c, h, path, 1, aid='merchant', area='counter').status_code == 200
        assert publish(c, h, path, 1, ['hero']).status_code == 409
        assert publish(c, h, path, 2, ['witness']).status_code == 422
        assert publish(c, h, path, 2, ['hero', 'hero']).status_code == 422
        assert publish(c, h, path, 2, ['hero']).status_code == 200
        public = c.get(BASE + '/display/projector', headers=viewer).json()
        assert public['snapshot']['map_view'] == {'markers': [{'name': 'Viajante', 'area': 'entrance'}]}
        assert 'merchant' not in str(public) and 'Mercador' not in str(public)
        assert c.get(BASE + '/displays', headers=h).json()['tv']['revision'] == 0
        assert move(c, h, path, 2, operation='move', area='hall').status_code == 200
        assert c.get(BASE + '/display/projector', headers=viewer).json() == public
        assert publish(c, h, path, 3, []).status_code == 200
        assert c.get(BASE + '/display/projector', headers=viewer).json()['snapshot']['map_view']['markers'] == []


def test_permissions_invalid_inputs_and_world_isolation(tmp_path):
    settings = Settings(tmp_path / 'map.sqlite3'); upgrade_database(settings)
    with client(settings) as c:
        h, viewer, path = setup(c)
        other = BASE + '/worlds/' + c.post(BASE + '/worlds', headers=h, json={'name': 'Outro'}).json()['id'] + '/map'
        assert c.get(path, headers=viewer).status_code == 401
        assert move(c, viewer, path, 0).status_code == 401
        assert publish(c, viewer, path, 1, []).status_code == 401
        assert move(c, h, path, 0, aid='unknown').status_code == 404
        assert move(c, h, path, 0, area='unknown').status_code == 422
        assert move(c, h, path, 0, confirmed=False).status_code == 422
        assert move(c, h, path, 0).status_code == 200
        assert c.get(other, headers=h).json()['positions'] == {}
        assert c.get('/studio/maps').status_code == 200
        assert c.get('/live/assets/maps.js').status_code == 200
