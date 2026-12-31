import json,hashlib
from pathlib import Path
from PIL import Image
import numpy as np
from scipy import ndimage as ndi
import sys
src=Path(sys.argv[1]) if len(sys.argv)>1 else Path('inputs/sprites')
out=Path(__file__).resolve().parents[1]/'data/sprites/nile-canonical-2026-12-31'
(out/'renderer').mkdir(parents=True,exist_ok=True)
manifest=json.loads((src/'manifest.json').read_text())
for e in manifest['entries']:
 p=src/e['name']; assert hashlib.sha256(p.read_bytes()).hexdigest()==e['sha256']
 im=Image.open(p).convert('RGB')
 # Native print scale 3500 inset: these sources exceed their proposed painted
 # footprints. Retain 720px along longest edge, at least 1:1 print sampling.
 im.thumbnail((720,720),Image.Resampling.LANCZOS)
 x=np.asarray(im).astype(np.int16);r,g,b=x.transpose(2,0,1)
 # Flood only edge-connected light neutral backgrounds; never remove interior pale masonry.
 pale=(np.min(x,2)>216)&((np.max(x,2)-np.min(x,2))<29)
 seed=np.zeros_like(pale);seed[0]=pale[0];seed[-1]=pale[-1];seed[:,0]=pale[:,0];seed[:,-1]=pale[:,-1]
 bg=ndi.binary_propagation(seed,mask=pale)
 # Include near-white antialiased fringe adjacent to background.
 soft=(np.min(x,2)>188)&((np.max(x,2)-np.min(x,2))<39)
 bg=ndi.binary_propagation(bg,mask=soft)
 opaque=~bg
 # Water: blue/teal pixels with strong red deficit. Keep only waterway
 # components; remove water from source art, because mapped channel is authoritative.
 water=(b>r+18)&(g>r+18)&(b>g-24)&(r<135)&opaque
 lab,n=ndi.label(water)
 sizes=np.bincount(lab.ravel()); sizes[0]=0
 large=np.flatnonzero(sizes>=max(15,sizes.max()*.035))
 water=np.isin(lab,large)
 water=ndi.binary_fill_holes(ndi.binary_closing(water,iterations=1))
 rgba=np.dstack([x.astype('uint8'),255*(opaque&~water).astype('uint8')])
 # Save RGBA plus blue-channel reference mask in separate small monochrome plane.
 base=p.stem; dst=out/'renderer'/f'{base}.webp'; Image.fromarray(rgba).save(dst,quality=92,method=5)
 m=out/'renderer'/f'{base}.water.png';Image.fromarray(water.astype('uint8')*255).save(m,optimize=True)
 e['derived']={'art':str(dst.relative_to(out)),'water_mask':str(m.relative_to(out)),'pixel_size':list(im.size),'sha256':hashlib.sha256(dst.read_bytes()).hexdigest(),'water_mask_sha256':hashlib.sha256(m.read_bytes()).hexdigest(),'background_removed_px':int(bg.sum()),'mapped_water_removed_px':int(water.sum())}
 print(e['sprite'],im.size,round(water.mean(),2),round(bg.mean(),2),dst.stat().st_size)
(out/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
