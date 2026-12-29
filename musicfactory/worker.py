import fcntl,json,os,secrets,shutil,time,traceback
from pathlib import Path
from . import store,music,visuals,youtube,stock

def generate(j, preview_size='1920x1080'):
    jid=j['id']; folder=store.DATA/'media'/jid;folder.mkdir(parents=True,exist_ok=True,mode=0o700)
    if shutil.disk_usage(store.DATA).free<2*1024**3:raise RuntimeError('Less than 2 GiB free; remove unneeded previews before continuing.')
    history=store.history(jid); existing=[m.get('title') for _,m in history]
    plan=None
    for _ in range(24):
        cand=music.make_plan(j['genre'],secrets.randbits(32));sig=music.signature(cand)
        if all(music.similarity(sig,s)<.81 for s,m in history):
            plan=cand;break
    if plan is None:raise RuntimeError('Could not find a sufficiently distinct musical signature. Try a different genre.')
    meta=visuals.meta(plan,j['seconds'],existing)
    store.change(jid,seed=plan['seed'],signature=json.dumps(sig),metadata=json.dumps(meta))
    (folder/'composition.json').write_text(json.dumps(plan,indent=2))
    a=music.render(plan,j['seconds'],folder/'audio.wav')
    if stock.stock_key():
        bg,credits=stock.montage(plan,folder,j['seconds'],history,preview_size)
        meta=stock.add_footage_credits(meta,credits)
        store.change(jid,metadata=json.dumps(meta))
        stock.thumbnail(bg,meta,plan,folder/'thumbnail.jpg')
        v=visuals.footage_video(folder/'audio.wav',bg,folder/'video.mp4',j['seconds'],j['genre'],preview_size)
        shutil.rmtree(folder/'stock_work',ignore_errors=True)
        bg.unlink(missing_ok=True)
    elif j['auto']:
        raise RuntimeError('Automatic production requires stock footage; configure Pixabay first.')
    else:
        color=visuals.artwork(plan,meta,folder/'art.jpg',folder/'thumbnail.jpg')
        v=visuals.video(folder/'audio.wav',folder/'art.jpg',folder/'video.mp4',j['seconds'],color,preview_size)
        v['visual_mode']='procedural-preview'
    # Wave/thumbnail/video quality verified; keep only compressed media and composition.
    (folder/'audio.wav').unlink()
    return {'audio':a,'video':v,'similarity_threshold':.81,'history_compared':len(history)}

def once():
    store.schedule()
    s=store.settings()
    # Pause blocks all automatic publication, even for a scheduled job already queued.
    j=store.claim('upload_pending','uploading')
    if j:
        if j['auto'] and s['paused']=='1':
            store.change(j['id'],status='ready',auto=0,error='Auto paused; preview kept for manual approval.')
            return True
        folder=store.DATA/'media'/j['id']
        try:
            vid,warning=youtube.upload(j,folder/'video.mp4',folder/'thumbnail.jpg',json.loads(j['metadata']))
            store.change(j['id'],status='uploaded',youtube_id=vid,error=warning)
            shutil.rmtree(folder,ignore_errors=True)
        except Exception as e:
            store.change(j['id'],status='upload_review',error=str(e)[:400]);store.set_setting('paused','1')
        return True
    j=store.claim('queued','rendering')
    if not j:return False
    attempts=j['attempts']+1
    store.change(j['id'],attempts=attempts,error=None)
    try:
        qc=generate(j)
        config=store.settings()
        status='upload_pending' if j['auto'] and config['approved']=='1' and config['paused']=='0' else 'ready'
        store.change(j['id'],status=status,quality=json.dumps(qc))
    except Exception as e:
        # One repeat of a failed render; uploads are never blindly retried.
        shutil.rmtree(store.DATA/'media'/j['id'],ignore_errors=True)
        store.change(j['id'],status='queued' if attempts<2 else 'failed',error=str(e)[:400])
    return True

def main():
    store.init()
    lock=(store.DATA/'worker.lock').open('a')
    fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    with store.db() as c:
        c.execute("UPDATE jobs SET status=CASE WHEN attempts<2 THEN 'queued' ELSE 'failed' END WHERE status='rendering'")
        # Crash during upload is intentionally not retried; could already exist remotely.
        c.execute("UPDATE jobs SET status='upload_review',error='Worker restarted during upload; verify in YouTube Studio.' WHERE status='uploading'")
    while True:
        try:
            if not once():time.sleep(20)
        except Exception:
            traceback.print_exc();time.sleep(30)
if __name__=='__main__':main()
