"""Original procedural artwork, thumbnail and an audio-reactive visualizer."""
import json, math, random, subprocess
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageFilter
import numpy as np

PALETTES={
 'city':[((12,15,40),(63,34,85),(228,100,116)),((11,28,39),(29,99,110),(236,164,104))],
 'neon':[((9,9,32),(44,15,92),(220,54,233)),((5,18,30),(11,64,89),(45,226,236))],
 'lake':[((14,46,69),(93,138,153),(243,202,154)),((28,39,66),(138,92,132),(255,196,123))],
 'night':[((7,14,35),(14,32,61),(100,150,187)),((14,12,31),(39,29,78),(163,137,205))],
 'mountain':[((18,26,45),(81,83,112),(232,141,92)),((5,22,32),(40,94,93),(220,172,112))]
}
GENRE_LABELS={'hip-hop':'Hip Hop Instrumental','lo-fi':'Lo-Fi Beat','bass':'Deep Bass Instrumental','edm':'EDM Instrumental','relaxing':'Relaxing Piano','sleep':'Gentle Sleep Music','ambient':'Ambient Soundscape','meditation':'Meditation Instrumental','jazz':'Chill Jazz Instrumental','cinematic':'Cinematic Instrumental'}
NAMES={
 'city':(['Midnight','Velvet','Copper','Lantern','Quiet','Afterglow','Indigo','Paper','Silver','Neon','Amber','Sunday'],['Crossroads','Rooftops','Side Streets','Skyline','Signals','Window','Transit','Avenue','Cafe','Drift','Waves','Pages']),
 'neon':(['Electric','Plasma','Obsidian','Crimson','Hyper','Magnetic','Dark','Violet','Chrome','Solar'],['Pulse','Orbit','Velocity','Current','Drive','Rift','Echo','Circuit','Horizon','Engine']),
 'lake':(['Morning','Golden','Still','Gentle','Soft','Autumn','Misty','Hidden','Quiet','Pastel'],['Waters','Shore','Petals','Reflections','Grove','Clouds','Willows','Creek','Meadow','Rain']),
 'night':(['Lunar','Deep','Silent','Distant','Soft','Weightless','Blue','Moonlit','Quiet','Velvet'],['Orbit','Clouds','Tides','Dreams','Harbor','Glade','Horizon','Starlight','Garden','Nightfall']),
 'mountain':(['Glacial','Ember','Bronze','Ancient','Distant','Wild','Twilight','Azure','Silent','Golden'],['Summits','Valley','Canyon','Passage','Sky','Frontier','Horizon','Wings','Ridge','Peak'])
}

def meta(plan,duration,existing=()):
    r=random.Random(plan['seed']^8171); art=plan['art']; a,b=NAMES[art]; label=GENRE_LABELS[plan['genre']]
    name=r.choice(a)+' '+r.choice(b)
    title=f'{name} | {label}'
    for _ in range(150):
        if title not in existing:break
        name=r.choice(a)+' '+r.choice(b);title=f'{name} | {label}'
    if title in existing:title=f'{title} — {str(plan["seed"])[-5:]}'
    desc=(f'{name} is an original {label.lower()}, composed and synthesized by Auto Music Factory. '
          f'An evolving instrumental arrangement at {plan["bpm"]} BPM, accompanied by original procedural artwork and a reactive visual display.\n\n'
          'No vocals, sampled recordings or existing songs were used. This track was generated using a procedural composition system.\n\n'
          f'#Instrumental #OriginalMusic #{plan["genre"].replace("-","").title()}')
    return {'name':name,'title':title,'description':desc,'tags':['original instrumental',label.lower(),plan['genre'],'music visualizer'],'categoryId':'10','seconds':duration}

def font(size,bold=False):
    p='/usr/share/fonts/truetype/dejavu/DejaVuSans'+('-Bold' if bold else '')+'.ttf'
    return ImageFont.truetype(p,size)
