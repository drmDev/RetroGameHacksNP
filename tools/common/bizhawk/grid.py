import sys
from PIL import Image
pre=sys.argv[1]; n=int(sys.argv[2])
ims=[Image.open(f'{pre}{i}.png') for i in range(1,n+1)]
W,H=ims[0].size; g=Image.new('RGB',(W*4,H*((n+3)//4)))
for i,im in enumerate(ims): g.paste(im,((i%4)*W,(i//4)*H))
g.save(f'grid_{pre}.png')
