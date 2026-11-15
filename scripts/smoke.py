#!/usr/bin/env python3
"""Server-side auth/list/item persistence, NOT browser Secure-cookie/TLS proof.
Boat-only transport: replay the unchanged Secure cookie only to the exact owned
worker origin. Live HTTPS validation must instead use a normal cookie jar.
"""
import json, os, pathlib, urllib.request, urllib.parse, urllib.error, http.cookiejar
from proof_guard import initial_lists
base=os.environ['BASE_URL'].rstrip('/'); origin=urllib.parse.urlsplit(base)[:2]
assert origin[0]=='http' and origin[1], 'this transport adapter is worker-local HTTP only'
phase=os.environ['SMOKE_PHASE']; state=pathlib.Path(os.environ['SUPERCOMPUTER_OUTPUT_DIR'])/'koffan-seed.json'
jar=http.cookiejar.CookieJar(); cookie_header=None
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl): return None
client=urllib.request.build_opener(NoRedirect(),urllib.request.HTTPCookieProcessor(jar))
def request(path,data=None,method=None,follow=True,authenticated=True):
    url=urllib.parse.urljoin(base+'/',path)
    body=urllib.parse.urlencode(data).encode() if data is not None else None
    for _ in range(8):
        assert urllib.parse.urlsplit(url)[:2]==origin, 'cross-origin redirect refused'
        headers={'Cookie':cookie_header} if authenticated and cookie_header else {}
        req=urllib.request.Request(url,data=body,method=method,headers=headers)
        try: r=client.open(req,timeout=30)
        except urllib.error.HTTPError as e:
            if e.code not in (301,302,303,307,308): raise
            r=e
        status=r.status; text=r.read().decode(); location=r.headers.get('Location')
        if status not in (301,302,303,307,308) or not follow: return status,text,url
        assert location; url=urllib.parse.urljoin(url,location)
        assert urllib.parse.urlsplit(url)[:2]==origin, 'cross-origin redirect refused'
        if status in (301,302,303): body=None;method='GET'
    raise AssertionError('redirect limit')
status,text,_=request('/login');assert status==200 and 'password' in text.lower()
_,_,url=request('/login',{'password':'invalid-validation-password'},authenticated=False)
assert '/login' in url
status,_,_=request('/login',{'password':os.environ['APP_PASSWORD']},follow=False,authenticated=False)
assert status in (302,303), 'successful login must redirect'
cookies=[c for c in jar if c.name=='session']; assert len(cookies)==1
cookie=cookies[0]; assert cookie.secure and cookie.has_nonstandard_attr('HttpOnly') and cookie.path=='/'
assert cookie._rest.get('SameSite')=='Lax', 'cookie attributes must remain unchanged'
cookie_header=cookie.name+'='+cookie.value
_,text,_=request('/lists?format=json'); lists=initial_lists(json.loads(text),phase,state.exists());name='Railway original persistent groceries'
if phase=='boot':
    assert not state.exists() and not any(x['name']==name for x in lists), 'boot must be pristine'
    assert request('/lists',{'name':name,'icon':'cart'})[0]==200
    _,text,_=request('/lists?format=json'); matches=[x for x in json.loads(text) if x['name']==name]; assert len(matches)==1
    seed={'id':matches[0]['id'],'name':name}
    request('/lists/'+str(seed['id'])+'/activate',{})
    assert request('/sections',{'name':'Original groceries'})[0]==200
    _,text,_=request('/api/data?list_id='+str(seed['id']));sections=[x for x in json.loads(text)['sections'] if x['name']=='Original groceries'];assert len(sections)==1
    seed['section_id']=sections[0]['id']
    assert request('/items',{'section_id':seed['section_id'],'name':'Original apples','description':'Retain me through maintenance','quantity':'3'})[0]==200
    _,text,_=request('/api/data?list_id='+str(seed['id']));items=[i for sec in json.loads(text)['sections'] for i in (sec['items'] or []) if i['name']=='Original apples'];assert len(items)==1
    seed['item_id']=items[0]['id'];state.write_text(json.dumps(seed))
else: assert state.exists(), 'original seed missing; refusing recreation'
seed=json.loads(state.read_text());_,text,_=request('/lists?format=json')
assert any(x['id']==seed['id'] and x['name']==seed['name'] for x in json.loads(text)), 'original list lost'
_,text,_=request('/api/data?list_id='+str(seed['id']));items=[i for sec in json.loads(text)['sections'] if sec['id']==seed['section_id'] for i in (sec['items'] or [])]
assert any(i['id']==seed['item_id'] and i['name']=='Original apples' and i['quantity']==3 and i['description']=='Retain me through maintenance' for i in items), 'original item lost'
try:
    request('/lists',{'name':''});raise AssertionError('empty list accepted')
except urllib.error.HTTPError as e: assert e.code==400
print(json.dumps({'phase':phase,'original_list_id':seed['id'],'original_item_id':seed['item_id'],'server_auth_persistence':True,'browser_secure_cookie_verified':False,'tls_verified':False}))
