import json,glob,collections,statistics as S
cell=collections.defaultdict(dict)
for f in glob.glob('results/e3/raw/*/run.json'):
    r=json.load(open(f))
    if r['status']!='accepted': continue
    u=r['run']; k=(u['size_kb'],u['depth'],u['batch'],u['index'])
    cell[k].setdefault(u['method'],{})[u['rep']]=(r['statistics']['docs_per_s'],r['statistics']['mb_per_s'],r['dataset']['count'],r.get('storage_after_insert'))
def cmp(a,b,k):
    A,B=cell[k].get(a,{}),cell[k].get(b,{})
    return ''.join('1' if A[x][0]>B[x][0] else '0' for x in sorted(set(A)&set(B)))
print('cell | COPY>INSERT | Mongo>COPY | Mongo>INSERT')
for k in sorted(cell):
    print(k, cmp('pg_copy','pg_insert',k), cmp('mongo_insert_many','pg_copy',k), cmp('mongo_insert_many','pg_insert',k))
print('\nbatch 1000 / batch 100 median docs/s ratio (different n_docs!)')
for s in (1,4,16):
  for d in (1,3,5):
    for x in ('none','a'):
      out=[]
      for m in ('pg_insert','pg_copy','mongo_insert_many'):
        a=cell[(s,d,1000,x)].get(m); b=cell[(s,d,100,x)].get(m)
        if a and b: out.append(f"{m}:{S.median(v[0] for v in a.values())/S.median(v[0] for v in b.values()):.2f}")
      print(s,d,x,out)
print('\nindex cost, equal-count groups: a/none median docs/s; per-run ranges')
for g in ((4,1,100),(4,1,1000),(4,5,100)):
  for m in ('pg_insert','pg_copy','mongo_insert_many'):
    A=[v[0] for v in cell[g+('a',)][m].values()]; N=[v[0] for v in cell[g+('none',)][m].values()]
    print(g,cell[g+('a',)][m][1][2],m,f"a {S.median(A):,.0f} [{min(A):,.0f}-{max(A):,.0f}] none {S.median(N):,.0f} [{min(N):,.0f}-{max(N):,.0f}] ratio {S.median(A)/S.median(N):.3f} separated={'a<none' if max(A)<min(N) else ('a>none' if min(A)>max(N) else 'overlap')}")
print('\nMB/s ranges by size (all accepted):')
for s in (1,4,16):
  v=[x[1] for k in cell if k[0]==s for m in cell[k] for x in cell[k][m].values()]
  print(s, round(min(v),1), round(max(v),1))

print('\nfaster engine per cell (best PG method vs MongoDB, per repetition)')
res=collections.defaultdict(list)
for k,m in sorted(cell.items()):
    w=[]
    for rep in sorted(m.get('mongo_insert_many',{})):
        pg=max(m[x][rep][0] for x in ('pg_insert','pg_copy') if rep in m.get(x,{}))
        w.append('PG' if pg>m['mongo_insert_many'][rep][0] else 'MG')
    res[(k[0],'n/a' if not w else (w[0] if len(set(w))==1 else 'inconclusive'))].append(k[1:])
for k in sorted(res): print(k,len(res[k]))
print('\naccepted runs with insert window < 10 s')
low=collections.Counter(); cells=set(); allv=[]
for f in glob.glob('results/e3/raw/*/run.json'):
    r=json.load(open(f))
    if r['status']!='accepted': continue
    s=r['statistics']['insert_time_s']; u=r['run']; allv.append(s)
    if s<10: low[(u['size_kb'],u['method'])]+=1; cells.add((u['size_kb'],u['depth'],u['batch'],u['index']))
print('total',sum(low.values()),'of',len(allv),'cells',len(cells),'min',round(min(allv),2),dict(sorted(low.items())))
