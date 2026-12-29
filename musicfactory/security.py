import hashlib,hmac,json,os,secrets,time
from . import store

def hash_password(password,salt=None):
    salt=salt or secrets.token_hex(20)
    key=hashlib.pbkdf2_hmac('sha256',password.encode(),bytes.fromhex(salt),600_000)
    return {'salt':salt,'digest':key.hex(),'iterations':600000}
def verify(password,record):
    if len(password)>512:return False
    return hmac.compare_digest(hash_password(password,record['salt'])['digest'],record['digest'])
def new_session():
    token=secrets.token_urlsafe(40);csrf=secrets.token_urlsafe(28)
    with store.db() as c:
        c.execute('DELETE FROM sessions WHERE expires<?',(time.time(),))
        c.execute('INSERT INTO sessions(token_hash,csrf,expires) VALUES(?,?,?)',(digest(token),csrf,time.time()+8*3600))
    return token
def digest(token):return hashlib.sha256(token.encode()).hexdigest()
def session(token):
    if not token or len(token)>100:return None
    with store.db() as c:
        row=c.execute('SELECT * FROM sessions WHERE token_hash=? AND expires>?',(digest(token),time.time())).fetchone()
        return dict(row) if row else None
def revoke(token):
    with store.db() as c:c.execute('DELETE FROM sessions WHERE token_hash=?',(digest(token),))
def login_allowed(ip):
    now=time.time()
    with store.db() as c:
        c.execute('BEGIN IMMEDIATE')
        c.execute('DELETE FROM login_attempts WHERE ts<?',(now-900,))
        count=c.execute('SELECT COUNT(*) FROM login_attempts WHERE ip=?',(ip,)).fetchone()[0]
        global_count=c.execute('SELECT COUNT(*) FROM login_attempts').fetchone()[0]
        if count>=8 or global_count>=35:return False
        c.execute('INSERT INTO login_attempts VALUES(?,?)',(now,ip));return True
def reset_attempts(ip):
    with store.db() as c:c.execute('DELETE FROM login_attempts WHERE ip=?',(ip,))
def secret_file(path,data):
    p=store.DATA/path;tmp=p.with_suffix('.new');fd=os.open(tmp,os.O_WRONLY|os.O_CREAT|os.O_TRUNC,0o600)
    with os.fdopen(fd,'w') as f:json.dump(data,f)
    os.replace(tmp,p)
