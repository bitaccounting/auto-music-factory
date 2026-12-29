"""Original, rule-based music synthesis. No recordings, samples or external music."""
import json, math, random, wave
from dataclasses import dataclass
from difflib import SequenceMatcher
from pathlib import Path
import numpy as np

SR = 44100
@dataclass(frozen=True)
class Profile:
    bpm: tuple
    scale: tuple
    progressions: tuple
    lead: str
    pad: str
    drum: str
    density: float
    low: float
    art: str

MAJ=(0,2,4,5,7,9,11)
MIN=(0,2,3,5,7,8,10)
DOR=(0,2,3,5,7,9,10)
PROFILES={
 "hip-hop":Profile((76,94),MIN,((0,5,2,6),(0,3,5,4),(0,2,6,3)), "keys","warm","boom",.76,.85,"city"),
 "lo-fi":Profile((64,83),DOR,((0,3,4,2),(0,5,1,4),(2,5,0,3)), "rhodes","warm","soft",.69,.55,"city"),
 "bass":Profile((125,150),MIN,((0,0,5,6),(0,6,3,5),(0,3,6,4)), "pluck","synth","trap",.8,1.15,"neon"),
 "edm":Profile((112,132),MIN,((0,5,2,6),(0,3,5,6),(2,5,0,4)), "synth","warm","dance",.8,.78,"neon"),
 "relaxing":Profile((48,70),MAJ,((0,4,5,3),(0,2,3,4),(5,3,0,4)), "piano","air","none",.48,.22,"lake"),
 "sleep":Profile((35,52),MAJ,((0,3,5,3),(0,5,2,0),(0,2,3,0)), "bell","air","none",.18,.12,"night"),
 "ambient":Profile((44,65),DOR,((0,3,5,2),(0,2,6,3),(0,4,2,5)), "bell","air","none",.32,.18,"night"),
 "meditation":Profile((38,60),MAJ,((0,3,0,4),(0,5,3,0),(0,2,0,5)), "bell","warm","none",.22,.14,"lake"),
 "jazz":Profile((88,115),DOR,((1,4,0,5),(0,3,1,4),(2,5,1,4)), "rhodes","warm","brush",.78,.5,"city"),
 "cinematic":Profile((58,90),MIN,((0,5,3,6),(0,2,5,4),(0,6,2,3)), "piano","strings","soft",.48,.45,"mountain"),
}

