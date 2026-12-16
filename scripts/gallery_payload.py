"""Build a minimal deployment tree from reviewed, referenced media and rendered HTML."""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

IGNORE = "_*\n**/_*\n**/*.json\n**/*.key\n**/.env*\n**/runs/**\n**/tmp/**\n"
NAME = re.compile(r'(before|after)_(?:(audio|video)_)?[1-9]\d*\.(jpg|wav|mp4|webm|mp3|ogg|m4a)')
PRIVATE = re.compile(r'(?i)_active_judge_key|\.key\.json|\.t3[/\\]+private|[/\\]Users[/\\]|judgeKeyPath|nativeThreadRef|(?:director|builder)ThreadId')


def stage_gallery(cycles, stage, render, title, subtitle):
    # Re-render from display fields, ignoring old HTML, raw JSON, credentials and unrelated files.
    records=[]
    stage.mkdir(exist_ok=True,parents=True)
    (stage/'robots.txt').write_text('User-agent: *\nDisallow: /\n',encoding='utf-8')
    (stage/'.vercelignore').write_text(IGNORE,encoding='utf-8')

    def page(path, body):
        if PRIVATE.search(body):
            raise ValueError(f'Private metadata in {path.name}')
        path.write_text(body,encoding='utf-8')

    for d in cycles.glob('cycle-*'):
        if not re.fullmatch(r'cycle-[1-9]\d*',d.name):
            continue
        if d.is_symlink() or d.resolve().parent!=cycles.resolve():
            raise ValueError('Gallery directory must be local')
        meta=d/'meta.json'
        if meta.is_symlink():
            raise ValueError('Unexpected metadata link')
        rec=json.loads(meta.read_text('utf-8'))
        if f"cycle-{int(rec['cycle'])}"!=d.name:
            raise ValueError('Cycle folder mismatch')
        rec['_dir']=d.name
        rec.pop('branch',None)
        dest=stage/d.name
        dest.mkdir()
        for item in (rec.get('views') or [])+(rec.get('media') or []):
            for side in ('before','after'):
                name=item[side+'File']
                if not NAME.fullmatch(name) or not name.startswith(side+'_'):
                    raise ValueError(f'Unexpected gallery filename {name}')
                src=d/name
                if src.is_symlink() or src.resolve().parent!=d.resolve():
                    raise ValueError('Unexpected gallery link')
                shutil.copyfile(src,dest/name)
        body=render(cycles,[rec],title=f"Cycle #{rec['cycle']} — {rec['title']}",subtitle=rec['verdict'])
        page(dest/'compare.html',body.replace(d.name+'/',''))
        records.append(rec)
    if not records:
        raise ValueError('Refusing to publish an empty gallery')
    records.sort(key=lambda c:int(c['cycle']),reverse=True)
    page(stage/'index.html',render(cycles,records,title=title,subtitle=subtitle))
    return len(records)


def deploy(cycles, render, title, subtitle, dry_run=False):
    link=cycles/'.vercel'/'project.json'
    if not dry_run and not link.is_file():
        print('No linked gallery. Skipping deployment.')
        return
    with tempfile.TemporaryDirectory(prefix='gauntlet-gallery-') as tmp:
        stage=Path(tmp)
        count=stage_gallery(cycles,stage,render,title,subtitle)
        print(f'Validated {count} cycles with gallery-only staging')
        if dry_run:
            return
        cfg=json.loads(link.read_text('utf-8'))
        env=dict(os.environ,VERCEL_PROJECT_ID=cfg['projectId'],VERCEL_ORG_ID=cfg['orgId'])
        subprocess.run([shutil.which('vercel') or 'vercel','--prod','--yes'],cwd=stage,env=env,check=True)
