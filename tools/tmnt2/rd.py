"""Recursive-descent listing of TMNT II (USA): python tools/tmnt2/rd.py <outdir>
Writes pairNN.txt (8 KiB bank pairs, id $20-$3A even, mapped at $8000-$BFFF) and fixed.txt.
Follows LDA #pair / JSR $DB11 and the inline jump tables of JSR $CC98. Extra seeds: SEEDS."""
import os,sys
ROOT=os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','..')
sys.path.insert(0,os.path.join(ROOT,'tools','common'))
from d6502 import OPS,SIZE,FMT
rom=open(os.path.join(ROOT,'games', 'nes', 'tmnt-2-nes','Teenage Mutant Ninja Turtles II - The Arcade Game (USA).nes'),'rb').read()[16:]
SEEDS=[(0x3c,a) for a in ()]+[(int(p,16),int(a,16)) for p,a in (s.split(':') for s in sys.argv[2:])]
def rb(p,a):
    return rom[0x3C000+a-0xC000] if a>=0xC000 else rom[(p&31)*8192+a-0x8000]
w=lambda p,a: rb(p,a)|rb(p,a+1)<<8
ins={}; tabs={}; xref={}
todo=[(0x3c,0xFDA1),(0x3c,0xFE0C)]+SEEDS
todo+=[(0x3c,w(0x3c,0xF95E+2*i)) for i in range(21)]
seen=set()
while todo:
    p,pc=todo.pop()
    if (p,pc) in seen or pc<0x8000: continue
    a_=None
    while 0x8000<=pc<0xFFFA:
        k=(p if pc<0xC000 else 0,pc)
        if (p,pc) in seen or k in ins and pc<0xC000: break
        seen.add((p,pc))
        op=rb(p,pc)
        if op not in OPS: ins[k]=f'{pc:04X}  ?? .db ${op:02X}'; break
        mn,mode=OPS[op]; n=SIZE[mode]
        v=rb(p,pc+1) if n==2 else w(p,pc+1) if n==3 else 0
        t=(pc+2+(v^0x80)-0x80)&0xFFFF if mode=='rel' else v
        note=''; end=mn in('RTS','RTI','JMP')
        if (mn,mode)==('LDA','imm'): a_=v
        elif mn in('LDA','PLA','TXA','TYA'): a_=None
        txt=f'${t:04X}' if mode=='rel' else FMT[mode].format(v) if n>1 else FMT[mode]
        ins[k]=f'{pc:04X}  {" ".join("%02X"%rb(p,pc+i) for i in range(n)):9} {mn} {txt}'
        if mode=='rel' or mn=='JSR' or (mn=='JMP' and mode=='abs'):
            xref.setdefault((p if t<0xC000 else 0,t),set()).add('%02X:%04X'%(p if pc<0xC000 else 0,pc))
        if mn=='JSR' and v==0xCC98:
            q=pc+3; lo=0x10000; L=[]
            while q<lo:
                t2=w(p,q)
                if not 0x8000<=t2<0xFF00: break
                L.append(t2); 
                if t2>q: lo=min(lo,t2)
                q+=2
                if len(L)>80: break
            tabs[(p if pc<0xC000 else 0,pc+3)]=L
            todo+=[(p,x) for x in L]; break
        if mn=='JSR' and v in(0xDB11,0xDB07) and a_ is not None: p=a_&0x3e|0x20
        elif mode=='rel': todo.append((p,t))
        elif mn=='JSR' or (mn=='JMP' and mode=='abs'): todo.append((p,t))
        pc+=n
        if end: break
os.makedirs(sys.argv[1],exist_ok=True)
for p in sorted({k[0] for k in ins}):
    f=open(f'{sys.argv[1]}/{"pair%02X"%p if p else "fixed"}.txt','w'); last=None
    L=sorted([a for q,a in ins if q==p]+[a for q,a in tabs if q==p])
    for a in L:
        if last is not None and a!=last: f.write(f'---- gap {last:04X}-{a-1:04X}\n')
        x=xref.get((p,a))
        if x and any(1 for _ in x): f.write(f'  ; {a:04X} from {" ".join(sorted(x)[:12])}\n') if len(x)>1 or not all(abs(int(s[3:],16)-a)<130 for s in x) else None
        if (p,a) in tabs:
            T=tabs[(p,a)]; f.write(f'{a:04X}  .table '+' '.join('%02X:%04X'%(i,t) for i,t in enumerate(T))+'\n'); last=a+2*len(T)
        else:
            f.write(ins[(p,a)]+'\n'); s=ins[(p,a)][6:15].split(); last=a+(1 if '?' in s[0] else len(s))
    print(p and '%02X'%p, len(L))
