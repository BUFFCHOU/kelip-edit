"""Prioritize missing shots, round-robin across requests, reuse verified downloads."""
import hashlib,json,re
from urllib.parse import urlsplit,unquote
from itertools import zip_longest

def valid(root,item):
    if not item.get('file') or not item.get('preview'):return False
    f=(root/item['file']).resolve()
    p=(root/item['preview']).resolve()
    return (f.parent==p.parent==root.resolve() and p.is_file() and p.stat().st_size>0
            and f.is_file() and hashlib.sha256(f.read_bytes()).hexdigest()==item['sha256'])

def run(cfg,pages,events,root,worker,hosts):
    cache={}
    previous=root/'manifest.json'
    if previous.exists():
        for i in json.loads(previous.read_text(encoding='utf8'))['items']:
            if i.get('requested','').startswith('https://') and urlsplit(i['url']).hostname in hosts:
                cache[i['requested']]=i
    retained={}
    if cfg.get('refill'):
        for u,i in cache.items():
            for p in pages:
                if p['source'] in i['sources'] and (u in p.get('discovered',[]) or u in p.get('links',[])) and valid(root,i):
                    if u not in p['links']:p['links'].append(u)
                    retained[u]=dict(i,reused=True)
    budget=min(20,max(1,int(cfg.get('budget',20))))
    queues=[]
    report=[]
    for e in events:
        a=e.get('asset') or {}
        n=a.get('need',{})
        if n.get('role') not in ('demo','context','proof') or a.get('status') in ('ready','verify_or_cut'):continue
        terms=[v.casefold() for v in n.get('search',[]) if v.strip()]
        if not terms:continue
        ranked={}
        for p in pages:
            if p['source'] not in n.get('from',[]):continue
            if n['role']!='context' and p['kind'] not in ('official','owned','report'):continue
            for u in p.get('discovered',[]):
                if u in retained:continue
                path=unquote(urlsplit(u).path).casefold()
                if re.search(r'logo|avatar|favicon|tracking|sprite|icon[-.]',path):continue
                matches=sum(t in path for t in terms)
                video=path.endswith(('.mp4','.webm'))
                if not matches or (n.get('motion') and not video):continue
                ranked[u]=(matches,video)
                if u not in p['links']:p['links'].append(u)
        queue=sorted(ranked,key=ranked.get,reverse=True)
        queues.append(queue)
        report.append(dict(id=e['id'],at=e.get('at'),search=terms,candidates=queue,downloaded=[]))
    results=dict(retained)
    selected={i['sha256'] for i in retained.values()}
    def get(u):
        if u in results:return results[u]
        if len(results)-len(retained)>=budget:return None
        item=cache.get(u)
        if not item or not valid(root,item):
            item=worker(u)
        else:item=dict(item,reused=True)
        results[u]=item
        return item
    # Give every shot a first choice before filling optional alternatives.
    for turn in range(min(3,max(1,int(cfg.get('alternatives',1))))):
        for q,r in zip(queues,report):
            for u in q:
                if u in r['downloaded']:continue
                i=get(u)
                if i is None:continue
                if not i.get('file') or i['sha256'] in selected:continue
                selected.add(i['sha256'])
                r['downloaded'].append(u)
                break
    defaults=[p['links'][:p['initial']] for p in pages]
    for group in zip_longest(*defaults):
        for u in group:
            if u:get(u)
    for r in report:
        r['status']='review' if r['downloaded'] else ('no_match' if not r['candidates'] else 'check_budget_errors_duplicates')
    (root/'shot-search.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf8')
    return list(results),list(results.values())
