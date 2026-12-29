"""Genre-aware video-only stock footage via the documented Pixabay video API.
Never downloads Pixabay music. Source video audio is not mapped into our output.
"""
import json, random, re, subprocess, time, urllib.parse as up, urllib.request as ur
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageOps
from . import store, visuals

QUERIES={
 'hip-hop':['city night skyline','urban street night','rainy city lights','night highway','city aerial lights','city rooftop sunset'],
 'lo-fi':['rain window city','rainy town night','coffee shop window','city night bokeh','train window evening','urban sunset'],
 'bass':['sports car racing track','race track driving','sports car on road','car drift track','race circuit aerial','night highway car'],
 'edm':['night race track','neon city night','city timelapse','sports car driving','laser abstract lights','night tunnel driving'],
 'relaxing':['calm ocean waves beach','tropical beach ocean','ocean sunset','mountain lake peaceful','waterfall forest','ocean aerial shore'],
 'sleep':['moon night ocean','ocean waves night','quiet starry sky','rain window night','night lake','calm ocean dusk'],
 'ambient':['ocean aerial coast','misty mountain lake','forest stream','clouds slow','night sky stars','ocean waves'],
 'meditation':['peaceful ocean waves','forest waterfall','calm lake sunrise','mountain river','tropical ocean shoreline','forest mist'],
 'jazz':['rainy city cafe','night street lights','city sunset skyline','retro cafe','road night bokeh','quiet evening city'],
 'cinematic':['dramatic mountain landscape','desert aerial road','ocean cliffs aerial','mountain clouds sunrise','forest fog aerial','dramatic ocean coastline'],
}
BANNED={'logo','brand logo','formula 1','formula one','f1','nascar','motogp','ferrari logo','lamborghini logo','police chase','crash','accident','wreck','celebrity','movie','music video','videogame','video game','gameplay','commercial','advertisement','news footage'}
SLOW={'relaxing','sleep','meditation','ambient'}
class StockError(RuntimeError):pass
def stock_key():
    try:return json.loads((store.DATA/'stock_config.json').read_text())['pixabay_key']
    except (OSError,KeyError,ValueError):return ''
def permitted_url(url):
    p=up.urlparse(url)
    return p.scheme=='https' and (p.hostname=='pixabay.com' or (p.hostname or '').endswith('.pixabay.com')) and not p.username and not p.password
