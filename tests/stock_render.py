"""Offline test: two synthetic moving clips stand in for provider footage.
Tests editing/stream mapping, not the actual live stock provider."""
import os,tempfile,subprocess,shutil,json
from pathlib import Path
with tempfile.TemporaryDirectory() as td:
    os.environ['AMF_DATA']=td
    from musicfactory import stock,music,visuals
    folder=Path(td)/'job';folder.mkdir()
    sources=[]
    for i,pattern in enumerate(['testsrc2','smptebars']):
        p=Path(td)/f'synthetic{i}.mp4'
        # Include a synthetic source-audio track only to verify that our montage strips it.
        subprocess.run(['ffmpeg','-nostdin','-v','error','-y','-f','lavfi','-i',pattern+'=s=320x180:r=24',
                        '-f','lavfi','-i','sine=frequency=1500:sample_rate=44100','-t','8','-c:v','libx264','-threads','1','-c:a','aac',str(p)],check=True)
        sources.append(p)
    hits=[{'id':i+1,'user':'Test footage','page':'https://pixabay.com/videos/','query':'offline fixture'} for i in range(2)]
    def fetch(item,dst):shutil.copyfile(sources[item['id']-1],dst)
    plan=music.make_plan('relaxing',321);meta=visuals.meta(plan,12)
    bg,credits=stock.assemble(plan,folder,12,hits,fetch,'640x360')
    assert len(credits)==2
    probe=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-of','json',str(bg)]))
    assert all(x['codec_type']=='video' for x in probe['streams'])
    stock.thumbnail(bg,meta,plan,folder/'thumbnail.jpg')
    assert 'Visual footage: Pixabay' in stock.add_footage_credits(meta,credits)['description']
    music.render(plan,12,folder/'audio.wav')
    q=visuals.footage_video(folder/'audio.wav',bg,folder/'video.mp4',12,'relaxing','640x360')
    assert q['visual_mode']=='stock' and q['duration']==12 and q['audio']=='aac'
    print('PASS: two-shot montage, source-audio removal, visual credits, thumbnail and original-only soundtrack',q)
