import sys,capstone
d=open(sys.argv[1],'rb').read()
a=int(sys.argv[2],16); n=int(sys.argv[3],16)
md=capstone.Cs(capstone.CS_ARCH_M68K,capstone.CS_MODE_BIG_ENDIAN|capstone.CS_MODE_M68K_000)
md.skipdata=True
for i in md.disasm(d[a:a+n],a): print(f'{i.address:06x}: {i.mnemonic:8s} {i.op_str}')
