#!/usr/bin/env python3
"""Nile canonical 31 Dec 2026 bank-art review. No rotation, mirror, or warp.
Geography remains authoritative; original blue strips are removed and sourced
river vectors are painted continuously. Source pack originals are retained in
Library; this review uses checksum-recorded, alpha-isolated renderer derivatives.
"""
from pathlib import Path
import json, math, hashlib
from collections import Counter
import numpy as np
from scipy.ndimage import distance_transform_edt
from scipy.spatial import cKDTree
from PIL import Image, ImageDraw, ImageFilter
from pyproj import Transformer
ROOT=Path(__file__).resolve().parents[1]
PACK=ROOT/'data/sprites/nile-canonical-2026-12-31'
OUT=ROOT/'reports/nile-canonical-2026-12-31'
PROJ='+proj=lcc +lat_1=30 +lat_2=31.5 +lat_0=30.7 +lon_0=31.1 +datum=WGS84 +units=m'
NATIVE_W=3500
T=Transformer.from_crs('EPSG:4326',PROJ,always_xy=True)
INV=Transformer.from_crs(PROJ,'EPSG:4326',always_xy=True)
X0,_=T.transform(29.5,31.8); X1,_=T.transform(35.2,31.8)
_,Y0=T.transform(29.5,25.3); _,Y1=T.transform((29.5+35.2)/2,31.8)
NATIVE_H=round(NATIVE_W*(Y1-Y0)/(X1-X0))
def ll_px(lon,lat,s=.6):
    x,y=T.transform(lon,lat)
    return np.array([(x-X0)/(X1-X0)*NATIVE_W*s,(Y1-y)/(Y1-Y0)*NATIVE_H*s])
def px_ll(x,y,s=.6):
    return INV.transform(X0+x/(NATIVE_W*s)*(X1-X0),Y1-y/(NATIVE_H*s)*(Y1-Y0))
def paths(s):
    g=json.loads((ROOT/'data/ne_10m_rivers_lake_centerlines.geojson').read_text())
    result={}
    for f in g['features']:
        name=f['properties'].get('name')
        if name not in ('Nile','Rosetta Branch','Damietta Branch'):continue
        cs=max(f['geometry']['coordinates'],key=lambda c:sum(25.1<pt[1]<32 for pt in c))
        # keep entire path, north to south
        if cs[0][1]<cs[-1][1]:cs=cs[::-1]
        p=np.array([ll_px(*pt[:2],s) for pt in cs])
        result[name]=p
    return result
def sample(p,step=1):
    d=np.r_[0,np.cumsum(np.linalg.norm(np.diff(p,axis=0),axis=1))]
    a=np.arange(0,d[-1]+step,step);a=np.minimum(a,d[-1])
    return np.c_[np.interp(a,d,p[:,0]),np.interp(a,d,p[:,1])]
def assets():
    m=json.loads((PACK/'manifest.json').read_text()); out={}
    for e in m['entries']:
        q=e['derived']; ap=PACK/q['art']; wp=PACK/q['water_mask']
        assert hashlib.sha256(ap.read_bytes()).hexdigest()==q['sha256']
        assert hashlib.sha256(wp.read_bytes()).hexdigest()==q['water_mask_sha256']
        im=Image.open(ap).convert('RGBA'); water=Image.open(wp).convert('L')
        out[e['sprite']]=(e,im,water)
    return out

