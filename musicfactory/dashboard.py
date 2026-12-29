"""Local-only HTTP service behind Caddy TLS. Server-side auth and CSRF on mutations."""
import base64,hashlib,hmac,html,json,os,re,secrets,shutil,time,urllib.parse as up
from datetime import datetime
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from . import store,security,music,youtube,stock
from .visuals import GENRE_LABELS

CSS="""*{box-sizing:border-box}body{margin:0;background:#0b1020;color:#e9edf8;font:15px/1.5 system-ui,sans-serif}main{max-width:1200px;margin:auto;padding:28px}header{display:flex;align-items:center;justify-content:space-between;gap:12px;margin-bottom:24px}h1{font-size:26px;margin:0;letter-spacing:-.8px}h2{font-size:18px;margin:0 0 14px}h3{font-size:15px;margin:0}small,.muted{color:#a5b1cd}a{color:#bcb6ff}form{margin:0}label{display:block;margin:12px 0 5px;color:#c7cfe4}input,select,textarea{width:100%;color:#eef;background:#121b30;border:1px solid #394361;border-radius:8px;padding:10px;font:inherit}input[type=checkbox]{width:auto;margin-right:8px}button,.button{display:inline-block;cursor:pointer;color:#fff;background:#6558d9;border:0;border-radius:8px;padding:10px 14px;font:inherit;font-weight:650;text-decoration:none;margin:4px 0}button.secondary,.button.secondary{background:#26324d}button.danger{background:#963c4c}button:disabled{opacity:.45;cursor:not-allowed}.grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:16px}.card{border:1px solid #26314d;border-radius:14px;padding:20px;background:#151e32;box-shadow:0 6px 25px #0002;margin-bottom:16px}.metrics{display:grid;grid-template-columns:repeat(3,1fr);gap:14px;margin:12px 0 20px}.metric{padding:16px;background:#141d31;border:1px solid #26314d;border-radius:12px}.number{font-size:28px;font-weight:bold}.tag{display:inline-block;padding:4px 10px;border:1px solid #4b597c;border-radius:18px;color:#ccd6f0;font-size:12px}.ok{color:#88efb7}.warn{color:#ffcc80}.row{display:flex;gap:8px;align-items:center;flex-wrap:wrap}.row form{display:inline}.jobs{display:grid;gap:10px}.job{padding:14px;border:1px solid #34405c;border-radius:12px;display:flex;align-items:center;gap:14px}.job img{width:160px;max-width:35%;border-radius:7px}.job .info{flex:1;min-width:0}.login{max-width:440px;margin:12vh auto}.notice{padding:12px;background:#292344;border:1px solid #5e4f89;border-radius:8px;margin-bottom:15px}.err{color:#ffc5c5;overflow-wrap:anywhere}code{overflow-wrap:anywhere}video{width:100%;max-height:70vh;background:black;border-radius:10px}.footer{margin-top:20px;font-size:12px;color:#8b99b9}@media(max-width:760px){main{padding:14px}.grid,.metrics{grid-template-columns:1fr}.job{align-items:flex-start}.job img{width:100px}h1{font-size:22px}}"""
def e(x):return html.escape(str(x),quote=True)
def page(title,body):return '<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>'+e(title)+' · Auto Music Factory</title><style>'+CSS+'</style><main>'+body+'</main></html>'
def csrf(s):return '<input type="hidden" name="csrf" value="'+e(s['csrf'])+'">'
def form(s,action,body,cls=''):return f'<form method="post" action="{e(action)}" class="{e(cls)}">{csrf(s)}{body}</form>'
def button(label,cls=''):return f'<button class="{e(cls)}" type="submit">{e(label)}</button>'
def job_field(jid):return '<input type="hidden" name="id" value="'+e(jid)+'">'
def admin():return json.loads((store.DATA/'admin.json').read_text())
def login(msg=''):
    return page('Sign in','<div class="login card"><h1>Auto Music Factory</h1><p class="muted">Private production studio</p>'+
        (f'<p class="err">{e(msg)}</p>' if msg else '')+'<form method="post" action="/login"><label for="pw">Admin password</label><input id="pw" name="password" type="password" autocomplete="current-password" required autofocus maxlength="512">'+button('Sign in')+'</form></div>')

