"""Bind reviewed media and log attribution separately to resolved events. Source files stay separate."""
import json,hashlib,sys,math
from pathlib import Path

def read(p):return json.loads(p.read_text(encoding='utf8'))
def save(p,data):p.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf8')
def choose(plan,manifest,notes,root):
    pages={p['source']:p for p in manifest['pages']}
    used={}
    jobs=[]
    audit=[]
    for event in plan['events']:
        asset=event.get('asset') or {}
        need=asset.get('need')
        if not need:continue
        role=need['role']
        tags=set(need.get('tags',[]))
        assert role in ('proof','demo','context','host','graphic') and (tags or role in ('host','graphic'))
        seconds=event['end']-event['t']
        assert seconds>0
        record=dict(id=event['id'],at=event.get('at'),role=role,duration=round(seconds,3),options=[],evidence=[])
        audit.append(record)
        for source,keys in need.get('evidence',{}).items():
            page=pages.get(source,{})
            if not page.get('text'):continue
            content=(root/page['text']).read_text(encoding='utf8').casefold()
            if keys and all(str(k).casefold() in content for k in keys):record['evidence'].append(page['url'])
        confirmed=bool(need.get('evidence')) and len(record['evidence'])==len(need['evidence'])
        pool=[]
        for i in manifest['items']:
            if not i.get('file'):continue
            sha=i['sha256']
            for n in notes.get(sha,[]):
                if n.get('role') and n['role'] != role:continue
                if not tags or not tags.issubset(n['tags']):continue
                reason=[]
                src=n.get('source')
                kind=pages.get(src,{}).get('kind')
                if src not in i['sources'] or kind not in ('official','report','owned','stock'):reason.append('source')
                if role in ('proof','demo') and (kind not in ('official','owned','report') or n.get('match')!='exact'):reason.append('not_exact')
                if (role=='proof' or need.get('evidence')) and not confirmed:reason.append('no_evidence')
                if role in ('host','graphic'):continue
                if need.get('from') and src not in need['from']:reason.append('source_filter')
                if set(need.get('exclude',[])).intersection(n['tags']):reason.append('excluded')
                if need.get('motion') and not i['duration']:reason.append('still')
                if need.get('scene') and need['scene']!=n.get('scene'):reason.append('scene')
                if need.get('authentic') and n.get('type') not in ('recording','documentary'):reason.append('staged_or_unknown')
                if n.get('seen') is not True:reason.append('review')
                rights=n.get('rights') or 'unknown'
                if rights in ('denied','restricted'):reason.append('restricted')
                usage='documented' if rights in ('owned','licensed','open') and str(n.get('basis') or '').strip() else 'editorial_review'
                if n.get('name_only') is True and (not str(n.get('original') or '').strip() or n.get('zh') not in (None,'',n.get('original'))):
                    reason.append('proper_name')
                start=n.get('in',0)
                if i['duration'] and not (0<=start and start+seconds<=n.get('out',0)+0.001 and n.get('out',0)<=i['duration']+0.001):reason.append('duration')
                if min(i['width'],i['height'])<320:reason.append('resolution')
                path=(root/i['file']).resolve()
                if path.parent!=root.resolve() or not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest()!=sha:reason.append('hash')
                # Prefer an exact, readable action over a publisher badge.
                score=(60*(n.get('match')=='exact') + 8*(kind in ('official','owned'))
                       + 6*(i['height']>i['width']) + min(10,min(i['width'],i['height'])//100)
                       + 18*(role=='demo' and bool(i['duration']))
                       + 12*(n.get('type')=='recording') - 8*(n.get('type')=='ad'))
                option=dict(scene=n.get('scene'),type=n.get('type'),motion=bool(i['duration']),file=i['file'],url=i['url'],sha256=sha,score=score,blocked=reason,offset=start,source=src,basis=n.get('basis'),rights=rights,usage=usage)
                option['visual']={k:n[k] for k in ('caption','original','zh','name_only','layout','focus','line','url','author','detail','evidence') if n.get(k)}
                record['options'].append(option)
                if not reason:pool.append(option)
        asset.pop('attribution',None)
        asset.pop('visual',None)
        asset.pop('src',None)
        asset.pop('offset',None)
        jobs.append((event,record,pool,confirmed))
    def priority(job):
        e,r,p,_=job
        n=e['asset']['need']
        return (len({o['sha256'] for o in p}),-len(n.get('tags',[])),e['t'])
    chosen=[]
    for event,record,pool,confirmed in sorted(jobs,key=priority):
        asset=event['asset']
        need=asset['need']
        role=need['role']
        seconds=event['end']-event['t']
        for o in pool:
            cuts=used.get(o['sha256'],[])
            start=o['offset']
            if cuts and not need.get('allow_repeat') and (not o['motion'] or any(
                    start<b-0.001 and start+seconds>a+0.001 for a,b in cuts)):
                o['blocked'].append('overlap')
            o['score']-=25*len(cuts)
            for e,other in chosen:
                if min(abs(e['end']-event['t']),abs(event['end']-e['t']))<0.15:
                    if o['scene'] and o['scene']==other['scene']:o['score']+=10
                    if o['sha256']==other['sha256']:o['score']-=12
        eligible=[o for o in pool if not o['blocked']]
        if eligible:
            best=max(eligible,key=lambda o:o['score'])
            used.setdefault(best['sha256'],[]).append((best['offset'],best['offset']+seconds))
            chosen.append((event,best))
            asset.update(src=best['file'],offset=best['offset'],status='ready')
            if best['visual']:asset['visual']=best['visual']
            credit={k:best[k] for k in ('source','rights','basis','usage')}
            credit['url']=best['visual'].get('url') or pages[best['source']].get('url') or best['url']
            credit['caption']=best['visual'].get('caption','')
            asset['attribution']=credit
            record['attribution']=credit
            record.update(action='ready',file=best['file'],offset=best['offset'])
        else:
            fallback=role if role in ('host','graphic') else need.get('fallback','host')
            if (role=='proof' or need.get('evidence')) and not confirmed:fallback='verify_or_cut'
            if fallback not in ('host','graphic','verify_or_cut'):fallback='host'
            asset.update(status=fallback)
            record.update(action=fallback)
    return audit
if __name__=='__main__':
    plan,folder,review=map(Path,sys.argv[1:])
    obj=read(plan)
    audit=choose(obj,read(folder/'manifest.json'),read(review),folder)
    save(folder/'asset-audit.json',audit)
    save(folder/'plan.bound.json',obj)
    print([(x['id'],x['action']) for x in audit])
