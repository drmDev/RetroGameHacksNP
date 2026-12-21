import sys, bisect
syms=[]
for l in open('syms.txt'):
    n,a=l.split(); syms.append((int(a[1:],16),n))
syms.sort(); addrs=[a for a,_ in syms]
HACK_FIXED=[(0xC2EB,0xC2F3),(0xC459,0xC560),(0xC5FB,0xC633),(0xCC54,0xCC81),(0xFEDB,0xFF30),(0xFFE2,0xFFFA),(0xCD63,0xCD75)]
def name(k):
    bank=k>>16; a=k&0xFFFF
    if a>=0xC000:
        if any(lo<=a<hi for lo,hi in HACK_FIXED):
            i=bisect.bisect_right(addrs,a)-1; return 'HACK '+syms[i][1]
        return 'fix %04X'%(a&0xFFC0)
    if bank==1 and a>=0xB694:
        i=bisect.bisect_right(addrs,a)-1; return 'HACK '+syms[i][1]
    if bank==8 and 0x9697<=a<0xA000: return 'HACK bank8 %04X'%(a&0xFFC0)
    if a<0x8000: return 'RAM %04X'%a if a>=0x500 else 'ZP/RAM'
    return 'b%d %04X'%(bank,a&0xFFC0)
def load(fn):
    d={}; fr=1
    for l in open(fn):
        p=l.split()
        if p[0]=='frames': fr=int(p[1]); continue
        k=int(p[0]); v=int(p[1]); n=name(k); d[n]=d.get(n,0)+v
    return {k:v/fr for k,v in d.items()}
a=load(sys.argv[1]); b=load(sys.argv[2])
print('total per emu frame', int(sum(a.values())), int(sum(b.values())))
rows=sorted(set(a)|set(b), key=lambda k: -(a.get(k,0)-b.get(k,0)))
for k in rows[:45]:
    print('%-28s 2p %7.0f  1p %7.0f  diff %7.0f'%(k,a.get(k,0),b.get(k,0),a.get(k,0)-b.get(k,0)))
cat={}
for k in set(a)|set(b):
    c=k.split()[0]
    if c=='HACK': c='HACK '+('bank8' if 'bank8' in k else k.split()[1][:12])
    cat[c]=cat.get(c,0)+a.get(k,0)-b.get(k,0)
print('--- by category (2p-1p per emu frame)')
for c,v in sorted(cat.items(), key=lambda x:-x[1])[:40]: print('%-24s %7.0f'%(c,v))
big={}
for k in set(a)|set(b):
    c=k.split()[0]
    big[c]=big.get(c,(0,0)); big[c]=(big[c][0]+a.get(k,0), big[c][1]+b.get(k,0))
print('--- totals 2p / 1p')
for c,(x,y) in sorted(big.items(), key=lambda kv:-kv[1][0]): print('%-8s %7.0f %7.0f'%(c,x,y))
