#!/usr/bin/env python3
"""Strict authenticated list persistence through published -> candidate -> redeploy."""
import json, os, pathlib, urllib.request, urllib.parse, urllib.error, http.cookiejar
base=os.environ['BASE_URL'].rstrip('/')
phase=os.environ['SMOKE_PHASE']
state=pathlib.Path(os.environ['SUPERCOMPUTER_OUTPUT_DIR'])/'koffan-seed.json'
jar=http.cookiejar.CookieJar(); client=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))
def request(path, data=None, method=None, opener=client):
    body=urllib.parse.urlencode(data).encode() if data is not None else None
    req=urllib.request.Request(base+path,data=body,method=method)
    with opener.open(req,timeout=30) as r: return r.status, r.read().decode(), r.url
status,text,url=request('/login'); assert status==200 and 'password' in text.lower()
_,_,url=request('/login',{'password':'invalid-validation-password'},opener=urllib.request.build_opener())
assert '/login' in url
_,_,url=request('/login',{'password':os.environ['APP_PASSWORD']}); assert '/login' not in url
status,text,_=request('/lists?format=json'); assert status==200
lists=json.loads(text)
name='Railway original persistent groceries'
if phase=='boot':
    assert not state.exists(), 'boot state already exists'
    assert not any(x['name']==name for x in lists), 'boot list already exists'
    status,_,_=request('/lists',{'name':name,'icon':'cart'}); assert status==200
    _,text,_=request('/lists?format=json'); matches=[x for x in json.loads(text) if x['name']==name]; assert len(matches)==1
    state.write_text(json.dumps({'id':matches[0]['id'],'name':name}))
else:
    assert state.exists(), 'original seed missing; refusing recreation'
seed=json.loads(state.read_text())
_,text,_=request('/lists?format=json')
assert any(x['id']==seed['id'] and x['name']==seed['name'] for x in json.loads(text)), 'original list lost'
status,text,_=request('/lists/'+str(seed['id'])); assert status==200 and name in text
try:
    request('/lists',{'name':''})
    raise AssertionError('empty list accepted')
except urllib.error.HTTPError as e: assert e.code==400
print(json.dumps({'phase':phase,'original_list_id':seed['id'],'authenticated_read':True,'negative_validation':True}))
