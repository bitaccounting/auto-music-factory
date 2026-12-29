"""YouTube Data API: OAuth web authorization and resumable video upload."""
import json, urllib.request as ur, urllib.parse as up, urllib.error as ue, os, time
from pathlib import Path
from .store import DATA,settings,change,set_setting

API='https://www.googleapis.com/youtube/v3'
TOKEN='https://oauth2.googleapis.com/token'
SCOPE='https://www.googleapis.com/auth/youtube.upload https://www.googleapis.com/auth/youtube.readonly'
class APIError(RuntimeError):pass
def call(url,method='GET',data=None,headers=None,timeout=60,allow=()):
    req=ur.Request(url,data=data,headers=headers or {},method=method)
    try:
        with ur.urlopen(req,timeout=timeout) as r:return r.status,dict(r.headers),r.read()
    except ue.HTTPError as e:
        body=e.read(2000)
        if e.code in allow:return e.code,dict(e.headers),body
        # don't leak credentials or resumable URLs in error logs
        msg=''
        try:msg=json.loads(body).get('error',{}).get('message','')
        except:pass
        raise APIError(f'Google API HTTP {e.code}: {str(msg)[:250]}') from None
    except (OSError,TimeoutError):raise APIError('Google API connection interrupted') from None
def form(url,formdata):
    return json.loads(call(url,'POST',up.urlencode(formdata).encode(),{'Content-Type':'application/x-www-form-urlencoded'})[2])
def oauth_cfg():
    data=json.loads((DATA/'oauth_client.json').read_text())
    c=data.get('web')
    if not c or not c.get('client_id') or not c.get('client_secret'):raise ValueError('Upload a Google OAuth Web application JSON file first.')
    return c
def auth_url(state,challenge,callback):
    c=oauth_cfg()
    return 'https://accounts.google.com/o/oauth2/v2/auth?'+up.urlencode({'client_id':c['client_id'],'redirect_uri':callback,'response_type':'code','scope':SCOPE,'access_type':'offline','prompt':'consent','state':state,'code_challenge':challenge,'code_challenge_method':'S256'})
def save_token(data):
    p=DATA/'youtube.json';tmp=p.with_suffix('.new'); fd=os.open(tmp,os.O_WRONLY|os.O_CREAT|os.O_TRUNC,0o600)
    with os.fdopen(fd,'w') as f:json.dump(data,f)
    os.replace(tmp,p)
def exchange(code,verifier,callback):
    c=oauth_cfg(); token=form(TOKEN,{'client_id':c['client_id'],'client_secret':c['client_secret'],'code':code,'code_verifier':verifier,'redirect_uri':callback,'grant_type':'authorization_code'})
    if not token.get('refresh_token'):raise APIError('Google did not return a refresh token; revoke prior consent and reconnect.')
    channel=channel_info(token['access_token'])
    save_token(token);set_setting('channel_id',channel['id']);set_setting('channel_title',channel['snippet']['title'])
    set_setting('paused','1')
    return channel
def access():
    c=oauth_cfg();t=json.loads((DATA/'youtube.json').read_text())
    if not t.get('refresh_token'):raise APIError('Reconnect YouTube.')
    result=form(TOKEN,{'client_id':c['client_id'],'client_secret':c['client_secret'],'refresh_token':t['refresh_token'],'grant_type':'refresh_token'})
    return result['access_token']
def channel_info(token):
    result=json.loads(call(API+'/channels?'+up.urlencode({'part':'id,snippet','mine':'true'}),headers={'Authorization':'Bearer '+token})[2])
    items=result.get('items',[])
    if len(items)!=1:raise APIError('Expected exactly one authorized YouTube channel. Reconnect and choose the correct channel.')
    return items[0]
def upload(job,video,thumb,meta):
    token=access();hdr={'Authorization':'Bearer '+token}
    channel=channel_info(token)
    if channel['id']!=settings()['channel_id']:raise APIError('Authorized target channel mismatch: reconnect and review.')
    privacy=job['privacy']
    body={'snippet':{'title':meta['title'][:100],'description':meta['description'][:4800],'tags':meta['tags'],'categoryId':'10'},
          'status':{'privacyStatus':privacy,'selfDeclaredMadeForKids':False,'containsSyntheticMedia':True}}
    total=video.stat().st_size
    st,h,_=call('https://www.googleapis.com/upload/youtube/v3/videos?'+up.urlencode({'part':'snippet,status','uploadType':'resumable'}),
        'POST',json.dumps(body).encode(),{**hdr,'Content-Type':'application/json','X-Upload-Content-Length':str(total),'X-Upload-Content-Type':'video/mp4'})
    url=next(v for k,v in h.items() if k.lower()=='location')
    if not url.startswith('https://www.googleapis.com/') and not url.startswith('https://upload.youtube.com/'):
        raise APIError('Unexpected upload endpoint')
    change(job['id'],upload_url=url)
    offset=0; size=8*1024*1024; upload_result=None
    with video.open('rb') as f:
        while offset<total:
            f.seek(offset); chunk=f.read(size); end=offset+len(chunk)-1
            try:
                st,h,b=call(url,'PUT',chunk,{**hdr,'Content-Type':'video/mp4','Content-Length':str(len(chunk)),'Content-Range':f'bytes {offset}-{end}/{total}'},timeout=180,allow=(308,500,502,503,504))
            except APIError:
                # Check session status; if ambiguous, deliberately mark review rather than start another upload.
                time.sleep(3)
                st,h,b=call(url,'PUT',b'',{**hdr,'Content-Length':'0','Content-Range':f'bytes */{total}'},timeout=60,allow=(308,))
            if st in (200,201):
                upload_result=json.loads(b);break
            if st!=308:raise APIError(f'Upload uncertain (HTTP {st}); check Studio before retrying.')
            range_header=next((v for k,v in h.items() if k.lower()=='range'),'')
            new=int(range_header.split('-')[-1])+1 if range_header else 0
            if new<=offset:raise APIError('Upload did not advance; review in YouTube Studio before retrying.')
            offset=new
    if not upload_result or not upload_result.get('id'):raise APIError('Upload outcome uncertain; review YouTube Studio.')
    vid=upload_result['id'];change(job['id'],youtube_id=vid,upload_url=None)
    try:
        call('https://www.googleapis.com/upload/youtube/v3/thumbnails/set?'+up.urlencode({'videoId':vid,'uploadType':'media'}),'POST',thumb.read_bytes(),{**hdr,'Content-Type':'image/jpeg'},timeout=60)
        return vid,None
    except APIError as e:return vid,'Video uploaded; thumbnail was not set: '+str(e)
