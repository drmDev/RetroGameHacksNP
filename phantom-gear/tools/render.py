import sys,struct
import os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pgrom import *
import numpy as np
from PIL import Image

def md_rgb(w):
    r=(w>>1)&7; g=(w>>5)&7; b=(w>>9)&7
    lv=[0,52,87,116,144,172,206,255]
    return (lv[r],lv[g],lv[b])

def tiles_array(vram):
    a=np.frombuffer(bytes(vram),dtype=np.uint8).reshape(2048,8,4)
    hi=a>>4; lo=a&15
    t=np.empty((2048,8,8),dtype=np.uint8); t[:,:,0::2]=hi; t[:,:,1::2]=lo
    return t

def render_layer(rom,grid,blk,tiles,pal_rgb,words=False):
    """returns (rgb HxWx3 uint8, mask HxW bool, prio HxW bool)"""
    h=len(grid); w=len(grid[0]) if grid else 0
    idx=np.zeros((h*16,w*16),dtype=np.uint8)   # palette index 0..63, 0 = transparent
    pri=np.zeros((h*16,w*16),dtype=bool)
    cache={}
    for y,row in enumerate(grid):
        for x,b in enumerate(row):
            if b is None: continue
            ws=struct.unpack('>4H',rom.d[blk+b*8:blk+b*8+8])
            for k,(dx,dy) in enumerate(((0,0),(8,0),(0,8),(8,8))):
                tw=ws[k]
                if tw==0: continue
                t=cache.get(tw)
                if t is None:
                    t=tiles[tw&0x7ff].copy()
                    if tw&0x800: t=t[:,::-1]
                    if tw&0x1000: t=t[::-1,:]
                    t=np.where(t>0,t+((tw>>13)&3)*16,0).astype(np.uint8)
                    cache[tw]=t
                Y=y*16+dy; X=x*16+dx
                sub=idx[Y:Y+8,X:X+8]
                m=t>0
                sub[m]=t[m]
                if tw&0x8000: pri[Y:Y+8,X:X+8]|=m
    lut=np.array([md_rgb(c) for c in pal_rgb],dtype=np.uint8)
    rgb=lut[idx]
    return rgb,idx>0,pri

def render_room(rom,st,r):
    v=build_vram(rom,st,r)
    tiles=tiles_array(v)
    W,H=r['w'],r['h']
    out={}
    gridA=decode_map(rom,r['maps'][0],H,W,r['word_maps'])
    out['A']=render_layer(rom,gridA,r['blk'][0],tiles,r['pal'])
    if r['maps'][2]:
        try:
            gridC=decode_map(rom,r['maps'][2],H,W,r['word_maps'])
            out['C']=render_layer(rom,gridC,r['blk'][2],tiles,r['pal'])
        except Exception as e:
            out['C_err']=str(e)
    return out
