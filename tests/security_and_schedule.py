import os,tempfile,threading,http.client,re,json
from datetime import datetime
from urllib.parse import urlencode
with tempfile.TemporaryDirectory() as td:
    os.environ['AMF_DATA']=td
    from musicfactory import store,security,dashboard
    store.init()
    security.secret_file('admin.json',{'origin':'https://music.example.com','password':security.hash_password('very-long-test-password')})
    server=dashboard.ThreadingHTTPServer(('127.0.0.1',0),dashboard.Handler)
    threading.Thread(target=server.serve_forever,daemon=True).start()
    port=server.server_address[1]
    def req(method,path,data=None,cookie=None,origin='https://music.example.com'):
        c=http.client.HTTPConnection('127.0.0.1',port,timeout=3)
        h={}
        if cookie:h['Cookie']=cookie
        if data is not None:h.update({'Origin':origin,'Content-Type':'application/x-www-form-urlencoded'})
        c.request(method,path,body=urlencode(data) if data is not None else None,headers=h)
        r=c.getresponse();out=(r.status,dict(r.getheaders()),r.read().decode());c.close();return out
    assert req('GET','/')[0]==303
    assert req('GET','/media/aaaaaaaaaaaaaaaaaa/video.mp4')[0]==303
    assert req('POST','/login',{'password':'wrong'})[0]==401
    assert req('POST','/login',{'password':'very-long-test-password'},origin='https://evil.example')[0]==403
    code,h,body=req('POST','/login',{'password':'very-long-test-password'})
    assert code==303 and 'HttpOnly' in h['Set-Cookie'] and 'Secure' in h['Set-Cookie'] and 'SameSite=Lax' in h['Set-Cookie']
    cookie=h['Set-Cookie'].split(';')[0]
    code,h,body=req('GET','/',cookie=cookie);assert code==200 and 'Production controls' in body
    csrf=re.search(r'name="csrf" value="([^"]+)"',body).group(1)
    assert req('POST','/queue',{'genre':'hip-hop','seconds':30},cookie=cookie)[0]==403
    assert req('POST','/queue',{'csrf':csrf,'genre':'hip-hop','seconds':30},cookie=cookie)[0]==303
    assert len(store.jobs())==1
    assert req('POST','/enable',{'csrf':csrf,'review':'yes'},cookie=cookie)[0]==400
    assert store.settings()['paused']=='1'
    assert req('POST','/logout',{'csrf':csrf},cookie=cookie)[0]==303
    assert req('GET','/',cookie=cookie)[0]==303
    server.shutdown();server.server_close()
    now=datetime(2026,12,29,8,20,tzinfo=store.PKT)
    assert store.schedule(now)==[]
    store.set_setting('approved','1');store.set_setting('paused','0');store.set_setting('channel_id','test')
    security.secret_file('youtube.json',{'test':True})
    security.secret_file('stock_config.json',{'pixabay_key':'test-key-placeholder'})
    assert len(store.schedule(now))==1
    assert store.schedule(now)==[]
    assert len(store.schedule(datetime(2026,12,29,18,20,tzinfo=store.PKT)))==1
    assert len(store.schedule(datetime(2026,12,29,22,20,tzinfo=store.PKT)))==1
    assert store.schedule(datetime(2026,12,29,23,10,tzinfo=store.PKT))==[]
    print('PASS: protected routes, incorrect password, CSRF, cross-origin, session revocation, disabled default publishing, daily schedule idempotency.')
