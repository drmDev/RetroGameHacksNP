"""Linear disassembly: python tools/tmnt2/dis.py <bank 0-31> <addr hex> <count> [rom]. Banks 30/31 = $C000/$E000."""
import os,sys
R=os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','..')
sys.path.insert(0,os.path.join(R,'tools','common'))
from d6502 import disasm
rom=open(sys.argv[4] if len(sys.argv)>4 else os.path.join(R,'games', 'nes', 'tmnt-2-nes','Teenage Mutant Ninja Turtles II - The Arcade Game (USA).nes'),'rb').read()[16:]
b=int(sys.argv[1]);a=int(sys.argv[2],16)
for pc,by,t in disasm(rom[b*8192:(b+1)*8192],a&0xE000,a,int(sys.argv[3])): print(f'{pc:04X}  {by.hex(" ").upper():9} {t}')
