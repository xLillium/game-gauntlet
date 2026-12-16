"""Write-once local evidence. Nothing under runs/ is part of the hosted gallery."""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import tempfile
from pathlib import Path

from scouting import check_scout, settings


def digest(path: Path) -> str:
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def atomic_write(path: Path, text: str) -> None:
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix='.write-')
    try:
        with os.fdopen(fd, 'w', encoding='utf-8', newline='\n') as f:
            f.write(text)
        os.replace(tmp, path)
    finally:
        Path(tmp).unlink(missing_ok=True)


def validate_round(m: dict) -> None:
    if m.get('round') not in (1, 2):
        raise ValueError('round must be 1 or 2')
    for key in ('gateMode', 'verdict', 'winner', 'score', 'baseCommit', 'candidateCommit',
                'directorThreadId', 'builderThreadId', 'models', 'judges', 'scout'):
        if not m.get(key):
            raise ValueError('Round receipt requires '+key)
    if m['gateMode'] not in ('still-views','motion-clip','audio-tap','playtest-verify','perf-verify'):
        raise ValueError('Unknown gate mode')
    if not isinstance(m['models'], dict) or not all(m['models'].get(role) for role in ('director','builder')):
        raise ValueError('models must identify director and builder')
    if m['verdict'] not in ('PASS_MERGED','PASS_RELEASED','POLISH_PASS','POLISH','FAIL','HARD_FAIL'):
        raise ValueError('Unknown round verdict')
    if m['winner'] not in ('BEFORE','AFTER','TIE'):
        raise ValueError('Unknown winner')
    if not isinstance(m['judges'], list):
        raise ValueError('Expected list of judges')
    for j in m['judges']:
        if not all(j.get(k) for k in ('threadId','model','verdict','score','feedback')):
            raise ValueError('Each judge needs threadId, model, verdict, score and feedback')
    if not (m.get('views') or m.get('media') or m.get('evidence')):
        raise ValueError('Missing round evidence')
    if m['gateMode']=='perf-verify' and not all((m.get('evidence') or {}).get(k) for k in ('beforePerf','afterPerf')):
        raise ValueError('Performance round requires raw beforePerf and afterPerf')
    if m['gateMode'] in ('motion-clip','audio-tap') and not m.get('media'):
        raise ValueError('Missing matched media')
    if m['round']==2 and m.get('verdict')=='POLISH':
        raise ValueError('No third round')
    if m.get('sweep'):
        if len({j['threadId'] for j in m['judges']}) != len(m['judges']):
            raise ValueError('Each sweep group needs a fresh Judge')
        groups=[j.get('views', []) for j in m['judges']]
        if any(not 1<=len(g)<=4 for g in groups) or sorted(i for g in groups for i in g)!=list(range(1,len(m.get('views',[]))+1)):
            raise ValueError('Sweep reviews must cover every view once, in groups of at most four')
    if 'PASS' in m['verdict'] and (m['winner']!='AFTER' or any(
            j['verdict'] not in ('PASS_MERGED','PASS_RELEASED','POLISH_PASS') for j in m['judges'])):
        raise ValueError('A failed review group cannot be averaged away')


def write_round(private: Path, m: dict, *, source: Path | None = None) -> Path:
    """Archive matched files before a retry can overwrite them. Replays are idempotent."""
    cycle=int(m['cycle'])
    if cycle<1:
        raise ValueError('Invalid cycle')
    root=private/'runs'/f'cycle-{cycle}'
    root.mkdir(parents=True,exist_ok=True)
    record=json.loads(json.dumps(m))
    if source:
        event='original'
    elif m.get('event') in ('release','rescue'):
        event=m['event']+'-'+str(m.get('releaseTag') or m.get('candidateCommit') or '')
        if not re.fullmatch(r'(release|rescue)-[A-Za-z0-9._-]{1,100}',event):
            raise ValueError('Event requires a release tag or commit')
    elif 'round' in m:
        validate_round(m)
        check_scout(m['scout'],private)
        config = private / 'gauntlet.json'
        hooks = json.loads(config.read_text('utf-8-sig')) if config.exists() else {}
        if hooks.get('perfQuickCmd') and not (m.get('evidence') or {}).get('afterPerf'):
            raise ValueError('Attach the candidate performance report as afterPerf')
        if m.get('sweep') and any(len(j['views'])>settings(private)[0][2] for j in m['judges']):
            raise ValueError('Exceeded configured sweep budget')
        event='round-'+str(m['round'])
        if m['round']==2:
            first=root/'round-1'/'receipt.json'
            if not first.is_file():
                raise ValueError('Save the first round before sending a repair')
            prior=json.loads(first.read_text('utf-8'))
            if prior['verdict']!='POLISH' or any(prior[k]!=m[k] for k in ('gateMode','baseCommit','builderThreadId')):
                raise ValueError('Polish requires the same baseline, gate and warm Builder')
            if {j['threadId'] for j in prior['judges']} & {j['threadId'] for j in m['judges']}:
                raise ValueError('Polish requires a fresh Judge')
    else:
        event='legacy'
    with tempfile.TemporaryDirectory(dir=root,prefix='.record-') as tmp:
        stage=Path(tmp)/'payload'
        stage.mkdir()
        hashes={}
        def archive(src: Path, label: str) -> str:
            if src.name.endswith('.key.json') or src.name=='_active_judge_key.json':
                raise ValueError('Sealed keys are temporary, never receipt evidence')
            if not src.is_file() or not re.fullmatch(r'[A-Za-z0-9_-]+',label):
                raise ValueError(f'Invalid evidence {label}: {src}')
            name=label+src.suffix.lower()
            if name in hashes or name=='receipt.json':
                raise ValueError('Duplicate evidence '+name)
            shutil.copyfile(src,stage/name)
            hashes[name]=digest(stage/name)
            return name
        for kind in ('views','media'):
            for idx, pair in enumerate(record.get(kind) or [],1):
                for side in ('before','after'):
                    field=side+'File' if source else side
                    path=Path(pair[field])
                    if source:
                        if path.name!=str(path):
                            raise ValueError('Invalid existing gallery path')
                        path=source/path
                    pair[field]=archive(path,f'{kind}_{idx}_{side}')
        record['evidence']={k:archive(Path(v),'data_'+k) for k,v in (record.get('evidence') or {}).items()}
        record['sha256']=hashes
        encoded=json.dumps(record,sort_keys=True,ensure_ascii=False,indent=2)+'\n'
        if event=='legacy':
            event+='-'+hashlib.sha256(encoded.encode()).hexdigest()[:16]
        dest=root/event
        if dest.exists():
            if (dest/'receipt.json').read_text('utf-8')!=encoded or any(digest(dest/k)!=v for k,v in hashes.items()):
                raise ValueError(f'Immutable evidence differs at {dest}. Append a rescue/release event.')
        else:
            (stage/'receipt.json').write_text(encoded,encoding='utf-8',newline='\n')
            stage.rename(dest)
        return dest/'receipt.json'


def preserve_original(private: Path, current: Path, incoming: dict) -> dict:
    """Snapshot pre-upgrade gallery content once, before replacing any view."""
    root=private/'runs'/f"cycle-{int(incoming['cycle'])}"
    prior=current/'meta.json'
    if prior.is_file() and not any(root.glob('*/receipt.json')):
        write_round(private,json.loads(prior.read_text('utf-8')),source=current)
    for name in ('original','round-1'):
        f=root/name/'receipt.json'
        if f.is_file():
            return json.loads(f.read_text('utf-8'))
    return json.loads(prior.read_text('utf-8')) if prior.is_file() else incoming
