"""Collect a curated set of public source pages and media. Python 3.10+, ffmpeg/ffprobe."""
import argparse, hashlib, html.parser, json, re, socket, ipaddress, subprocess, urllib.request as web
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime,timezone
from pathlib import Path
from urllib.parse import urlsplit,urljoin,urldefrag
from tempfile import TemporaryDirectory

class Page(html.parser.HTMLParser):
    def __init__(self):
        super().__init__()
        self.text,self.refs,self.js,self.skip=[],[],[],0
    def handle_starttag(self,t,attrs):
        a=dict(attrs)
        if t=='script' and a.get('src'): self.js.append(a['src'])
        if t in ('style','script','template','noscript'): self.skip+=1
        if self.skip:return
        if t in ('source','img','video','a'):
            self.refs.extend(a.get(k) for k in ('src','poster','data-src','href') if a.get(k))
        if t=='meta' and a.get('property','').startswith(('og:image','og:video')) and a.get('content'):
            self.refs.append(a['content'])
    def handle_endtag(self,t):
        if t in ('style','script','template','noscript'):self.skip=max(0,self.skip-1)
    def handle_data(self,s):
        if not self.skip and s.strip():self.text.append(' '.join(s.split()))

def check(url):
    u=urlsplit(url)
    if u.scheme!='https' or u.hostname not in hosts or u.username or u.password or u.port not in (443,None) or '\\' in url:
        raise ValueError('outside allowed HTTPS sources')
    if not re.fullmatch(r'[a-z0-9.-]+',u.hostname) or '.' not in u.hostname or u.hostname.endswith(('.local','.internal','.localhost')):
        raise ValueError('public host required')
    try: ips=[i[4][0] for i in socket.getaddrinfo(u.hostname,443)]
    except socket.gaierror:
        if not web.getproxies().get('https'):raise
        ips=[]
    if any(not ipaddress.ip_address(ip).is_global for ip in ips) or re.fullmatch('[0-9.]+',u.hostname):
        raise ValueError('nonpublic address')
class Redirect(web.HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,h,newurl):
        check(newurl)
        return super().redirect_request(req,fp,code,msg,h,newurl)
def fetch(url,mb):
    check(url)
    with web.build_opener(Redirect).open(url,timeout=22) as r:
        if r.status!=200:raise ValueError('incomplete response')
        data=r.read(mb*1048576+1)
        if len(data)>mb*1048576 or not data:raise ValueError('size outside budget')
        return data,r.url
def stat(url,data):
    return dict(url=url,sha256=hashlib.sha256(data).hexdigest(),bytes=len(data),utc=datetime.now(timezone.utc).isoformat())
def run(*cmd):
    return subprocess.check_output(cmd,timeout=35,stderr=subprocess.PIPE)
def media(url):
    try:
        if isinstance(url,Path):
            path=url.resolve(strict=True)
            url=path.as_uri()
            if not path.is_file() or not 0<path.stat().st_size<=cap*1048576:
                raise ValueError('local clip outside budget')
            data=path.read_bytes()
        else:data,url=fetch(url,cap)
        info=stat(url,data)
        if not (data[4:8]==b'ftyp' or data.startswith((b'\x89PNG',b'\xff\xd8',b'RIFF',b'\x1aE\xdf\xa3'))):
            raise ValueError('not a supported media file')
        with TemporaryDirectory() as d:
            f=Path(d)/'media'
            f.write_bytes(data)
            flags=['-v','error','-protocol_whitelist','file','-format_whitelist','mov,matroska_webm,webp_pipe,png_pipe,jpeg_pipe']
            v=json.loads(run('ffprobe',*flags,'-show_streams','-show_format','-of','json',str(f)))
            st=next(x for x in v['streams'] if x['codec_type']=='video')
            w,h=st['width'],st['height']
            dur=float(v['format'].get('duration',0))
            if not 0<w*h<=24000000 or dur>900:raise ValueError('dimensions or duration')
            ext='mp4' if data[4:8]==b'ftyp' else 'webm' if data.startswith(b'\x1a') else {'png':'png','webp':'webp','mjpeg':'jpg'}[st['codec_name']]
            if ext in ('mp4','webm') and dur<=0:raise ValueError('no duration')
            stem=info['sha256'][:20]
            preview=out/(stem+'.preview.jpg')
            filt='scale=240:-2'
            if dur:filt+=f',fps={6/dur}:round=up,tile=3x2:nb_frames=6'
            run('ffmpeg','-y',*flags,'-i',str(f),'-vf',filt,'-frames:v','1',str(preview))
            if not preview.is_file():raise ValueError('preview missing')
            name=stem+'.'+ext
            (out/name).write_bytes(data)
            return dict(info,file=name,preview=preview.name,width=w,height=h,duration=dur)
    except Exception as e:return dict(url=str(url),error=str(e)[:160])