def degree(root, scale, i): return root + scale[i%7]+12*(i//7)
def hz(n): return 440*2**((n-69)/12)
def signature(plan):
    notes=plan['motif']; return {"genre":plan['genre'],"bpm":plan['bpm'],
       "chords":plan['progression']+plan['alternate'],
       "intervals":[notes[i+1][1]-notes[i][1] for i in range(len(notes)-1)],
       "rhythm":[str(x[0])+":"+str(x[2]) for x in notes],"lead":plan['lead']}

def similarity(a,b):
    def ratio(k): return SequenceMatcher(None,a[k],b[k],autojunk=False).ratio()
    if not a['intervals'] or not b['intervals']: return 0
    return .45*ratio('intervals')+.25*ratio('rhythm')+.20*ratio('chords')+.05*(a['lead']==b['lead'])+.05*(abs(a['bpm']-b['bpm'])<4)

def make_plan(genre,seed):
    p=PROFILES[genre]; r=random.Random(seed); bpm=r.randint(*p.bpm); root=r.choice(range(48,60))
    a=list(r.choice(p.progressions)); b=list(r.choice([x for x in p.progressions if list(x)!=a]))
    times=sorted(r.sample([0,.5,1,1.5,2,2.5,3,3.5,4,4.5,5,5.5,6,6.5,7,7.5],r.randint(4,9)))
    cur=r.randrange(0,7)
    motif=[]
    for t in times:
        cur=max(-2,min(10,cur+r.choice([-2,-1,-1,0,1,1,2,3])))
        motif.append((t,cur,r.choice([.5,.75,1,1.25,1.5])))
    return {"genre":genre,"seed":seed,"bpm":bpm,"root":root,"scale":list(p.scale),"progression":a,"alternate":b,
            "motif":motif,"lead":p.lead,"pad":p.pad,"art":p.art,"variation":r.randrange(100000)}

def tone(kind,n,dur,amp,pan):
    d=max(1,int(dur*SR)); t=np.arange(d,dtype=np.float32)/SR; w=2*np.pi*hz(n)*t
    s=np.sin(w)
    if kind in ('piano','keys','rhodes','pluck','bell'):
        extra={'piano':(.26,.12,.065),'keys':(.20,.08,.035),'rhodes':(.14,.04,.015),'pluck':(.28,.07,.03),'bell':(.06,.025,.07)}[kind]
        s=s+extra[0]*np.sin(w*2)+extra[1]*np.sin(w*3)+extra[2]*np.sin(w*(4.09 if kind=='bell' else 4))
        e=np.exp(-t*(3.6 if kind=='pluck' else 1.6 if kind=='bell' else 2.2))
        attack=.012 if kind!='bell' else .04
    elif kind in ('air','warm','strings','synth'):
        depth={'air':.09,'warm':.18,'strings':.21,'synth':.22}[kind]
        s=.65*s+.20*np.sin(w*1.003)+.15*np.sin(w*.997)+depth*np.sin(w*2)+depth*.22*np.sin(w*3)
        e=.7+.3*np.sin(t*1.4)**2; attack=.17 if kind!='synth' else .06
    else: # bass: audible on modest speakers, no clipping-based boost
        s=.85*s+.19*np.sin(w*2)+.06*np.sin(w*3); e=np.exp(-t*.75); attack=.018
    e=e*np.minimum(t/attack,1)*np.minimum((dur-t)/min(.18,dur*.3),1)
    s=(s*e*amp).astype(np.float32)
    return np.stack((s*np.sqrt((1-pan)/2),s*np.sqrt((1+pan)/2)),axis=1)

def drum(kind,amp,rng):
    dur={'kick':.44,'snare':.22,'hat':.095}[kind]; t=np.arange(int(SR*dur),dtype=np.float32)/SR
    if kind=='kick':
        s=np.sin(2*np.pi*(48*t+6*(1-np.exp(-t*30))))*np.exp(-t*11)
    else:
        n=rng.normal(0,1,len(t)).astype(np.float32); high=np.diff(n,prepend=0)*.45
        s=(.25*np.sin(2*np.pi*180*t)+.62*high if kind=='snare' else high)*np.exp(-t*(19 if kind=='snare' else 48))
    s*=np.minimum(t/.003,1)*np.minimum((dur-t)/.02,1)*amp
    return np.stack((s*.7,s*.68),axis=1)

def render(plan, seconds, path):
    p=PROFILES[plan["genre"]]; r=random.Random(plan['seed']^0xABCD); rng=np.random.default_rng(plan['seed'])
    beat=60/plan['bpm']; bar_frames=round(beat*4*SR); beat=bar_frames/4/SR
    total=int(seconds*SR); count=math.ceil(total/bar_frames); carry=np.zeros((SR*8,2),dtype=np.float32)
    peak=0.; energy=0.; written=0
    with wave.open(str(path),'wb') as f:
        f.setparams((2,2,SR,0,'NONE','not compressed'))
        for bar in range(count):
            # A/B/A/contrast, evolve arrangement with section and phrase.
            sec=bar//8; phrase=bar%8; phase=(sec+plan['variation'])%5
            prog=plan['alternate'] if phase in (1,3) else plan['progression']
            cd=prog[phrase%4]; chord=[degree(plan['root'],plan['scale'],cd+i) for i in (0,2,4,6)]
            mix=np.zeros((bar_frames+len(carry),2),dtype=np.float32); mix[:len(carry)]+=carry
            def add(x,at):
                i=max(0,round(at*beat*SR)); n=min(len(x),len(mix)-i)
                if n>0: mix[i:i+n]+=x[:n]
            # Sustained voices, independent stereo field.
            for i,n in enumerate(chord):
                if i==3 and (p.drum in ('dance','trap','boom') or plan['genre']=='sleep'): continue
                note=n+(12 if i==0 else 0)
                add(tone(p.pad,note,beat*4.15,.055 if p.drum!='none' else .082,(-.48,.22,.48,-.2)[i]),0)
            # Bass variations depending on genre, musical chord-following.
            if p.low>.25:
                pat=([0,1,2,3] if p.drum=='dance' else r.choice([[0,1.5,2.75],[0,2,3.25],[0,.75,2.5]]))
                for j,b in enumerate(pat):
                    add(tone('bass',chord[0]-12+(7 if phrase==7 and j==len(pat)-1 else 0),beat*.78,.21*p.low,0),b)
            else:
                add(tone('bass',chord[0]-12,beat*3.8,.06*p.low,0),0)
            # Motif transposition/answer and changing rhythmic density.
            if not (phase==3 and phrase<2):
                for pos,i,length in plan['motif']:
                    if int(pos//4)!=(bar%2): continue
                    if r.random()>p.density or (plan['genre']=='sleep' and bar%4 not in (1,3)): continue
                    local=pos%4; d=i+cd+(2 if phase==1 and phrase>=4 else 0)
                    note=degree(plan['root']+12,plan['scale'],d)
                    add(tone(p.lead,note,beat*length*(1.5 if p.drum=='none' else 1),.14 if p.drum!='none' else .10,r.uniform(-.28,.28)),local)
            if p.drum!='none' and bar>0 and (phase!=3 or phrase>=2):
                kicks=[0,1,2,3] if p.drum=='dance' else r.choice([[0,2.5],[0,1.5,3],[0,2,3.5]])
                for at in kicks: add(drum('kick', .30 if p.drum!='brush' else .11,rng),at)
                for at in [1,3]: add(drum('snare',.12 if p.drum in ('soft','brush') else .22,rng),at)
                spacing=.25 if p.drum=='trap' and phrase in (3,7) else .5
                for at in np.arange(0,4,spacing):
                    if r.random()<.8:add(drum('hat',r.uniform(.025,.065),rng),float(at)+(0.10 if plan['genre'] in ('lo-fi','jazz') and int(at*2)%2 else 0))
            carry=mix[bar_frames:].copy()
            y=mix[:min(bar_frames,total-written)]
            # Soft saturation, overall fades and stereo-safe peak reserve.
            y=np.tanh(y*1.9)*.90
            tt=(np.arange(len(y))+written)/SR
            fade=min(4,seconds*.10)
            y*=np.minimum(1,np.minimum(tt/fade,(seconds-tt)/fade)).reshape(-1,1)
            peak=max(peak,float(np.abs(y).max())); energy+=float(np.sum(y*y,dtype=np.float64))
            f.writeframes((np.clip(y,-.99,.99)*32767).astype('<i2').tobytes()); written+=len(y)
    rms=math.sqrt(energy/(total*2))
    if peak>=.985 or rms<.003 or rms>.45: raise ValueError(f'audio QC failed: peak={peak}, rms={rms}')
    return {'sample_rate':SR,'seconds':seconds,'peak':round(peak,5),'rms':round(rms,5),'clipped_samples':0}
