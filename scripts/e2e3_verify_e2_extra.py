import json,glob,gzip,collections,statistics as S
W=range(29,80)
R=[json.load(open(f)) for f in glob.glob('results/e2/raw/*/run.json')]
key=lambda r:(f"{r['run'].get('count',20000)//1000}k s{r['run']['size_kb']} d{r['run']['depth']}",r['strategy'])
g=collections.defaultdict(list)
for r in R: g[key(r)].append(r)
print('build s (all / excl) and index MB')
for k in sorted(g):
    if k[1] in ('P0','M0'): continue
    rs=g[k]; b=[r['index_build']['build_s'] for r in rs]; be=[r['index_build']['build_s'] for r in rs if r['run']['order'] not in W]
    iname=f"{rs[0]['target']}__{k[1].lower()}"; sz=[r['storage_after_index']['indexes'][iname] for r in rs]
    print(k, round(S.median(b),3), round(S.median(be),3) if be else None, f"[{min(b):.3f}-{max(b):.3f}]", 'MB', round(S.median(sz)/2**20,3), 'size spread', len(set(sz)))
print('\nMongo Q2/Q1 plans: median keysExamined, docsExamined, nReturned')
for k in sorted(g):
    if k[1] not in ('MA','MB','PA','PB','PC'): continue
    r=g[k][0]; folder=glob.glob(f"results/e2/raw/*{r['run_id'][16:]}")[0]
    p=json.load(gzip.open(folder+'/plans.json.gz'))
    for kind in ('q1','q2'):
        ps=[x for x in p if x['key'].split(':')[1]==kind]
        if k[1].startswith('M'):
            print(k,kind,'keys',S.median(x['totalKeysExamined'] for x in ps),'docs',S.median(x['totalDocsExamined'] for x in ps),'ret',S.median(x['nReturned'] for x in ps))
        else:
            print(k,kind,'nodes',sorted({t for x in ps for t in x['node_types']}))
print('\nwindow vs other: diskstats during update phase (dominant device), all E2 runs')
def dk(r):
    d=r['disk']['updates']; dev=max(d,key=lambda x:d[x]['w_s']); return d[dev]['w_s'],d[dev]['w_await_ms']
for lab,sel in (('window',lambda r:r['run']['order'] in W),('other',lambda r:r['run']['order'] not in W)):
    v=[dk(r) for r in R if sel(r)]
    ws=[x[0] for x in v]; wa=[x[1] for x in v]
    print(lab,len(v),'w/s median',round(S.median(ws)),f"[{min(ws):.0f}-{max(ws):.0f}]",'w_await median',round(S.median(wa),2),f"[{min(wa):.2f}-{max(wa):.2f}]")
print('\nwindow/other ratio of Q P50, baselines vs indexed; update P50')
qb,qi,u=[],[],[]
for k,rs in g.items():
    w=[r for r in rs if r['run']['order'] in W]; o=[r for r in rs if r['run']['order'] not in W]
    if not w or not o: continue
    for kind in ('q1','q2'):
        x=S.median(r['statistics']['queries'][kind]['p50_ms'] for r in w)/S.median(r['statistics']['queries'][kind]['p50_ms'] for r in o)
        (qb if k[1] in ('P0','M0') else qi).append(x)
    u.append(S.median(r['statistics']['updates']['latency']['update']['p50_ms'] for r in w)/S.median(r['statistics']['updates']['latency']['update']['p50_ms'] for r in o))
f=lambda v:f"median {S.median(v):.2f} range {min(v):.2f}-{max(v):.2f} n={len(v)}"
print('baseline queries',f(qb)); print('indexed queries',f(qi)); print('updates',f(u))
print('window start/end', min(r['started_at'] for r in R if r['run']['order'] in W), max(r['finished_at'] for r in R if r['run']['order'] in W))
print('E2 first/last', min(r['started_at'] for r in R), max(r['finished_at'] for r in R))

print('\nwithin-run flatness of update latency in window runs (tenths of the update phase)')
import csv
out=[]
for r in R:
    if r['run']['order'] not in W: continue
    f=glob.glob(f"results/e2/raw/*{r['run_id'][16:]}/latencies.csv.gz")[0]
    lat=[int(x['latency_ns'])/1e6 for x in csv.DictReader(gzip.open(f,'rt')) if x['phase']=='update']
    n=len(lat)//10; seg=[S.median(lat[i*n:(i+1)*n]) for i in range(10)]
    typ=1.16 if r['engine']=='postgres' else 1.27
    out.append((min(seg)/typ, max(seg)/min(seg)))
print('runs',len(out),'min tenth/typical',round(min(o[0] for o in out),2),'max/min tenth: median',round(S.median(o[1] for o in out),2),'max',round(max(o[1] for o in out),2))
