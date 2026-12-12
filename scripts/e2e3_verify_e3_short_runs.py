"""Read-only sensitivity (D-49): for E3 cells containing accepted runs with a timed
insertion < 10 s, recompute the faster-engine classification and the COPY > INSERT
result using only repetitions whose compared runs all lasted >= 10 s."""
import json,glob,collections
run=collections.defaultdict(dict)   # cell -> method -> rep -> (docs/s, insert_s)
for f in glob.glob('results/e3/raw/*/run.json'):
    r=json.load(open(f))
    if r['status']!='accepted': continue
    u=r['run']; k=(u['size_kb'],u['depth'],u['batch'],u['index'])
    run[k].setdefault(u['method'],{})[u['rep']]=(r['statistics']['docs_per_s'],r['statistics']['insert_time_s'])
def label(ws):
    if not ws: return 'none'
    return ws[0] if len(set(ws))==1 else 'inconclusive'
def engine(k,minlen):
    m=run[k]; ws=[]
    for rep in sorted(m.get('mongo_insert_many',{})):
        runs=[m[x][rep] for x in ('pg_insert','pg_copy','mongo_insert_many') if rep in m.get(x,{})]
        if len(runs)<3 or min(t for _,t in runs)<minlen: continue
        pg=max(m[x][rep][0] for x in ('pg_insert','pg_copy'))
        ws.append('PG' if pg>m['mongo_insert_many'][rep][0] else 'MG')
    return label(ws),len(ws)
def copyins(k,minlen):
    m=run[k]; ws=[]
    for rep in sorted(set(m.get('pg_copy',{}))&set(m.get('pg_insert',{}))):
        a,b=m['pg_copy'][rep],m['pg_insert'][rep]
        if min(a[1],b[1])<minlen: continue
        ws.append('COPY' if a[0]>b[0] else 'INSERT')
    return label(ws),len(ws)
aff=sorted(k for k in run if any(v[1]<10 for m in run[k].values() for v in m.values()))
print(len(aff),'affected cells')
print('cell | engine all (n) | engine >=10 s (n) | COPY vs INSERT all (n) | >=10 s (n)')
ch=collections.Counter()
for k in aff:
    ea,eb=engine(k,0),engine(k,10); ca,cb=copyins(k,0),copyins(k,10)
    ch['engine', 'no reps left' if eb[1]==0 else ('same' if ea[0]==eb[0] else 'changed')]+=1
    ch['copy', 'no reps left' if cb[1]==0 else ('same' if ca[0]==cb[0] else 'changed')]+=1
    print(k,ea,eb,ca,cb)
print(dict(ch))
