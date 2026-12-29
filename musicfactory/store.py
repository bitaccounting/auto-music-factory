import contextlib, json, os, secrets, sqlite3, time
from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo

DATA=Path(os.environ.get('AMF_DATA','data')).resolve()
DB=DATA/'studio.sqlite3'
PKT=ZoneInfo('Asia/Karachi')
SCHEMA='''
CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY,value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS jobs(id TEXT PRIMARY KEY,genre TEXT NOT NULL,seconds INTEGER NOT NULL,status TEXT NOT NULL,
 created REAL NOT NULL,updated REAL NOT NULL,slot TEXT UNIQUE,auto INTEGER NOT NULL DEFAULT 0,attempts INTEGER NOT NULL DEFAULT 0,
 seed INTEGER,signature TEXT,metadata TEXT,quality TEXT,youtube_id TEXT,error TEXT,privacy TEXT,upload_url TEXT);
CREATE TABLE IF NOT EXISTS sessions(token_hash TEXT PRIMARY KEY,csrf TEXT NOT NULL,expires REAL NOT NULL,oauth_state TEXT,verifier TEXT);
CREATE TABLE IF NOT EXISTS login_attempts(ts REAL NOT NULL,ip TEXT NOT NULL);
'''
@contextlib.contextmanager
def db():
    DATA.mkdir(parents=True,exist_ok=True,mode=0o700)
    c=sqlite3.connect(DB,timeout=20);c.row_factory=sqlite3.Row
    try:
        c.execute('PRAGMA busy_timeout=20000')
        yield c;c.commit()
    except: c.rollback();raise
    finally:c.close()
def init():
    with db() as c:
        c.executescript(SCHEMA)
        c.execute('PRAGMA journal_mode=WAL')
        for k,v in {'paused':'1','privacy':'public','channel_id':'','channel_title':'','short_minutes':'4','long_minutes':'20','approved':'0'}.items():
            c.execute('INSERT OR IGNORE INTO settings VALUES(?,?)',(k,v))
def settings():
    with db() as c:return {r['key']:r['value'] for r in c.execute('SELECT * FROM settings')}
def set_setting(key,value):
    with db() as c:c.execute('INSERT INTO settings VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value',(key,str(value)))
def queue(genre,seconds,slot=None,auto=False,privacy=None):
    if not privacy:privacy='private'
    jid=secrets.token_hex(9); now=time.time()
    with db() as c:
        c.execute('INSERT OR IGNORE INTO jobs(id,genre,seconds,status,created,updated,slot,auto,privacy) VALUES(?,?,?,?,?,?,?,?,?)',
        (jid,genre,seconds,'queued',now,now,slot,int(auto),privacy))
        return jid if c.execute('SELECT changes()').fetchone()[0] else None
def job(jid):
    with db() as c:
        r=c.execute('SELECT * FROM jobs WHERE id=?',(jid,)).fetchone();return dict(r) if r else None
def jobs(limit=50):
    with db() as c:return [dict(r) for r in c.execute('SELECT * FROM jobs ORDER BY created DESC LIMIT ?',(limit,))]
def change(jid,**kw):
    legal={'status','attempts','seed','signature','metadata','quality','youtube_id','error','privacy','upload_url','auto'}
    if not kw.keys()<=legal:raise ValueError('bad job field')
    kw['updated']=time.time()
    with db() as c:c.execute('UPDATE jobs SET '+','.join(k+'=?' for k in kw)+' WHERE id=?',(*kw.values(),jid))
def claim(status,new_status):
    with db() as c:
        c.execute('BEGIN IMMEDIATE')
        r=c.execute('SELECT * FROM jobs WHERE status=? ORDER BY created LIMIT 1',(status,)).fetchone()
        if not r:return None
        c.execute('UPDATE jobs SET status=?,updated=? WHERE id=?',(new_status,time.time(),r['id']))
        return dict(r)
def history(jid):
    with db() as c:
        rows=c.execute('SELECT signature,metadata FROM jobs WHERE signature IS NOT NULL AND id<>? ORDER BY created',(jid,)).fetchall()
        return [(json.loads(r['signature']),json.loads(r['metadata']) if r['metadata'] else {}) for r in rows]
def schedule(now=None):
    now=now or datetime.now(PKT);s=settings()
    if s['paused']=='1' or s['approved']!='1' or not s['channel_id'] or not (DATA/'youtube.json').exists() or not (DATA/'stock_config.json').exists():return []
    slots=[(8,('sleep','relaxing','ambient','meditation'),int(s['long_minutes'])*60),
           (18,('hip-hop','lo-fi','jazz','cinematic'),int(s['short_minutes'])*60),
           (22,('bass','edm','hip-hop'),int(s['short_minutes'])*60)]
    created=[]
    for hour,genres,seconds in slots:
        elapsed=now.hour*60+now.minute-hour*60
        if 0<=elapsed<120:
            jid=queue(genres[now.date().toordinal()%len(genres)],seconds,f'{now.date()}-{hour:02}',True,s['privacy'])
            if jid:created.append(jid)
    return created
