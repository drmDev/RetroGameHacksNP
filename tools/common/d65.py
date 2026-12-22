"""Minimal 65816 disassembler with REP/SEP flag tracking. LoROM.
usage: python d65.py rom ADDR(hex snes) count [m x]   (m/x: 1=8bit,0=16bit)
Importable: T (opcode -> (name, mode)), SZ (operand bytes per mode), FMT."""
import sys
ROM = b''  # set by __main__ (or by an importer that uses dis())
def off(a): return ((a >> 16) & 0x7f) * 0x8000 + (a & 0x7fff)

# mode codes: imp, immM, immX, imm8, dp, dpx, dpy, idp, idx, idy, idl, idly, sr, sry,
# abs, absx, absy, abl, ablx, ind, iax, ial, rel, rell, bm
T = {}
def op(code, name, mode): T[code] = (name, mode)
groups = {
 'ORA':[0x01,0x03,0x05,0x07,0x09,0x0D,0x0F,0x11,0x12,0x13,0x15,0x17,0x19,0x1D,0x1F],
 'AND':[0x21,0x23,0x25,0x27,0x29,0x2D,0x2F,0x31,0x32,0x33,0x35,0x37,0x39,0x3D,0x3F],
 'EOR':[0x41,0x43,0x45,0x47,0x49,0x4D,0x4F,0x51,0x52,0x53,0x55,0x57,0x59,0x5D,0x5F],
 'ADC':[0x61,0x63,0x65,0x67,0x69,0x6D,0x6F,0x71,0x72,0x73,0x75,0x77,0x79,0x7D,0x7F],
 'STA':[0x81,0x83,0x85,0x87,None,0x8D,0x8F,0x91,0x92,0x93,0x95,0x97,0x99,0x9D,0x9F],
 'LDA':[0xA1,0xA3,0xA5,0xA7,0xA9,0xAD,0xAF,0xB1,0xB2,0xB3,0xB5,0xB7,0xB9,0xBD,0xBF],
 'CMP':[0xC1,0xC3,0xC5,0xC7,0xC9,0xCD,0xCF,0xD1,0xD2,0xD3,0xD5,0xD7,0xD9,0xDD,0xDF],
 'SBC':[0xE1,0xE3,0xE5,0xE7,0xE9,0xED,0xEF,0xF1,0xF2,0xF3,0xF5,0xF7,0xF9,0xFD,0xFF],
}
gm = ['idx','sr','dp','idl','immM','abs','abl','idy','idp','sry','dpx','idly','absy','absx','ablx']
for n, cs in groups.items():
    for c, m in zip(cs, gm):
        if c is not None: op(c, n, m)
