"""Rotate live scouting suggestions. The budget counts reads before selecting a goal."""
from pathlib import Path
import json


def settings(private: Path):
    cfg_path=private/'gauntlet.json'
    cfg=json.loads(cfg_path.read_text('utf-8-sig')) if cfg_path.is_file() else {}
    budgets=(int(cfg.get('scoutViews',6)),int(cfg.get('scoutReads',10)),int(cfg.get('sweepViews',4)))
    if not (4<=budgets[0]<=6 and 1<=budgets[1]<=10 and 1<=budgets[2]<=4):
        raise ValueError('Expected 4–6 scout views, 1–10 reads and 1–4 sweep views')
    return budgets,private/(cfg.get('featureMapPath') or 'feature-map.json')


def rotation(private: Path, cycle: int):
    (count,reads,sweep),path=settings(private)
    print(f'Scout budget: 4–{count} views, {reads} source reads. Sweep: {sweep} pairs per review.')
    if not path.is_file():
        return
    places=json.loads(path.read_text('utf-8-sig')).get('places',{})
    ids=list(places)
    for i in range(min(count,len(ids))):
        name=ids[((cycle-1)*count+i)%len(ids)]
        item=places[name]
        print(f"  {name} {item.get('url','')} {' '.join(item.get('files',[])[:2])}")


def check_scout(log, private: Path):
    (count,reads,_),_=settings(private)
    views,files=log.get('views'),log.get('reads')
    if not all(isinstance(v,list) and all(isinstance(i,str) and i.strip() for i in v) for v in [views,files]):
        raise ValueError('Scout log requires views and reads lists, counting repeated reads')
    if len(views)>count or len(set(views))<4 or len(files)>reads:
        reason=log.get('exception')
        if not isinstance(reason,str) or not reason.strip():
            raise ValueError('Out-of-budget scouting needs a scoped exception in the receipt')
    return log
