"""Shows what a running Nadi does with the song that plays, one line a second: python tests/watch.py <port of the engine> <seconds>"""
import http.client,json,sys,time
port,long=int(sys.argv[1]),float(sys.argv[2]);sys.stdout.reconfigure(encoding='utf-8')
c=http.client.HTTPConnection('127.0.0.1',port,timeout=5);c.request('GET','/events');r=c.getresponse();end=time.time()+long;last=0
while time.time()<end:
    line=r.readline()
    if not line.startswith(b'data: ') or time.time()-last<1:continue
    last=time.time();f=json.loads(line[6:]);row=f['row'];k=row[38:];n=k[7]
    print(json.dumps(dict(at=row[8].strip(),title=f['track'],artist=f['artist'],mode=row[10],line=row[3],note=row[4],shift=row[11],sound=max(row[14:38]),style=k[1],idle=f['idle']),ensure_ascii=False),flush=True)