for c,n,m in [
 (0x00,'BRK','imm8'),(0x02,'COP','imm8'),(0x04,'TSB','dp'),(0x06,'ASL','dp'),(0x08,'PHP','imp'),(0x0A,'ASL','imp'),(0x0B,'PHD','imp'),
 (0x0C,'TSB','abs'),(0x0E,'ASL','abs'),(0x10,'BPL','rel'),(0x14,'TRB','dp'),(0x16,'ASL','dpx'),(0x18,'CLC','imp'),(0x1A,'INC','imp'),
 (0x1B,'TCS','imp'),(0x1C,'TRB','abs'),(0x1E,'ASL','absx'),(0x20,'JSR','abs'),(0x22,'JSL','abl'),(0x24,'BIT','dp'),(0x26,'ROL','dp'),
 (0x28,'PLP','imp'),(0x2A,'ROL','imp'),(0x2B,'PLD','imp'),(0x2C,'BIT','abs'),(0x2E,'ROL','abs'),(0x30,'BMI','rel'),(0x34,'BIT','dpx'),
 (0x36,'ROL','dpx'),(0x38,'SEC','imp'),(0x3A,'DEC','imp'),(0x3B,'TSC','imp'),(0x3C,'BIT','absx'),(0x3E,'ROL','absx'),(0x40,'RTI','imp'),
 (0x42,'WDM','imm8'),(0x44,'MVP','bm'),(0x46,'LSR','dp'),(0x48,'PHA','imp'),(0x4A,'LSR','imp'),(0x4B,'PHK','imp'),(0x4C,'JMP','abs'),
 (0x4E,'LSR','abs'),(0x50,'BVC','rel'),(0x54,'MVN','bm'),(0x56,'LSR','dpx'),(0x58,'CLI','imp'),(0x5A,'PHY','imp'),(0x5B,'TCD','imp'),
 (0x5C,'JML','abl'),(0x5E,'LSR','absx'),(0x60,'RTS','imp'),(0x62,'PER','rell'),(0x64,'STZ','dp'),(0x66,'ROR','dp'),(0x68,'PLA','imp'),
 (0x6A,'ROR','imp'),(0x6B,'RTL','imp'),(0x6C,'JMP','ind'),(0x6E,'ROR','abs'),(0x70,'BVS','rel'),(0x74,'STZ','dpx'),(0x76,'ROR','dpx'),
 (0x78,'SEI','imp'),(0x7A,'PLY','imp'),(0x7B,'TDC','imp'),(0x7C,'JMP','iax'),(0x7E,'ROR','absx'),(0x80,'BRA','rel'),(0x82,'BRL','rell'),
 (0x84,'STY','dp'),(0x86,'STX','dp'),(0x88,'DEY','imp'),(0x89,'BIT','immM'),(0x8A,'TXA','imp'),(0x8B,'PHB','imp'),(0x8C,'STY','abs'),
 (0x8E,'STX','abs'),(0x90,'BCC','rel'),(0x94,'STY','dpx'),(0x96,'STX','dpy'),(0x98,'TYA','imp'),(0x9A,'TXS','imp'),(0x9B,'TXY','imp'),
 (0x9C,'STZ','abs'),(0x9E,'STZ','absx'),(0xA0,'LDY','immX'),(0xA2,'LDX','immX'),(0xA4,'LDY','dp'),(0xA6,'LDX','dp'),(0xA8,'TAY','imp'),
 (0xAA,'TAX','imp'),(0xAB,'PLB','imp'),(0xAC,'LDY','abs'),(0xAE,'LDX','abs'),(0xB0,'BCS','rel'),(0xB4,'LDY','dpx'),(0xB6,'LDX','dpy'),
 (0xB8,'CLV','imp'),(0xBA,'TSX','imp'),(0xBB,'TYX','imp'),(0xBC,'LDY','absx'),(0xBE,'LDX','absy'),(0xC0,'CPY','immX'),(0xC2,'REP','imm8'),
 (0xC4,'CPY','dp'),(0xC6,'DEC','dp'),(0xC8,'INY','imp'),(0xCA,'DEX','imp'),(0xCB,'WAI','imp'),(0xCC,'CPY','abs'),(0xCE,'DEC','abs'),
 (0xD0,'BNE','rel'),(0xD4,'PEI','dp'),(0xD6,'DEC','dpx'),(0xD8,'CLD','imp'),(0xDA,'PHX','imp'),(0xDB,'STP','imp'),(0xDC,'JML','ial'),
 (0xDE,'DEC','absx'),(0xE0,'CPX','immX'),(0xE2,'SEP','imm8'),(0xE4,'CPX','dp'),(0xE6,'INC','dp'),(0xE8,'INX','imp'),(0xEA,'NOP','imp'),
 (0xEB,'XBA','imp'),(0xEC,'CPX','abs'),(0xEE,'INC','abs'),(0xF0,'BEQ','rel'),(0xF4,'PEA','abs'),(0xF6,'INC','dpx'),(0xF8,'SED','imp'),
 (0xFA,'PLX','imp'),(0xFB,'XCE','imp'),(0xFC,'JSR','iax'),(0xFE,'INC','absx')]:
    op(c, n, m)
FMT = {'imp':'','immM':'#${}','immX':'#${}','imm8':'#${}','dp':'${}','dpx':'${},X','dpy':'${},Y','idp':'(${})','idx':'(${},X)',
       'idy':'(${}),Y','idl':'[${}]','idly':'[${}],Y','sr':'${},S','sry':'(${},S),Y','abs':'${}','absx':'${},X','absy':'${},Y',
       'abl':'${}','ablx':'${},X','ind':'(${})','iax':'(${},X)','ial':'[${}]','rel':'${}','rell':'${}','bm':'${}'}
SZ = {'imp':0,'imm8':1,'dp':1,'dpx':1,'dpy':1,'idp':1,'idx':1,'idy':1,'idl':1,'idly':1,'sr':1,'sry':1,'rel':1,
      'abs':2,'absx':2,'absy':2,'ind':2,'iax':2,'ial':2,'rell':2,'bm':2,'abl':3,'ablx':3}

def dis(addr, count, m=1, x=1, out=print):
    for _ in range(count):
        o = off(addr); b = ROM[o]
        name, mode = T[b]
        if mode == 'immM': n = 1 if m else 2
        elif mode == 'immX': n = 1 if x else 2
        else: n = SZ[mode]
        ops = ROM[o+1:o+1+n]
        val = int.from_bytes(ops, 'little') if n else 0
        if mode == 'rel':
            s = val - 256 if val > 127 else val
            arg = '%04X' % ((addr + 2 + s) & 0xffff)
        elif mode == 'rell':
            s = val - 65536 if val > 32767 else val
            arg = '%04X' % ((addr + 3 + s) & 0xffff)
        else:
            arg = ('%0' + str(n*2) + 'X') % val if n else ''
        txt = name + (' ' + FMT[mode].format(arg) if FMT[mode] else '')
        out('%06X  %-12s %-18s m%d x%d' % (addr, ROM[o:o+1+n].hex(' '), txt, m, x))
        if name == 'REP':
            if val & 0x20: m = 0
            if val & 0x10: x = 0
        if name == 'SEP':
            if val & 0x20: m = 1
            if val & 0x10: x = 1
        addr = (addr & 0xff0000) | ((addr + 1 + n) & 0xffff)

if __name__ == '__main__':
    ROM = open(sys.argv[1], 'rb').read()
    a = int(sys.argv[2], 16); c = int(sys.argv[3])
    m = int(sys.argv[4]) if len(sys.argv) > 4 else 1
    x = int(sys.argv[5]) if len(sys.argv) > 5 else 1
    dis(a, c, m, x)
