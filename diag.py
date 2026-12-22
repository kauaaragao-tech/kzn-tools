import json,re,time,urllib.request as u,sys,subprocess,os
B='http://127.0.0.1:47615'
for _ in range(60):
    try:
        if json.load(u.urlopen(B+'/api/state'))['engine']['ready']: break
    except Exception: pass
    time.sleep(2)
T=re.search(r'KZN = "([^"]+)',u.urlopen(B+'/').read().decode())[1]
def post(p,b):
    try: return json.load(u.urlopen(u.Request(B+'/api/'+p,json.dumps(b).encode(),{'X-KZN':T}),timeout=200))
    except u.HTTPError as e: return json.loads(e.read())
for url in ['https://www.youtube.com/watch?v=aqz-KE-bpKQ','https://www.instagram.com/p/DXsXEi1D1oa/']:
    t=time.time(); a=post('analyze',{'url':url}); print('ANALISE',round(time.time()-t),json.dumps(a,ensure_ascii=True)[:900],flush=True)
    if 'id' not in a: continue
    for r in ([{'type':'audio','ext':'mp3'},{'type':'image','ext':'png'},{'type':'video','quality':1080},{'type':'video','quality':2160}] if a['kind']=='video' else [{'ext':'png'}]):
        t=time.time(); j=post('download',{'id':a['id'],**r}).get('job')
        while time.time()-t<400:
            s=json.load(u.urlopen(B+'/api/jobs'))[j]
            if s['state'] not in('queued','running'): break
            time.sleep(1)
        print('DOWNLOAD',r,round(time.time()-t),json.dumps(s),flush=True)