def page(src):
    row=dict(source=src['id'],url=src['url'],kind=src['kind'],errors=[])
    try:
        if src.get('direct'):return dict(row,links=[src['url']])
        data,base=fetch(src['url'],5)
        p=Page()
        p.feed(data.decode('utf8','replace'))
        body='\n'.join(p.text)
        name=hashlib.sha256(data).hexdigest()[:20]+'.txt'
        (out/name).write_text(body,encoding='utf8')
        row.update(stat(base,data),text=name)
        refs=p.refs
        if src.get('bundles'):
            def scan(link):
                try:
                    js,final=fetch(link,3)
                    return re.findall(r'''["']((?:/|https://)[^"'\s]{1,250}\.(?:mp4|webm|jpg|png|webp)(?:\?v=[\d.]+)?)["']''',js.decode('utf8','replace'))
                except Exception as e:row['errors'].append(str(e)[:90]);return []
            with ThreadPoolExecutor(4) as pool:
                for group in pool.map(scan,[urljoin(base,x) for x in p.js if urlsplit(urljoin(base,x)).hostname==urlsplit(base).hostname][:12]):refs.extend(group)
        links=[urldefrag(urljoin(base,x))[0] for x in refs if re.search(r'\.(mp4|webm|png|jpg|jpeg|webp)(?:[?#]|$)',x,re.I)]
        links=list(dict.fromkeys(x for x in links if urlsplit(x).hostname in hosts and (not urlsplit(x).query or re.fullmatch(r'v=[\d.]+',urlsplit(x).query))))
        row['discovered']=links[:100]
        terms=[k.casefold() for k in src.get('include',[]) if k]
        candidates=[x for x in row['discovered'] if any(k in x.casefold() for k in terms)]
        if src.get('auto'):
            def rank(x):
                path=urlsplit(x).path.casefold()
                return (any(k in path for k in terms),path.endswith(('.mp4','.webm')),
                        any(k in path for k in ('demo','sample','beispiel','example','tutorial','preview','hero','hoch','vertical')))
            candidates=sorted((x for x in row['discovered'] if not re.search(r'logo|favicon|sprite|tracking|pixel[.]|avatar|icon[-.]',urlsplit(x).path,re.I)),key=rank,reverse=True)
        row['links']=candidates[:max(0,min(src.get('limit',4),10))]
    except Exception as e:row['errors'].append(str(e)[:160])
    return row

if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('sources',type=Path)
    ap.add_argument('out',type=Path)
    ap.add_argument('--plan',type=Path)
    args=ap.parse_args()
    cfg=json.loads(args.sources.read_text(encoding='utf8'))
    hosts=set(cfg['hosts'])
    cap=max(1,min(80,cfg.get('max_mb',30)))
    out=args.out
    out.mkdir(parents=True,exist_ok=True)
    if not cfg['sources'] and not cfg.get('clips'):ap.error('no inputs')
    with ThreadPoolExecutor(4) as pool:
        pages=list(pool.map(page,cfg['sources'][:16]))
        for p in pages:p['initial']=len(p.setdefault('links',[]))
        if args.plan:
            from acquire import run as acquire
            events=json.loads(args.plan.read_text(encoding='utf8'))['events']
            urls,items=acquire(cfg,pages,events,out,media,hosts)
        else:
            urls=list(dict.fromkeys(x for p in pages for x in p.get('links',[])))[:20]
            items=list(pool.map(media,urls))
        local=[(args.sources.parent/p).resolve() for p in cfg.get('clips',[])[:20]]
        for n,path in enumerate(local):
            pages.append(dict(source=f'local-{n}',url=path.as_uri(),kind=cfg.get('clip_kinds',{}).get(str(n),'report'),links=[path.as_uri()],errors=[]))
        items.extend(pool.map(media,local))
        urls.extend(p.as_uri() for p in local)
    for item,requested in zip(items,urls):
        item['requested']=requested
        item['sources']=[p['source'] for p in pages if requested in p.get('links',[])]
    (out/'manifest.json').write_text(json.dumps(dict(pages=pages,items=items),ensure_ascii=False,indent=2),encoding='utf8')
    print(len(pages),'sources,',sum('file' in i for i in items),'verified downloads,',sum('error' in i for i in items),'failed. Check manifest for missing shots.')
