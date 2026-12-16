"""Read-only attribution of archived cycles to T3 roots and unique native responses."""
from __future__ import annotations

import json
import re
import sqlite3
from collections import defaultdict
from contextlib import closing
from datetime import datetime
from pathlib import Path


def project_id(db, requested, slug, repo):
    if requested:
        return requested
    rows=db.execute("SELECT project_id,workspace_root FROM projection_projects WHERE deleted_at IS NULL")
    matches=[pid for pid,root in rows if root and
             (Path(root).resolve()==repo.resolve() if repo else Path(root).name.casefold()==slug.casefold())]
    if len(matches)!=1:
        raise ValueError('Pass --project-id or configure t3ProjectId to identify exactly one T3 project')
    return matches[0]


def sessions(db, project, cycles, receipts, issues):
    data=db.execute("""
        SELECT t.thread_id,t.title,json_extract(t.payload_json,'$.lineage.rootThreadId'),
               p.provider_instance_id,json_extract(p.payload_json,'$.nativeThreadRef.nativeId'),
               MIN(r.requested_at),MAX(r.completed_at),p.provider_thread_id
        FROM orchestration_v2_projection_threads AS t
        LEFT JOIN orchestration_v2_projection_provider_threads AS p ON p.thread_id=t.thread_id
        LEFT JOIN orchestration_v2_projection_runs AS r ON r.provider_thread_id=p.provider_thread_id
        WHERE t.project_id=? AND t.deleted_at IS NULL
        GROUP BY t.thread_id,p.provider_thread_id ORDER BY t.created_at
    """,[project]).fetchall()
    # A recorded Director ID survives a renamed thread. Older archives get exact cycle titles only.
    roots=defaultdict(set)
    for tid,title,root,*_ in data:
        if root!=tid:
            continue
        match=re.search(r'\bGauntlet\s*[-–—:]\s*Cycle\s*#?(\d+)\s*$',title,re.I)
        if match and int(match[1]) in cycles:
            roots[int(match[1])].add(tid)
    known_roots={x[0] for x in data if x[0]==x[2]}
    by_id={}
    for n in sorted(cycles):
        recorded=receipts.get(n,set())
        ids=recorded if recorded else roots[n]
        if len(ids)!=1 or not ids.issubset(known_roots):
            issues['unlinkedSessions'].append(f'cycle {n}: missing or ambiguous Director')
            continue
        tid=next(iter(ids))
        if tid in by_id:
            raise ValueError('One Director is linked to two cycles')
        by_id[tid]=n
    linked={}
    for tid,title,root,provider,native,start,end,_ in data:
        if root not in by_id:
            continue
        if not native or provider not in ('codex','antigravity'):
            issues['unlinkedSessions'].append(tid)
            continue
        if tid==root:
            role='Director'
        elif provider=='codex':
            role='Stage4b' if re.search(r'stage 4b|release|packag|showcase',title,re.I) else 'Builder'
        else:
            role='Judge' if re.search(r'blind|eval|judge',title,re.I) else 'Other'
        ident=(provider,native)
        if ident in linked:
            if linked[ident]['threadId']!=tid:
                raise ValueError('Ambiguous native session '+native)
            continue
        minutes=(datetime.fromisoformat(end)-datetime.fromisoformat(start)).total_seconds()/60 if start and end else 0
        linked[ident]=dict(cycle=by_id[root],threadId=tid,rootThreadId=root,provider=provider,
                           id=native,role=role,dur_m=minutes)
    return list(linked.values())


def neon_counts(rows, strings, native):
    unique={}
    for row in rows:
        if len(row)!=13 or strings[row[2]]!=native or not row[8]:
            raise ValueError('Incompatible usage row')
        identity=row[8]
        if identity in unique:
            prev=unique[identity]
            if prev[2:8]!=row[2:8] or prev[12]!=row[12]:
                raise ValueError('Conflicting counters for '+str(identity))
        unique[identity]=row
    return dict(calls=len(unique),u=sum(r[3] for r in unique.values()),c=sum(r[4] for r in unique.values()),
                o=sum(r[6] for r in unique.values()),cmp=0,rawRows=len(rows))


