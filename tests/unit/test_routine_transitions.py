from backend.world.clock import Schedule, Routine, routine_transitions


def routine(a,start,end,scene,activity):
    return Routine(actor_id=a,start=start,end=end,scene_id=scene,activity=activity)


def test_overnight_and_boundaries():
    schedule=Schedule(routines=[routine('merchant',480,1080,'bakery','Atendendo'),routine('merchant',1080,120,'tavern','Descansando'),routine('witness',0,1440,'forest','Vigiando')])
    result=routine_transitions(schedule,480,1560)
    assert [x['minute'] for x in result]==[1080,1560]
    assert result[0]['before']['activity']=='Atendendo'
    assert result[0]['after']['activity']=='Descansando'
    assert result[1]['after'] is None
    assert routine_transitions(schedule,1080,1440)==[]


def test_multi_day_and_identical_adjacent_activities():
    schedule=Schedule(routines=[routine('merchant',0,720,'bakery','Trabalhando'),routine('merchant',720,1440,'bakery','Trabalhando'),routine('witness',60,120,'forest','Passeando')])
    result=routine_transitions(schedule,0,3*1440)
    assert [x['minute'] for x in result]==[60,120,1500,1560,2940,3000]
    assert {x['actor_id'] for x in result}=={'witness'}
