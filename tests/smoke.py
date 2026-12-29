import tempfile,os
from pathlib import Path
with tempfile.TemporaryDirectory() as td:
    os.environ['AMF_DATA']=td
    from musicfactory import music,visuals,store,security,worker
    store.init()
    assert store.settings()['paused']=='1'
    p=security.hash_password('this-is-a-very-long-password')
    assert security.verify('this-is-a-very-long-password',p)
    assert not security.verify('wrong',p)
    t=security.new_session();assert security.session(t);security.revoke(t);assert not security.session(t)
    for n in music.PROFILES:
        a=music.make_plan(n,123)
        assert a==music.make_plan(n,123)
        assert a!=music.make_plan(n,456)
        assert music.similarity(music.signature(a),music.signature(a))>0.99
    jid=store.queue('hip-hop',12)
    qc=worker.generate(store.job(jid),preview_size='1280x720')
    assert qc['video']['width']==1280
    assert (Path(td)/'media'/jid/'video.mp4').stat().st_size>10000
    print('PASS: composition diversity, authentication, storage, WAV synthesis, artwork, FFmpeg and ffprobe.')
    print(qc)