def artwork(plan, metadata, path, thumb, width=1920,height=1080):
    r=random.Random(plan['seed']^4371); art=plan['art']; top,bottom,accent=r.choice(PALETTES[art]); w,h=width,height
    t=np.linspace(0,1,h,dtype=np.float32)[:,None,None]; base=np.repeat(np.uint8(np.array(top)[None,None,:]*(1-t)+np.array(bottom)[None,None,:]*t),w,axis=1)
    im=Image.fromarray(base,'RGB'); d=ImageDraw.Draw(im,'RGBA')
    for _ in range(120 if art in ('night','neon') else 46):
        x=r.randrange(w);y=r.randrange(int(h*.68));s=r.choice([1,1,2,3]);d.ellipse((x-s,y-s,x+s,y+s),fill=(*accent,r.randrange(35,135)))
    cx=int(w*r.uniform(.2,.8));cy=int(h*r.uniform(.15,.35));rad=int(h*r.uniform(.06,.12))
    glow=Image.new('RGBA',(w,h)); g=ImageDraw.Draw(glow);g.ellipse((cx-rad*2,cy-rad*2,cx+rad*2,cy+rad*2),fill=(*accent,100))
    im=Image.alpha_composite(im.convert('RGBA'),glow.filter(ImageFilter.GaussianBlur(rad//2)));d=ImageDraw.Draw(im,'RGBA')
    d.ellipse((cx-rad,cy-rad,cx+rad,cy+rad),fill=(*accent,200))
    if art=='city':
        for layer in range(3):
            x=-20
            while x<w:
                ww=r.randrange(40,150); hh=r.randrange(70,230)+layer*45; yy=int(h*.79)-hh+layer*30
                color=(12+layer*6,18+layer*7,35+layer*9,255);d.rectangle((x,yy,x+ww,h),fill=color)
                for wx in range(x+12,x+ww-10,19):
                    for wy in range(yy+12,int(h*.75),23):
                        if r.random()<.26:d.rectangle((wx,wy,wx+5,wy+7),fill=(*accent,95))
                x+=ww+r.randrange(3,12)
    elif art=='neon':
        for i in range(10):
            yy=int(h*.60+(h*.4)*(i/9)**2);d.line((0,yy,w,yy),fill=(*accent,90),width=2)
        for x in range(-w,w*2,w//12):d.line((w*.5,h*.60,x,h),fill=(*accent,75),width=2)
        for i in range(5):
            rr=int(h*(.16+i*.047));d.ellipse((w/2-rr,h*.38-rr,w/2+rr,h*.38+rr),outline=(*accent,95),width=2)
    else:
        for i in range(4):
            pts=[(0,h)]
            baseline=h*(.55+i*.09)
            for j in range(11):
                x=w*j/10; yy=baseline-r.uniform(.05,.19)*h*(1-i*.13);pts.append((x,yy))
            pts.extend([(w,h),(0,h)])
            c=tuple(max(0,int(v*(.85-i*.12))) for v in bottom)
            d.polygon(pts,fill=(*c,255))
        if art in ('lake','night'):
            d.rectangle((0,int(h*.70),w,h),fill=(*top,220))
            for i in range(50):
                y=r.randrange(int(h*.71),h);x=r.randrange(w); length=r.randrange(20,180);d.line((x,y,min(w,x+length),y),fill=(*accent,r.randrange(15,67)),width=2)
    # legible composition; dark translucent panel for contrast.
    d.rectangle((0,int(h*.76),w,h),fill=(4,8,20,175))
    name=metadata['name']; d.text((int(w*.055),int(h*.80)),name,font=font(int(h*.06),True),fill=(245,245,250,255))
    d.text((int(w*.057),int(h*.885)),GENRE_LABELS[plan['genre']],font=font(int(h*.031)),fill=(*accent,255))
    im.convert('RGB').save(path,quality=94)
    im.convert('RGB').resize((1280,720),Image.Resampling.LANCZOS).save(thumb,quality=88)
    return '#%02x%02x%02x'%accent

def video(wav, bg, output, duration, accent, size='1920x1080',fps=24):
    w,h=map(int,size.split('x')); ww=int(w*.48); wh=max(44,int(h*.11))
    color='0x'+accent.lstrip('#')
    filt=(f'[0:v]scale={w}:{h},format=yuv420p[bg];'
          f'[1:a]aformat=channel_layouts=mono,showwaves=s={ww}x{wh}:mode=cline:rate={fps}:colors={color},format=rgba,colorkey=0x000000:0.10:0.10[wave];'
          f'[bg][wave]overlay=x=W-w-{int(w*.06)}:y=H-h-{int(h*.09)}:shortest=1[v]')
    cmd=['ffmpeg','-nostdin','-hide_banner','-loglevel','error','-y','-loop','1','-framerate',str(fps),'-i',str(bg),'-i',str(wav),
       '-filter_complex_threads','1','-filter_complex',filt,'-map','[v]','-map','1:a','-t',str(duration),'-c:v','libx264','-preset','veryfast','-crf','23','-threads','2',
       '-pix_fmt','yuv420p','-c:a','aac','-b:a','320k','-movflags','+faststart',str(output)]
    subprocess.run(cmd,check=True,timeout=max(300,int(duration*10)))
    result=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-show_format','-of','json',str(output)]))
    fmt=result['format'];streams=result['streams']; v=next(x for x in streams if x['codec_type']=='video');a=next(x for x in streams if x['codec_type']=='audio')
    if abs(float(fmt['duration'])-duration)>1 or v['width']!=w or v['height']!=h or a['codec_name']!='aac' or v['codec_name']!='h264':raise ValueError('Video QC failed')
    return {'duration':float(fmt['duration']),'width':w,'height':h,'audio':a['codec_name'],'video':v['codec_name']}

def footage_video(wav,bg,output,duration,genre,size='1920x1080',fps=24):
    """Render edited silent stock footage under the original instrumental."""
    w,h=map(int,size.split('x'))
    slow=genre in ('sleep','relaxing','meditation','ambient')
    # Keep real visual footage dominant. Gentle, smaller waveform on slow genres.
    ww=int(w*(.28 if slow else .40));wh=max(35,int(h*(.055 if slow else .09)))
    color='0xc6ddff' if slow else '0x67e6ff'
    filt=(f'[0:v]scale={w}:{h},format=yuv420p[bg];'
          f'[1:a]aformat=channel_layouts=mono,showwaves=s={ww}x{wh}:mode=cline:rate={fps}:colors={color},format=rgba,colorkey=0x000000:0.10:0.10[wave];'
          f'[bg][wave]overlay=x=W-w-{int(w*.045)}:y=H-h-{int(h*.055)}:shortest=1[v]')
    cmd=['ffmpeg','-nostdin','-hide_banner','-loglevel','error','-y','-stream_loop','-1','-i',str(bg),'-i',str(wav),
         '-filter_complex_threads','1','-filter_complex',filt,'-map','[v]','-map','1:a','-t',str(duration),'-c:v','libx264','-preset','veryfast','-crf','23',
         '-threads','2','-pix_fmt','yuv420p','-c:a','aac','-b:a','320k','-movflags','+faststart',str(output)]
    subprocess.run(cmd,check=True,timeout=max(400,int(duration*12)))
    result=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-show_format','-of','json',str(output)]))
    fmt=result['format'];streams=result['streams'];v=next(x for x in streams if x['codec_type']=='video');a=next(x for x in streams if x['codec_type']=='audio')
    if abs(float(fmt['duration'])-duration)>1 or (v['width'],v['height'])!=(w,h) or a['codec_name']!='aac' or v['codec_name']!='h264':
        raise ValueError('Stock video QC failed')
    return {'duration':float(fmt['duration']),'width':w,'height':h,'audio':a['codec_name'],'video':v['codec_name'],'visual_mode':'stock'}