class Handler(BaseHTTPRequestHandler):
    server_version='AutoMusicFactory'
    def log_message(self,fmt,*args):pass # Never log OAuth codes, cookies or passwords
    def send(self,status,body=b'',ctype='text/html; charset=utf-8',extra=None):
        if isinstance(body,str):body=body.encode()
        self.send_response(status);self.send_header('Content-Type',ctype);self.send_header('Content-Length',str(len(body)))
        self.headers_common()
        for k,v in (extra or {}).items():self.send_header(k,v)
        self.end_headers()
        if self.command!='HEAD':self.wfile.write(body)
    def headers_common(self):
        self.send_header('Cache-Control','no-store');self.send_header('X-Content-Type-Options','nosniff');self.send_header('Referrer-Policy','no-referrer')
        self.send_header('X-Frame-Options','DENY');self.send_header('Content-Security-Policy',"default-src 'none'; style-src 'unsafe-inline'; img-src 'self'; media-src 'self'; form-action 'self' https://accounts.google.com; base-uri 'none'; frame-ancestors 'none'")
    def redirect(self,url='/',cookie=None):
        extra={'Location':url}
        if cookie:extra['Set-Cookie']=cookie
        self.send(303,extra=extra)
    def token(self):
        try:
            c=SimpleCookie();c.load(self.headers.get('Cookie',''));return c['amf_session'].value if 'amf_session' in c else ''
        except:return ''
    def auth(self):return security.session(self.token())
    def post_data(self):
        if self.headers.get('Content-Type','').split(';')[0]!='application/x-www-form-urlencoded':raise ValueError('Invalid form type')
        n=int(self.headers.get('Content-Length','0'))
        if n<0 or n>60000:raise ValueError('Invalid form size')
        return {k:v[-1] for k,v in up.parse_qs(self.rfile.read(n).decode(),keep_blank_values=True,max_num_fields=25).items()}
    def message(self,title,msg,status=400):
        self.send(status,page(title,f'<div class="card"><h1>{e(title)}</h1><p>{e(msg)}</p><a href="/">Return to studio</a></div>'))
    def do_GET(self):
        p=up.urlparse(self.path);s=self.auth()
        if p.path=='/login':
            if s:self.redirect();return
            self.send(200,login());return
        if not s:self.redirect('/login');return
        if p.path=='/':
            self.send(200,self.dashboard(s));return
        if p.path=='/oauth/callback':
            try:
                q=up.parse_qs(p.query);state=q.get('state',[''])[0];code=q.get('code',[''])[0]
                if not s['oauth_state'] or not hmac.compare_digest(state,s['oauth_state']) or not code:raise ValueError('Google authorization was canceled or state invalid.')
                with store.db() as c:c.execute('UPDATE sessions SET oauth_state=NULL,verifier=NULL WHERE token_hash=?',(s['token_hash'],))
                youtube.exchange(code,s['verifier'],admin()['origin']+'/oauth/callback')
                self.redirect('/?notice=YouTube+connected.+Verify+channel+before+enabling+automation.')
            except Exception as ex:self.message('YouTube authorization failed',str(ex)[:400])
            return
        if p.path.startswith('/preview/'):
            jid=p.path.split('/')[-1];j=store.job(jid)
            if not j or not re.fullmatch('[0-9a-f]{18}',jid) or not (store.DATA/'media'/jid/'video.mp4').exists():self.message('Not found','Preview unavailable.',404);return
            self.send(200,page('Preview',f'<a href="/">← Back to studio</a><h1>{e(json.loads(j["metadata"])["title"])}</h1><p class="muted">Protected preview</p><video controls preload="metadata" poster="/media/{jid}/thumbnail.jpg" src="/media/{jid}/video.mp4"></video><p><a class="button secondary" href="/media/{jid}/video.mp4">Open video</a></p>'));return
        if p.path.startswith('/media/'):
            match=re.fullmatch(r'/media/([0-9a-f]{18})/(video\.mp4|thumbnail\.jpg)',p.path)
            if not match:self.message('Not found','Unknown media.',404);return
            self.media(store.DATA/'media'/match.group(1)/match.group(2));return
        self.message('Not found','Unknown route.',404)
    def media(self,path):
        if not path.is_file():self.send(404,b'Not found','text/plain');return
        size=path.stat().st_size;start=0;end=size-1;status=200
        r=self.headers.get('Range','')
        if r:
            m=re.fullmatch(r'bytes=(\d+)-(\d*)',r)
            if not m:self.send(416,b'','text/plain',{'Content-Range':f'bytes */{size}'});return
            start=int(m.group(1));end=min(size-1,int(m.group(2))) if m.group(2) else size-1
            if start>end:self.send(416,b'','text/plain',{'Content-Range':f'bytes */{size}'});return
            status=206
        self.send_response(status);self.headers_common();self.send_header('Content-Type','video/mp4' if path.suffix=='.mp4' else 'image/jpeg')
        self.send_header('Content-Length',str(end-start+1));self.send_header('Accept-Ranges','bytes')
        if status==206:self.send_header('Content-Range',f'bytes {start}-{end}/{size}')
        self.end_headers()
        with path.open('rb') as f:
            f.seek(start);remain=end-start+1
            try:
                while remain:
                    data=f.read(min(remain,128*1024))
                    if not data:break
                    self.wfile.write(data);remain-=len(data)
            except (BrokenPipeError,ConnectionResetError):pass
    def do_POST(self):
        p=up.urlparse(self.path).path
        try:
            if self.headers.get('Origin')!=admin()['origin']:self.message('Request blocked','Origin check failed.',403);return
            data=self.post_data()
            if p=='/login':
                ip=self.headers.get('X-Forwarded-For',self.client_address[0]).split(',')[0].strip()[:100]
                if not security.login_allowed(ip):self.send(429,login('Too many attempts. Wait 15 minutes.'));return
                if not security.verify(data.get('password',''),admin()['password']):self.send(401,login('Invalid password.'));return
                security.reset_attempts(ip);token=security.new_session()
                self.redirect('/',f'amf_session={token}; Path=/; HttpOnly; Secure; SameSite=Lax; Max-Age=28800');return
            s=self.auth()
            if not s or not hmac.compare_digest(data.get('csrf',''),s['csrf']):self.message('Request blocked','Sign in and try again.',403);return
            if p=='/logout':
                security.revoke(self.token());self.redirect('/login','amf_session=; Path=/; HttpOnly; Secure; SameSite=Lax; Max-Age=0');return
            if p=='/queue':
                genre=data['genre'];seconds=int(data['seconds'])
                if genre not in music.PROFILES or not 20<=seconds<=1800:raise ValueError('Invalid genre or duration.')
                if sum(j['status'] in ('queued','rendering') for j in store.jobs(100))>=6:raise ValueError('Queue full (six jobs maximum).')
                store.queue(genre,seconds)
            elif p=='/samples':
                if sum(j['status'] in ('queued','rendering') for j in store.jobs(100))>2:raise ValueError('Wait for existing jobs first.')
                for g in ('hip-hop','bass','relaxing','sleep'):store.queue(g,45)
            elif p=='/stock/config':
                key=data.get('key','').strip()
                if not re.fullmatch(r'[A-Za-z0-9_-]{12,160}',key):raise ValueError('Paste a valid Pixabay API key.')
                security.secret_file('stock_config.json',{'pixabay_key':key})
                store.set_setting('paused','1')
            elif p=='/oauth/config':
                cfg=json.loads(data['json']);web=cfg.get('web',{})
                if not web.get('client_id','').endswith('.apps.googleusercontent.com') or not web.get('client_secret'):raise ValueError('Use the downloaded OAuth Web application JSON.')
                expected=admin()['origin']+'/oauth/callback'
                if expected not in web.get('redirect_uris',[]):raise ValueError('OAuth client does not include '+expected)
                security.secret_file('oauth_client.json',{'web':{'client_id':web['client_id'],'client_secret':web['client_secret']}})
                store.set_setting('paused','1');store.set_setting('channel_id','');store.set_setting('channel_title','')
                (store.DATA/'youtube.json').unlink(missing_ok=True)
            elif p=='/oauth/connect':
                state=secrets.token_urlsafe(30);verifier=secrets.token_urlsafe(60);challenge=base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip('=')
                with store.db() as c:c.execute('UPDATE sessions SET oauth_state=?,verifier=? WHERE token_hash=?',(state,verifier,s['token_hash']))
                self.redirect(youtube.auth_url(state,challenge,admin()['origin']+'/oauth/callback'));return
            elif p=='/oauth/disconnect':
                store.set_setting('paused','1');store.set_setting('channel_id','');store.set_setting('channel_title','')
                (store.DATA/'youtube.json').unlink(missing_ok=True)
            elif p=='/settings':
                short=int(data['short']);long=int(data['long']);privacy=data['privacy']
                if short not in range(3,9) or long not in range(10,31) or privacy not in ('private','unlisted','public'):raise ValueError('Invalid duration or privacy.')
                if privacy=='public' and data.get('confirm_public')!='yes':raise ValueError('Confirm public upload permission.')
                store.set_setting('short_minutes',short);store.set_setting('long_minutes',long);store.set_setting('privacy',privacy)
            elif p=='/enable':
                cfg=store.settings()
                if not cfg['channel_id'] or not (store.DATA/'youtube.json').exists():raise ValueError('Connect YouTube first.')
                if not stock.stock_key():raise ValueError('Configure the Pixabay stock footage key first.')
                if data.get('review')!='yes' or not any(j['quality'] and j['status'] in ('ready','uploaded') and json.loads(j['quality']).get('video',{}).get('visual_mode')=='stock' for j in store.jobs(100)):raise ValueError('Review at least one real-footage sample and confirm quality before starting.')
                if cfg['privacy']=='public' and data.get('public')!='yes':raise ValueError('Confirm automatic public publishing.')
                store.set_setting('approved','1');store.set_setting('paused','0')
            elif p=='/pause':store.set_setting('paused','1')
            elif p=='/upload':
                j=store.job(data.get('id',''))
                privacy=data.get('privacy')
                if not j or j['status']!='ready' or privacy not in ('private','unlisted','public') or not store.settings()['channel_id']:raise ValueError('Ready preview and connected YouTube required.')
                if data.get('confirm')!='yes':raise ValueError('Confirm this upload.')
                store.change(j['id'],status='upload_pending',privacy=privacy,auto=0)
            elif p=='/discard':
                j=store.job(data.get('id',''))
                if not j or j['status'] not in ('ready','failed','upload_review'):raise ValueError('Only completed previews may be discarded.')
                shutil.rmtree(store.DATA/'media'/j['id'],ignore_errors=True);store.change(j['id'],status='discarded')
            else:self.message('Not found','Unknown action.',404);return
            self.redirect()
        except Exception as ex:self.message('Action not completed',str(ex)[:400])
    def dashboard(self,s):
        cfg=store.settings();rows=store.jobs(60);running=cfg['paused']=='0'; connected=bool(cfg['channel_id'])
        q=up.parse_qs(up.urlparse(self.path).query);notice=q.get('notice',[''])[0]
        out=['<header><div><h1>Auto Music Factory</h1><small>Private studio · Pakistan time</small></div>',form(s,'/logout',button('Sign out','secondary')),'</header>']
        if notice:out.append('<div class="notice">'+e(notice)+'</div>')
        out.append('<div class="metrics"><div class="metric"><small>Automation</small><div class="number '+('ok' if running else 'warn')+'">'+('Running' if running else 'Paused')+'</div></div><div class="metric"><small>Daily slots</small><div class="number">3</div></div><div class="metric"><small>Total uploaded</small><div class="number">'+str(sum(j['status']=='uploaded' for j in store.jobs(100000)))+'</div></div></div>')
        out.append('<div class="grid"><section class="card"><h2>Production controls</h2><p class="muted">Queue a new instrumental for private review.</p>')
        opts=''.join(f'<option value="{e(k)}">{e(v)}</option>' for k,v in GENRE_LABELS.items())
        out.append(form(s,'/queue','<label>Genre</label><select name="genre">'+opts+'</select><label>Duration (seconds)</label><input name="seconds" type="number" min="20" max="1800" value="240" required>'+button('Generate preview')))
        out.append(form(s,'/samples',button('Create 4 genre samples (45 s each)','secondary')))
        out.append('</section><section class="card"><h2>Daily schedule</h2><p>8 AM · Sleep / relaxing / ambient</p><p>6 PM · Hip hop / lo-fi / jazz</p><p>10 PM · Bass / EDM</p><p class="muted">Approximate production start; publication follows render and checks.</p>')
        opts=''.join(f'<option {"selected" if cfg["privacy"]==v else ""}>{v}</option>' for v in ('private','unlisted','public'))
        out.append(form(s,'/settings',f'<label>Short track minutes (3–8)</label><input name="short" type="number" value="{e(cfg["short_minutes"])}" min="3" max="8"><label>Long track minutes (10–30)</label><input name="long" type="number" value="{e(cfg["long_minutes"])}" min="10" max="30"><label>Upload visibility</label><select name="privacy">{opts}</select><label><input type="checkbox" name="confirm_public" value="yes">I authorize public uploads if selected.</label>'+button('Save schedule','secondary')))
        if running:out.append(form(s,'/pause',button('Pause automatic publishing','danger')))
        else:out.append(form(s,'/enable','<label><input type="checkbox" name="review" value="yes" required>I listened to the samples and approve the quality.</label><label><input type="checkbox" name="public" value="yes">I authorize unattended public uploads if selected.</label>'+button('Enable automation')))
        out.append('</section></div><section class="card"><h2>Real-world video footage</h2>')
        out.append('<p class="ok">Pixabay key saved. New songs use genre-matched real footage.</p>' if stock.stock_key() else '<p class="warn">No stock-video key. Manual previews use procedural artwork; auto-production remains off.</p>')
        out.append(form(s,'/stock/config','<label>Pixabay API key</label><input type="password" name="key" autocomplete="off" required placeholder="Paste your existing Pixabay key">'+button('Save video source','secondary')))
        out.append('<p class="muted">Ocean and quiet landscapes for relaxation; moonlit or rain scenes for sleep; sports cars, tracks and urban nightlife for builds with strong bass. Stock-video audio is removed.</p></section><section class="card"><h2>YouTube connection</h2>')
        if connected:out.append(f'<p class="ok">Connected: {e(cfg["channel_title"])} ({e(cfg["channel_id"])})</p>'+form(s,'/oauth/disconnect',button('Disconnect and pause','secondary')))
        else:
            out.append('<p class="muted">No YouTube channel connected. Redirect URI:</p><p><code>'+e(admin()['origin']+'/oauth/callback')+'</code></p>')
            if (store.DATA/'oauth_client.json').exists():out.append(form(s,'/oauth/connect',button('Authorize YouTube')))
            out.append(form(s,'/oauth/config','<label>Google Cloud OAuth Web client JSON</label><textarea name="json" rows="3" autocomplete="off" required placeholder="Paste downloaded JSON"></textarea>'+button('Save OAuth client','secondary')))
        out.append('</section><section class="card"><div class="row"><h2>Production history</h2><a class="button secondary" href="/">Refresh</a></div><div class="jobs">')
        if not rows:out.append('<p class="muted">No tracks yet. Create four samples to begin.</p>')
        for j in rows:
            m=json.loads(j['metadata']) if j['metadata'] else {}; jid=j['id'];title=m.get('title',GENRE_LABELS[j['genre']]);status=j['status']
            img=(store.DATA/'media'/jid/'thumbnail.jpg').exists()
            out.append('<div class="job">'+(f'<img src="/media/{jid}/thumbnail.jpg" alt="Original track artwork">' if img else '')+f'<div class="info"><h3>{e(title)}</h3><div class="row"><span class="tag">{e(status)}</span><small>{j["seconds"]//60}m {j["seconds"]%60}s · {e(datetime.fromtimestamp(j["created"],store.PKT).strftime("%b %d, %I:%M %p"))}</small></div>')
            if j['quality']:out.append('<small class="ok">Audio/video QC passed · similarity compared</small>')
            if j['error']:out.append('<p class="err">'+e(j['error'])+'</p>')
            if j['youtube_id']:out.append(f'<p><a href="https://www.youtube.com/watch?v={e(j["youtube_id"])}" target="_blank" rel="noopener noreferrer">View YouTube video</a></p>')
            if status=='ready':
                out.append(f'<a class="button secondary" href="/preview/{jid}">Preview</a>')
                if connected:out.append(form(s,'/upload',job_field(jid)+'<select name="privacy"><option>private</option><option>unlisted</option><option>public</option></select><label><input type="checkbox" name="confirm" value="yes" required>I approve this upload.</label>'+button('Upload track')))
            if status in ('ready','failed','upload_review'):out.append(form(s,'/discard',job_field(jid)+button('Discard local preview','secondary')))
            out.append('</div></div>')
        out.append('</div></section><p class="footer">Original procedural synthesis. Similarity checks do not guarantee copyright clearance or monetization. Upload failures pause automation for review.</p>')
        return page('Studio',''.join(out))
def main():
    store.init();admin()
    ThreadingHTTPServer(('127.0.0.1',8765),Handler).serve_forever()
if __name__=='__main__':main()
