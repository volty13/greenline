"""Read the actual packed freight meshes and the paint beneath their locks."""
import struct
import numpy as np
from occlusion.fittings import u
from validation.assets import require

def charts(mdl,vvd):
    raw=np.frombuffer(vvd,'<f4',12*u(vvd,16),u(vvd,56)).reshape(-1,12)
    body=u(mdl,236)
    part=body+u(mdl,body+12)
    first=part+u(mdl,part+76)
    for slot in range(u(mdl,part+72)):
        at=first+116*slot
        start=u(mdl,at+12)
        tex=u(mdl,208)+64*u(mdl,at)
        key=tex+u(mdl,tex)
        name=mdl[key:mdl.index(0,key)].decode('ascii')
        verts=raw[start:start+u(mdl,at+8)]
        yield name,verts[:,[4,5,6,10,11]].T

def paint(zipfile,name,w,h):
    raw=zipfile.read('materials/models/greenline/'+name+'.vtf')
    require(struct.unpack_from('<HH',raw,16)==(w,h),'Bad freight paint dimensions')
    return np.frombuffer(raw,'u1')[-w*h*3:].reshape(h,w,3)

def check_roof(ends,car):
    """Keep the entire deck and its texture gutters free of green paint."""
    deck=ends[:352].astype(int)
    r,g,b=deck.transpose(2,0,1)
    # Interpolation between cool shade and warm sun can lift green by
    # four levels. Both the lime and dark green stripes exceed that range.
    require(np.max(g-np.maximum(r,b))<=6,f'Green marking on roof {car}')
    require(np.ptp(deck[176,16:1008,1])>25,f'Missing metal seam relief on roof {car}')

def check(zipfile,stats):
    joints={}
    for car in [732,1309,1306,518,1305,979]:
        name=f'mc_{car}'
        base='models/greenline/'+name
        mdl=zipfile.read(base+'.mdl')
        vvd=zipfile.read(base+'.vvd')
        pieces=dict(charts(mdl,vvd))
        require(set(pieces)=={name+'_skin',name+'_cap','mc_enamel'},f'Unpainted freight {car}')
        # A reader facing either stack sees increasing U to the right,
        # regardless of the half-turn of the entire car on the far side.
        x,y,z,a,b=pieces[name+'_skin']
        side=np.sign(y)
        require(np.min(np.abs(y))>64.5 and np.ptp(side)==2,'Missing side panel')
        expected=.5-side*x*2016/(467.1*2048)
        row=(16+(y>0)*512+(144-z)*480/139)/1024
        require(np.max(np.abs(expected-a))<.000003 and np.max(np.abs(row-b))<.000003,
                f'Side paint alignment {car}')
        x,y,z,a,b=pieces[name+'_cap']
        door=z<144.
        require(np.ptp(x[~door])>466 and np.max(x[door])>233.,'Missing roof or outer lock')
        expected=np.where(door,(16+(x<0)*512+(np.sign(x)*y+60.)*4)/1024,
                          .5+x*992/(467.1*1024))
        row=np.where(door,(368+(142.65-z)*624/135.85)/1024,(16+(65.-y)*320/130)/1024)
        require(np.max(np.abs(expected-a))<.000003 and np.max(np.abs(row-b))<.000003,
                f'Door paint alignment {car}')
        skin=paint(zipfile,name+'_skin',2048,1024)
        ends=paint(zipfile,name+'_cap',1024,1024)
        check_roof(ends,car)
        require(np.mean(ends[414:904,288:448,1])>126,'Door missing its lime finish')
        for side in (-1,1):
            t=16 if side<0 else 528
            strip=skin[t:t+480,16:2032]
            lime=(strip[...,1].astype(int)>strip[...,2].astype(int)+53)
            require(.12<lime.mean()<.46,'Wrong area of green cargo wrap')
            if side<0 and car in (732,1309):
                # Both point huts cover the first 145.55 units of this
                # face. Check that the *painted* text clears the wall.
                area=strip[163:287].astype(int)
                ink=(area[...,1]<109)&(area[...,0]<64)&(area[...,2]>area[...,0]+15)
                glyphs=np.flatnonzero(ink.sum(0)>5)
                extent=(glyphs[[0,-1]]+.5)/2016*467.1-233.55
                require(-76.<extent[0]<-40. and 40.<extent[1]<76.,
                        f'Hut conceals outer wordmark on {car}')
            if car in (732,1309,1306,518):
                # Convert the edge of the large lime field back to the
                # shared world X axis at the break between the two cars.
                upper=car in (732,1309)
                scan=lime[-1 if upper else 0,::-side]
                edge=np.flatnonzero(scan)[0]
                joints[car,side]=(edge+.5)/2016*467.1-233.55+(264. if upper else 280.)
    error=max(abs(joints[a,side]-joints[b,side])
              for a,b in [(732,1306),(1309,518)] for side in (-1,1))
    require(error<.27,f'Freight stack paint drift {error} units')
    stats.append(f'Six cargo shells, 12 sides, roof and door UVs checked. Max diagonal offset {error:.2f} units')
