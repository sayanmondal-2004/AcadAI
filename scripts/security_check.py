"""Read-only production authorization checks plus logout of disposable account A."""
import getpass, json, urllib.request, urllib.error, urllib.parse, re

def main():
    base=input('Render HTTPS base URL: ').strip().rstrip('/')
    if not re.fullmatch(r'https://[a-zA-Z0-9.-]+(?::443)?',base): raise SystemExit('Use an HTTPS origin only.')
    a=input('Disposable account A student ID: ').strip().upper()
    b=input('Disposable account B student ID: ').strip().upper()
    if a==b or not all(re.fullmatch(r'[A-Z0-9_-]+',x) for x in (a,b)): raise SystemExit('Use two distinct valid test IDs.')
    ta=getpass.getpass('Account A access token (hidden): ').strip()
    tb=getpass.getpass('Account B access token (hidden): ').strip()
    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self,*args,**kwargs): return None
    opener=urllib.request.build_opener(NoRedirect())
    def req(path,token=None,method='GET'):
        headers={'Authorization':'Bearer '+token} if token else {}
        try:
            with opener.open(urllib.request.Request(base+path,headers=headers,method=method),timeout=90) as r: return r.status
        except urllib.error.HTTPError as e: return e.code
    results=[]
    def check(label,actual,expected):
        ok=actual in expected; results.append(ok); print(f'{"PASS" if ok else "FAIL"} {label}: HTTP {actual} (expected {expected})'); return ok
    if not check('A own profile',req('/auth/profile/'+a,ta),(200,)): return 1
    if not check('B own profile',req('/auth/profile/'+b,tb),(200,)): return 1
    for suffix in ('','/records','/academic-profile','/chat/sessions'):
        check('A cannot access B '+suffix,req('/students/'+b+suffix,ta),(403,404))
        check('B cannot access A '+suffix,req('/students/'+a+suffix,tb),(403,404))
    check('Missing token rejected',req('/auth/profile/'+a),(401,403))
    check('Logout A',req('/auth/logout/'+a,ta,'POST'),(200,))
    check('Revoked A token rejected',req('/auth/profile/'+a,ta),(401,))
    check('B remains signed in',req('/auth/profile/'+b,tb),(200,))
    return 0 if all(results) else 1
if __name__=='__main__': raise SystemExit(main())