def codex_counts(paths, native, global_ids):
    responses={}
    windows=set()
    quotas=[]
    for path in paths:
        with path.open('rb') as f:
            for line in f:
                # Skip tool payloads and base64 media. Only provider accounting records are needed.
                if not any(k in line[:100] for k in (b'"token_usage_record"',b'"compacted"',b'"event_msg"')):
                    continue
                if b'"event_msg"' in line[:100] and b'"token_count"' not in line[:180]:
                    continue
                event=json.loads(line)
                p=event['payload']
                if event['type']=='compacted':
                    windows.add(p['window_id'])
                elif event['type']=='token_usage_record':
                    rid=p['response_id']
                    if not rid or p['thread_id']!=native or rid in global_ids:
                        raise ValueError('Conflicting or missing Codex response identity')
                    if rid in responses and responses[rid]!=p['usage']:
                        raise ValueError('Conflicting counters for '+str(rid))
                    responses[rid]=p['usage']
                elif event['type']=='event_msg' and p.get('type')=='token_count':
                    primary=(p.get('rate_limits') or {}).get('primary') or {}
                    if primary.get('window_minutes')==10080 and primary.get('used_percent') is not None:
                        quotas.append(dict(ts=event['timestamp'],primary_pct=primary['used_percent'],primary_win_min=10080))
    totals=lambda key:sum(r[key] for r in responses.values())
    cached=totals('cached_input_tokens')
    counts=dict(calls=len(responses),u=totals('input_tokens')-cached,c=cached,o=totals('output_tokens'),cmp=len(windows))
    global_ids.update(responses)
    return counts,quotas


def reconcile(args, private, cfg, cycles, slug, repo, rates):
    issues={'unlinkedSessions':[], 'missingUsageIds':[], 'conflicts':[], 'excluded':[]}
    receipts=defaultdict(set)
    selected={int(c['cycle']) for c in cycles}
    for n in selected:
        for path in (private/'runs'/f'cycle-{n}').glob('round-*/receipt.json'):
            tid=json.loads(path.read_text('utf-8')).get('directorThreadId')
            if tid:
                receipts[n].add(tid)
    uri=args.t3_db.expanduser().resolve().as_uri()+'?mode=ro'
    with closing(sqlite3.connect(uri,uri=True)) as db:
        db.execute('PRAGMA query_only=ON')
        pid=project_id(db,args.project_id or cfg.get('t3ProjectId'),slug,repo)
        linked=sessions(db,pid,selected,receipts,issues)

    cache_path=args.agy_cache.expanduser()
    cache=json.loads(cache_path.read_text('utf-8-sig')) if cache_path.is_file() else {'databases':{},'strings':[]}
    wanted={r['id'] for r in linked}
    neon={Path(k).stem:v.get('c',[]) for k,v in cache['databases'].items() if Path(k).stem in wanted}
    files=defaultdict(list)
    for subdir in ('sessions','archived_sessions'):
        for f in (args.codex_home.expanduser()/subdir).rglob('*.jsonl'):
            if f.stem[-36:] in wanted:
                files[f.stem[-36:]].append(f)
    seen=set()
    quotas=[]
    for entry in linked:
        cid=entry['id']
        codex=entry['provider']=='codex'
        entry.update(calls=0,u=0,c=0,o=0,cmp=0,cost=0)
        if cid in args.exclude_conv_id:
            issues['excluded'].append(cid)
            continue
        try:
            if codex:
                counts,q=codex_counts(files[cid],cid,seen)
                quotas.extend(q)
            else:
                counts=neon_counts(neon.get(cid,[]),cache['strings'],cid)
            if not counts['calls']:
                issues['missingUsageIds'].append(cid)
                continue
            if any(not isinstance(counts[k],int) or counts[k]<0 for k in ('u','c','o')):
                raise ValueError('Invalid token count')
            entry.update(counts)
            unit=rates['builder' if codex else 'director']
            entry['cost']=sum(entry[k]*price for k,price in zip(('u','c','o'),unit))/1e6
        except (ValueError,TypeError,KeyError,IndexError,OSError) as exc:
            issues['conflicts'].append(f'{cid}: {exc}')
    return linked,sorted(quotas,key=lambda p:p['ts']),dict(projectId=pid,**issues)