class NoUnknownRedirect(ur.HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        if not permitted_url(newurl):raise StockError('Unexpected stock media host')
        return super().redirect_request(req,fp,code,msg,headers,newurl)
OPENER=ur.build_opener(NoUnknownRedirect())
def fetch_json(params):
    folder=store.DATA/'stock_queries';folder.mkdir(mode=0o700,exist_ok=True)
    # Cache independent of API key; keys never saved in filenames or logs.
    import hashlib
    cache=folder/(hashlib.sha256(json.dumps({k:v for k,v in params.items() if k!='key'},sort_keys=True).encode()).hexdigest()+'.json')
    if cache.exists() and time.time()-cache.stat().st_mtime<86400:
        return json.loads(cache.read_text())
    url='https://pixabay.com/api/videos/?'+up.urlencode(params)
    try:
        with OPENER.open(ur.Request(url,headers={'User-Agent':'AutoMusicFactory/2'}),timeout=30) as r:
            content=r.read(2_000_001)
        if len(content)>2_000_000:raise StockError('Unexpected stock search size')
        data=json.loads(content)
        cache.write_text(json.dumps(data));return data
    except Exception:raise StockError('Pixabay video search failed. Verify the API key, provider access and free quota.') from None
def candidates(plan,key,recent):
    genre=plan['genre'];r=random.Random(plan['seed']^0x5FA);queries=list(QUERIES[genre]);r.shuffle(queries)
    used=set();selected=[]
    for query in queries[:3]:
        data=fetch_json({'key':key,'q':query,'video_type':'film','min_width':1280,'min_height':720,
                         'safesearch':'true','per_page':20,'page':r.choice([1,1,2,3]),'order':'popular'})
        hits=list(data.get('hits',[]));r.shuffle(hits)
        for h in hits:
            ident=h.get('id');tags=str(h.get('tags','')).lower()
            if not ident or ident in recent or ident in used or any(re.search(r'\b'+re.escape(x)+r'\b',tags) for x in BANNED):continue
            if h.get('duration',0)<7 or h.get('type')!='film':continue
            variants=h.get('videos',{});chosen=None
            # Prefer 1080 or 720 footage for bandwidth/cost, not 4K files.
            for var in ('medium','small','large'):
                v=variants.get(var,{})
                if v.get('width',0)>=1280 and v.get('height',0)>=720 and v.get('width',0)/max(1,v.get('height',0))>=1.4 and permitted_url(v.get('url','')) and v.get('size',0)<45_000_000:
                    chosen=v;break
            if chosen:
                used.add(ident);selected.append({'id':ident,'url':chosen["url"],'user':str(h.get('user','Pixabay contributor'))[:100],
                    'page':h.get('pageURL','https://pixabay.com/videos/'),'duration':h['duration'],'query':query,'tags':tags})
        if len(selected)>=12:break
    return selected
def download(item,path):
    try:
        with OPENER.open(ur.Request(item['url'],headers={'User-Agent':'AutoMusicFactory/2'}),timeout=60) as r, path.open('wb') as f:
            total=0
            while True:
                b=r.read(256*1024)
                if not b:break
                total+=len(b)
                if total>45_000_000:raise StockError('Stock video exceeds allowed size')
                f.write(b)
        if path.stat().st_size<10000:raise StockError('Incomplete video')
    except Exception:
        path.unlink(missing_ok=True);raise StockError('A stock clip could not be downloaded.') from None
def probe_duration(path):
    raw=subprocess.check_output(['ffprobe','-v','error','-show_entries','format=duration','-of','default=nw=1:nk=1',str(path)],timeout=30)
    return float(raw.strip())
def cut_clip(path,out,seconds,genre,r,size='1920x1080',fps=24):
    w,h=map(int,size.split('x'));duration=probe_duration(path)
    slow=genre in SLOW
    speed=.78 if slow else 1.0
    source=min(seconds*speed,max(1,duration-.15));target=source/speed
    start=r.uniform(0,max(0,duration-source-.10))
    # Strip all source audio. Dusk/night tracks are graded gently; racing uses clean cuts.
    color='eq=brightness=-0.10:saturation=0.72:contrast=1.06,' if genre=='sleep' else ('eq=saturation=0.87:contrast=0.98,' if slow else 'eq=saturation=1.10:contrast=1.04,')
    transition=f',fade=t=in:st=0:d=0.5,fade=t=out:st={max(0,target-.5):.3f}:d=0.5' if slow else ''
    vf=f'scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},setsar=1,{color}setpts=PTS/{speed},fps={fps}{transition},format=yuv420p'
    subprocess.run(['ffmpeg','-nostdin','-hide_banner','-loglevel','error','-y','-ss',str(start),'-i',str(path),'-t',str(target),'-an','-vf',vf,'-filter_threads','1',
                    '-c:v','libx264','-preset','veryfast','-crf','24','-threads','2','-pix_fmt','yuv420p',str(out)],check=True,timeout=max(300,int(seconds*12)))
    return target

def montage(plan,folder,seconds,history,size='1920x1080'):
    key=stock_key()
    if not key:raise StockError('Configure the Pixabay API key in the private dashboard.')
    recent={c['id'] for _,m in history[-60:] for c in m.get('stock_clips',[])}
    hits=candidates(plan,key,recent)
    if len(hits)<2:raise StockError('Too few distinct matching stock clips. Try another genre or wait for available stock.')
    return assemble(plan,folder,seconds,hits,download,size)

def assemble(plan,folder,seconds,hits,downloader,size='1920x1080'):
    genre=plan['genre'];r=random.Random(plan['seed']^0x88C1);temp=folder/'stock_work';temp.mkdir(exist_ok=True)
    max_clips=min(len(hits),8 if genre in SLOW else 9)
    segments=[];credits=[]
    for i,item in enumerate(hits[:max_clips+3]):
        if len(segments)>=max_clips:break
        source=temp/f'clip-{i:02}.mp4';seg=temp/f'segment-{i:02}.mp4'
        try:
            downloader(item,source)
            dur=min(r.uniform(14,27) if genre in SLOW else r.uniform(5,11),max(7,seconds/2))
            cut_clip(source,seg,dur,genre,r,size=size)
            if seg.stat().st_size<10000:raise StockError('Invalid silent shot')
            segments.append(seg)
            credits.append({k:item[k] for k in ('id','user','page','query')})
        except (StockError,subprocess.SubprocessError,OSError,ValueError):seg.unlink(missing_ok=True)
        finally:source.unlink(missing_ok=True)
    if len(segments)<2:raise StockError('Insufficient usable stock footage: no low-quality fallback will be published.')
    manifest=temp/'concat.txt'
    manifest.write_text(''.join("file '"+s.name+"'\n" for s in segments))
    bg=folder/'montage.mp4'
    subprocess.run(['ffmpeg','-nostdin','-hide_banner','-loglevel','error','-y','-f','concat','-safe','1','-i',str(manifest),'-c','copy','-an',str(bg)],
                   check=True,timeout=180)
    # Make original typographic thumbnail from the actual edited footage.
    return bg,credits

def thumbnail(bg,meta,plan,out):
    raw=out.with_suffix('.raw.jpg')
    subprocess.run(['ffmpeg','-nostdin','-hide_banner','-loglevel','error','-y','-ss','1','-i',str(bg),'-frames:v','1',str(raw)],check=True,timeout=30)
    im=ImageOps.fit(Image.open(raw).convert('RGB'),(1280,720));graded=im.convert('RGBA');overlay=Image.new('RGBA',im.size)
    d=ImageDraw.Draw(overlay)
    for y in range(430,720):
        a=int(188*((y-430)/290)**.6);d.line((0,y,1280,y),fill=(5,9,20,a))
    graded=Image.alpha_composite(graded,overlay);d=ImageDraw.Draw(graded)
    name=meta['name'];fontsize=68
    while d.textlength(name,font=visuals.font(fontsize,True))>1160 and fontsize>32:fontsize-=2
    d.text((55,535),name,font=visuals.font(fontsize,True),fill='#ffffff',stroke_width=1,stroke_fill='#000000')
    d.text((59,628),visuals.GENRE_LABELS[plan['genre']],font=visuals.font(28),fill='#e0efff')
    graded.convert('RGB').save(out,quality=89,optimize=True)
    raw.unlink(missing_ok=True)
    if out.stat().st_size>1_900_000:raise StockError('Thumbnail too large')
def add_footage_credits(meta,credits):
    meta=dict(meta);meta['description']=meta['description'].replace('original procedural artwork and a reactive visual display','edited genre-matched stock footage and a subtle reactive visual display')
    suffix='\n\nVisual footage: Pixabay (used under the Pixabay Content License).\n'+ '\n'.join(f"{c['user']}: {c['page']}" for c in credits)
    meta['description']=(meta['description']+suffix)[:4700]
    meta['stock_clips']=credits
    return meta
