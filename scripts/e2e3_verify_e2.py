import json,glob,statistics as S,collections,sys
W=range(29,80)
runs=collections.defaultdict(list)
for f in glob.glob('results/e2/raw/*/run.json'):
    r=json.load(open(f))
    if r['status']!='accepted': continue
    u=r['run']; runs[(f"{u.get('count',20000)//1000}k s{u['size_kb']} d{u['depth']}",r['strategy'])].append(r)
DS=sorted({k for k,_ in runs},key=lambda x:(int(x.split('k')[0]),x))
q=lambda r,k,p:r['statistics']['queries'][k][p]
upd=lambda r:r['statistics']['updates']['latency']['update']['p50_ms']
def hot(r):
    t=r['counters']['updates']['table'];return t['n_tup_hot_upd']/t['n_tup_upd']
def sel(rs,ex): return [r for r in rs if not(ex and r['run']['order'] in W)]
for ex in (False,True):
    print('\n==== VERSION', 'EXCL window' if ex else 'ALL')
    for ds in DS:
        st={s:sel(runs[(ds,s)],ex) for s in ('P0','PA','PB','PC','M0','MA','MB')}
        m=lambda s,k:S.median([q(r,k,'p50_ms') for r in st[s]]) if st[s] else None
        for k in ('q1','q2'):
            vals={s:m(s,k) for s in st}
            order=sorted((v,s) for s,v in vals.items() if v is not None)
            # per-rep winner PG vs Mongo for pairs
            pr={}
            for a,b in (('P0','M0'),('PA','MA'),('PB','MB')):
                ob={r['run']['rep']:r for r in st[b]}
                pr[a+b]=''.join('P' if q(r,k,'p50_ms')<q(ob[r['run']['rep']],k,'p50_ms') else 'M' for r in sorted(st[a],key=lambda r:r['run']['rep']) if r['run']['rep'] in ob)
            print(ds,k,'rank:',[(s,round(v,3)) for v,s in order[:4]],'| per-rep PG/M winners',pr)
        # per-rep lowest Q2
        reps=sorted({r['run']['rep'] for s in st for r in st[s]})
        low=[]
        for rep in reps:
            c={s:q(r,'q2','p50_ms') for s in st for r in st[s] if r['run']['rep']==rep}
            if c: low.append(min(c,key=c.get))
        bu={'P':S.median([upd(r) for r in st['P0']]) if st['P0'] else None,'M':S.median([upd(r) for r in st['M0']]) if st['M0'] else None}
        ur={s:round(S.median([upd(r) for r in st[s]])/bu[s[0]],2) for s in ('PA','PB','PC','MA','MB') if st[s] and bu[s[0]]}
        hs={s:round(S.median([hot(r) for r in st[s]]),3) for s in ('P0','PA','PB','PC') if st[s]}
        p99={s:round(S.median([q(r,'q1','p99_ms') for r in st[s]]),2) for s in ('PA','PB','PC','MA','MB') if st[s]}
        print(ds,'per-rep lowest Q2:',low,'| upd ratio',ur,'| HOT',hs,'| baseline upd P50',{k:round(v,3) if v else v for k,v in bu.items()},'| Q1 P99',p99, '| n',{s:len(v) for s,v in st.items()})
