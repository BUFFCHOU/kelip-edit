"""Offline regression checks with synthetic data."""
import hashlib,tempfile,json
from pathlib import Path
from select_media import choose
from acquire import run

def test(root):
    notes={}
    items=[]
    for name,tags in [('a',['santa','book']),('b',['santa'])]:
        (root/name).write_bytes(name.encode())
        sha=hashlib.sha256(name.encode()).hexdigest()
        items.append(dict(file=name,url=name,sha256=sha,sources=['home'],duration=6,width=540,height=960))
        notes[sha]=[dict(source='home',seen=True,tags=tags,match='exact',rights='owned',basis='fixture',out=6,type='ad')]
    manifest=dict(pages=[dict(source='home',kind='official')],items=items)
    def event(i,tags,**kw):
        return dict(id=str(i),t=i,end=i+1,asset=dict(need=dict(role='demo',tags=tags,**kw)))
    events=[event(0,['santa']),event(1,['santa','book']),event(2,['santa']),event(3,['santa'],authentic=True)]
    rows=choose(dict(events=events),manifest,notes,root)
    assert [x.get('file') for x in rows]==['b','a',None,None]
    assert all('overlap' in x['blocked'] for x in rows[2]['options'])
    assert all('staged_or_unknown' in x['blocked'] for x in rows[3]['options'])
    # An exact review recording should beat a static store screenshot.
    items[0]['duration']=0
    items[1]['sources']=['review']
    manifest['pages'].append(dict(source='review',kind='report'))
    review=notes[items[1]['sha256']][0]
    review.update(source='review',type='recording',rights='unknown',basis='')
    e=event(5,['santa'])
    assert choose(dict(events=[e]),manifest,notes,root)[0]['file']=='b'
    review['seen']=False
    notes[items[0]['sha256']][0].update(rights='unknown',basis='')
    r=choose(dict(events=[e]),manifest,notes,root)[0]
    assert r['file']=='a' and r['attribution']['usage']=='editorial_review'
    e['asset']['need']['role']='proof'
    assert choose(dict(events=[e]),manifest,notes,root)[0]['action']=='verify_or_cut'
    (root/'a').write_bytes(b'changed')
    assert choose(dict(events=[events[1]]),manifest,notes,root)[0]['action']=='host'
    base='https://example.org/'
    links=[base+x+'.mp4' for x in ('demo1','demo2','demo3','demo4')]
    def page():
        return dict(source='home',kind='official',discovered=links,initial=0,links=[])
    def worker(u):
        if u==links[0]:return dict(error='timeout',url=u)
        sha=hashlib.sha256(u.encode()).hexdigest()
        (root/sha).write_bytes(u.encode())
        return dict(url=u,requested=u,sha256=sha,file=sha,preview=sha,sources=['home'])
    args=[event(0,['x'],search=['demo'],**{'from':['home']})]
    urls,downloaded=run({},[page()],args,root,worker,{'example.org'})
    assert urls==links[:2]
    (root/'manifest.json').write_text(json.dumps(dict(items=downloaded)))
    urls,extra=run({'refill':True},[page()],args,root,worker,{'example.org'})
    assert extra[0]['reused'] and urls[-1]==links[2]
    urls,_=run({},[dict(page(),kind='report')],args,root,worker,{'example.org'})
    assert urls==links[:2]
if __name__=='__main__':
    with tempfile.TemporaryDirectory() as tmp:test(Path(tmp))
    print('Selection and acquisition checks passed')
