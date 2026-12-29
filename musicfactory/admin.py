import argparse,getpass,re
from . import store,security
def main():
    p=argparse.ArgumentParser();p.add_argument('hostname');a=p.parse_args()
    if not re.fullmatch(r'[a-zA-Z0-9](?:[a-zA-Z0-9.-]*[a-zA-Z0-9])?',a.hostname) or '.' not in a.hostname:raise SystemExit('Use a DNS hostname, e.g. music.example.com')
    store.init()
    while True:
        pw=getpass.getpass('New dashboard password (at least 16 characters): ')
        if len(pw)<16:print('Use a longer password.');continue
        if pw!=getpass.getpass('Repeat password: '):print('Passwords did not match.');continue
        break
    security.secret_file('admin.json',{'origin':'https://'+a.hostname.lower(),'password':security.hash_password(pw)})
    with store.db() as c:c.execute('DELETE FROM sessions');c.execute('DELETE FROM login_attempts')
    print('Dashboard admin configured. Existing sessions revoked.')
if __name__=='__main__':main()
