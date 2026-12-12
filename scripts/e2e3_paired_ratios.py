"""D-51: PostgreSQL/MongoDB ratios as the median of paired per-repetition ratios with min-max.
Prints Q1/Q2 P50 ratios (PG/MG) for every E2 dataset and pair, all runs and excluding the window (orders 29-79)."""
import json,glob,statistics as S
d={}
for f in glob.glob('results/e2/raw/*/run.json'):
    r=json.load(open(f)); u=r['run']
    for q in ('q1','q2'):
        d[(u['count'],u['size_kb'],u['depth'],u['strategy'],u['rep'],q)]=(r['statistics']['queries'][q]['p50_ms'],u['order'])
W=lambda o:29<=o<=79
for (n,s,dp) in sorted({k[:3] for k in d}):
    for pg,mg in (('P0','M0'),('PA','MA'),('PB','MB')):
        for q in ('q1','q2'):
            for excl in (False,True):
                rs=[]
                for rep in range(1,6):
                    a,b=d.get((n,s,dp,pg,rep,q)),d.get((n,s,dp,mg,rep,q))
                    if a and b and not (excl and (W(a[1]) or W(b[1]))): rs.append(a[0]/b[0])
                if rs: print(n,s,dp,pg+'/'+mg,q,'excl' if excl else 'all',len(rs),f"median {S.median(rs):.2f} range {min(rs):.2f}-{max(rs):.2f}")
