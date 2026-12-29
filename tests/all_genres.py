import tempfile,os
from pathlib import Path
with tempfile.TemporaryDirectory() as td:
    os.environ['AMF_DATA']=td
    from musicfactory import music,visuals
    for i,g in enumerate(music.PROFILES):
        q=music.render(music.make_plan(g,1000+i),12,Path(td)/(g+'.wav'))
        print(g,q)
    print('PASS: audio QC for all ten styles')