def render(scale=.6,protect=False):
    W,H=round(NATIVE_W*scale),round(NATIVE_H*scale)
    P=paths(scale); mask=Image.new('L',(W,H)); md=ImageDraw.Draw(mask)
    # True Natural Earth mainstem and delta distributaries. Preserve projected
    # geometry; connect minor dataset junction gap only where demonstrated by river course.
    for n,p in P.items(): md.line([tuple(q) for q in p],fill=255,width=max(2,round(5.5*scale/.3)),joint='curve')
    # Damietta dataset endpoint is slightly north-west of main/ Rosetta junction;
    # OSM provides the real branch connection. Use exact nearest source OSM river
    # line to fill only junction zone, rather than inventing a straight watercourse.
    osm=ROOT/'reports/nile-delta-hydrography-review-2026-11-17/delta-osm-waterways.geojson'
    if osm.exists():
        for f in json.loads(osm.read_text())['features']:
            if f['properties'].get('waterway')!='river':continue
            cs=f['geometry']['coordinates']
            if f['geometry']['type']!='LineString':continue
            if not any(30.05<q[1]<30.27 and 30.9<q[0]<31.4 for q in cs):continue
            md.line([tuple(ll_px(*q[:2],scale)) for q in cs],fill=255,width=max(2,round(4.5*scale/.3)),joint='curve')
    river=np.asarray(mask)>0
    distance=distance_transform_edt(~river)
    # Use a smooth tapered floodplain-edge envelope, keeping agriculture tight
    # to both banks. Deliberately restrict Cairo/Giza, Thebes and desert margins.
    bankmax=np.full((H,1),round(32*scale/.3),dtype=float)
    for row in range(H):
        lat=px_ll(W*.35,row,scale)[1]
        if lat>30.2:bankmax[row]=round(30*scale/.3)
        elif lat>29.65:bankmax[row]=round(19*scale/.3)
        elif lat<26.5:bankmax[row]=round(25*scale/.3)
    allowed=(distance<bankmax)&~river
    art=assets()
    placements=[]
    layer=Image.new('RGBA',(W,H))
    # Terrain feather is not field painting: it prevents abrupt edges in the
    # artwork and is limited to the 3px bank edge which borders existing fields.
    samples={name:sample(p,1.2*scale/.3) for name,p in P.items()}
    phase=scale/.3
    used=Counter()
    # Semantic source choices for straight sections; keep named art in local vicinity.
    def straight(lat,side):
        if lat>30.30:return [4,2] if side=='west' else [5,1]
        if lat>29.83:return [8,6] if side=='west' else [7,1]
        if lat>29.16:return [9,6,2] if side=='west' else [1,3]
        if lat>27.65:return [11,9,2] if side=='west' else [10,12,1]
        if lat>26.35:return [13,11,2] if side=='west' else [3,1,12]
        return [15,13,2] if side=='west' else [14,3,1]
    def place(idx,center,base_length,side,route,station,lat,check_side=True):
        e,src,wm=art[idx]
        ratio=base_length*phase/max(src.size)
        sz=tuple(max(2,round(v*ratio)) for v in src.size)
        spr=src.resize(sz,Image.Resampling.LANCZOS)
        water=np.asarray(wm.resize(sz,Image.Resampling.BILINEAR))>115
        ys,xs=np.where(water)
        if len(xs)<10:return False
        # The source's actual blue-strip centroid anchors the sprite; fit only
        # translation, uniform scale, never rotation or mirror.
        cx,cy=np.median(xs),np.median(ys)
        stride=max(1,len(xs)//500)
        wx,wy=xs[::stride],ys[::stride]
        candidates=[]
        for dy in range(-round(12*phase),round(12*phase)+1,max(1,round(4*phase))):
            for dx in range(-round(12*phase),round(12*phase)+1,max(1,round(4*phase))):
                x=round(center[0]-cx+dx);y=round(center[1]-cy+dy)
                if x<0 or y<0 or x+sz[0]>W or y+sz[1]>H:continue
                score=float(np.mean(np.minimum(distance[y+wy,x+wx],25*phase)))+.03*(abs(dx)+abs(dy))
                candidates.append((score,x,y))
        if not candidates:return False
        score,x,y=min(candidates)
        rgba=np.asarray(spr).copy(); original=rgba[:,:,3].astype(float)
        sl=np.s_[y:y+sz[1],x:x+sz[0]]
        # Crop only outside the tight, mapped floodplain or over actual river.
        # A mild feather limits sprite seams; never paste white source margins.
        edge=np.clip((bankmax[y:y+sz[1]]-distance[sl])/(4*phase),0,1)
        permitted=allowed[sl].copy()
        if check_side:
            # True geographic west/east of local nearest centerline, not sprite filename alone.
            line=samples[route]
            yyi,xxi=np.indices((sz[1],sz[0]))
            _,ni=cKDTree(line).query(np.c_[xxi.ravel()+x,yyi.ravel()+y])
            nearest=line[ni].reshape(sz[1],sz[0],2)
            delta=xxi+x-nearest[:,:,0]
            permitted &= (delta<=1*phase) if side=='west' else (delta>=-1*phase)
        rgba[:,:,3]=(original*permitted*edge).astype('uint8')
        retained=float(rgba[:,:,3].sum()/max(1,original.sum()))
        if retained<.37 or score>12*phase:return False
        layer.alpha_composite(Image.fromarray(rgba),(x,y))
        used[idx]+=1
        placements.append({'sprite':idx,'source':e['name'],'side':side,'route':route,
            'station':station,'anchor_lonlat':[round(float(a),5) for a in px_ll(*center,scale)],
            'bounds_native_px':[round(v/scale) for v in (x,y,x+sz[0],y+sz[1])],
            'art_retention':round(retained,3),'water_fit_mean_px_at_30pct':round(score/phase,2),
            'river_land_overlap_px':int(np.count_nonzero((rgba[:,:,3]>20)&river[sl])),
            'rotation_degrees':0,'mirror':False,'uniform_scale':round(ratio,5)})
        return True
    # Along each full mapped waterway, use overlapping paired shore scenes. 
    # Stations are selected by arc length, not by invented straight segments.
    for route,line in samples.items():
        interval=round((38 if route=='Nile' else 42)/1.2)
        for i in range(18, len(line),interval):
            center=line[i]
            if not (40*phase<center[0]<W-40*phase and 95*phase<center[1]<H-27*phase):continue
            lon,lat=px_ll(*center,scale)
            if route!='Nile' and lat<30.18:continue
            ahead=line[max(0,i-18)]; behind=line[min(len(line)-1,i+18)]
            dx,dy=behind-ahead
            # directions from top to bottom; angle in screen space.
            angle=math.degrees(math.atan2(dx,max(1,abs(dy))))
            if abs(angle)>63:
                groups={'west':[25,27,29,19,23], 'east':[26,28,30,20,24]} 
            elif angle>35:groups={'west':[19,17], 'east':[20,18]}
            elif angle>15:groups={'west':[17,19], 'east':[18,20]}
            elif angle<-32:groups={'west':[23,21], 'east':[24,22]}
            elif angle<-14:groups={'west':[21,23], 'east':[22,24]}
            else:groups={'west':straight(lat,'west'),'east':straight(lat,'east')}
            for side in ['west','east']:
                choices=groups[side]
                # Prefer first named candidate but vary between repeats. First try
                # direction-matched scenes before fallback vertical paintings.
                if abs(angle)<15:choices=sorted(choices,key=lambda z:(used[z],choices.index(z)))
                fallback=straight(lat,side)
                for idx in dict.fromkeys(choices+fallback):
                    length=76 if idx<=16 else 72
                    if idx in (25,26):length=99
                    # At Cairo keep narrow bank and avoid the pyramid plateau.
                    if 29.65<lat<30.14:length*=.80
                    if place(idx,center,length,side,route,int(i),lat,idx<25):break
    # Deliberate high-priority bend art, anchored to actual river at the Qena
    # and Nag Hammadi turns. The reference pairs are mismatched, so use the
    # water-stripped land portions, not source blue bends; reject poor fits.
    for idx,(lon,lat,label,side) in {
       25:(32.49,26.12,'Qena reach','south'),26:(32.49,26.12,'Qena reach','north'),
       27:(32.69,26.17,'Qena elbow','outer'),28:(32.69,26.17,'Qena elbow','inner'),
       29:(32.24,26.05,'Nag Hammadi','outer'),30:(32.24,26.05,'Nag Hammadi','inner'),
       31:(31.19,30.17,'Delta apex','both')}.items():
        route='Nile'; line=samples[route]; goal=ll_px(lon,lat,scale);center=line[np.argmin(np.linalg.norm(line-goal,axis=1))]
        place(idx,center,86 if idx!=31 else 93,side,route,label,lat,False)
    # Preserve continuous sourced blue main stem, with subtle inner highlight.
    # This is a single geographically registered channel rather than many
    # incompatible sprite water edges.
    waterlayer=Image.new('RGBA',(W,H),(25,119,151,0))
    edge=np.asarray(mask.filter(ImageFilter.GaussianBlur(.45*phase)))
    waterlayer.putalpha(Image.fromarray(edge))
    layer.alpha_composite(waterlayer)
    inner=Image.new('L',(W,H)); di=ImageDraw.Draw(inner)
    for n,p in P.items():di.line([tuple(q) for q in p],fill=150,width=max(1,round(2*phase)),joint='curve')
    highlight=Image.new('RGBA',(W,H),(51,163,182,0));highlight.putalpha(inner);layer.alpha_composite(highlight)
    # QA recorded per sprite; never count rejected artwork as placed.
    report={'status':'canonical_sprite_map_scale_review_not_production_approved','source_batch':'31 Dec 2026 canonical',
            'source_count':len(art),'placed_instance_count':len(placements),'distinct_placed_sprites':sorted(used),
            'unplaced_sprites':[i for i in art if i not in used],
            'intentional_holds':{'16':'Aswan is outside the Egypt inset (to Thebes)'},
            'counts_by_sprite':dict(used),'river_source':'Natural Earth Nile, Rosetta Branch, Damietta Branch; mapped OSM junction',
            'sprite_water_policy':'source water isolated; real map geometry controls blue river continuity; no invented source shoreline joins',
            'land_over_river_pixels':sum(p['river_land_overlap_px'] for p in placements),
            'source_to_map_scale':scale,'native_inset_px':[NATIVE_W,NATIVE_H],
            'placement_records':placements}
    if not placements or report['land_over_river_pixels']!=0:raise AssertionError(report)
    return layer,report
def draw(c,reg,edition):
    """Stage2 hook; under towns, monuments and labels, after terrain ink."""
    if edition!='colour':return
    import cairo
    layer,report=render(.6)
    # Paint back at exact native coordinates, including full print bounds.
    assert abs(reg.w-NATIVE_W)<=1 and abs(reg.h-NATIVE_H)<=1,(reg.w,reg.h)
    a=np.asarray(layer).astype(np.float32);alpha=a[:,:,3:4]/255
    bgra=np.concatenate([a[:,:,[2,1,0]]*alpha,a[:,:,3:4]],axis=2).astype('uint8')
    data=bytearray(bgra.tobytes())
    surf=cairo.ImageSurface.create_for_data(data,cairo.FORMAT_ARGB32,layer.width,layer.height,layer.width*4)
    c.save();c.scale(reg.w/layer.width,reg.h/layer.height);c.set_source_surface(surf,0,0);c.get_source().set_filter(cairo.FILTER_BEST);c.paint();c.restore()
    OUT.mkdir(parents=True,exist_ok=True);(OUT/'placement-qa.json').write_text(json.dumps(report,indent=2)+'\n')
def preview(atlas):
    OUT.mkdir(parents=True,exist_ok=True)
    atlas=Image.open(atlas).convert('RGB'); s=atlas.width/10800
    rect=(round(190*s),round((13760-NATIVE_H)*s),round((190+NATIVE_W)*s),round(13760*s))
    before=atlas.crop(rect)
    layer,report=render(.6)
    # The repository atlas already has rasterized labels, so protect a few
    # existing city/monument regions for local overlay review. Actual stage2
    # renders all labels and city sprites above the new Nile layer.
    protected=[(120,88,228,139),(210,150,310,183),(280,120,390,171),
       (290,175,460,215),(220,218,480,240),(301,268,462,300),
       (271,357,511,406),(155,385,315,419),(20,27,520,55)]
    alpha=np.asarray(layer.getchannel('A')).copy()
    k=layer.width/1050
    for a,b,c,d in protected:alpha[round(b*k):round(d*k),round(a*k):round(c*k)]=0
    layer.putalpha(Image.fromarray(alpha))
    after=before.convert('RGBA');after.alpha_composite(layer.resize(before.size,Image.Resampling.LANCZOS))
    full=atlas.copy();full.paste(after.convert('RGB'),rect[:2]);full.save(OUT/'outremer-print-canvas-nile-review.jpg',quality=91,subsampling=0)
    big=before.resize(layer.size,Image.Resampling.LANCZOS).convert('RGBA');big.alpha_composite(layer)
    big.convert('RGB').crop((0,0,round(760*k),big.height)).save(OUT/'egypt-nile-new-banks-detail.jpg',quality=94,subsampling=0)
    compare=Image.new('RGB',(before.width*2,before.height));compare.paste(before,(0,0));compare.paste(after.convert('RGB'),(before.width,0));compare.save(OUT/'egypt-nile-before-after.jpg',quality=92,subsampling=0)
    report['local_preview']='Georeferenced overlay on unchanged November atlas; existing title and principal labels protected. Full layer is rendered under labels in stage2.'
    (OUT/'placement-qa.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({k:v for k,v in report.items() if k!='placement_records'},indent=2))
if __name__=='__main__':
    import sys
    preview(sys.argv[1] if len(sys.argv)>1 else ROOT/'reports/rebuild-2026-11-12/outremer-current-composite.jpg')
