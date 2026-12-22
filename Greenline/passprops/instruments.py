"""Small, in-plane instrument clusters for the two passage desk orientations."""
import math
import numpy as np
import booth
from textiles import write_model_texture
from passages import bamboo, screens


def materials():
    write_model_texture('pc_scope_0',bamboo.desk('pc_scope_0'),clamp=True,plus=screens.GAIN)
    write_model_texture('pc_scope_2',bamboo.desk('pc_scope_2'),clamp=True,plus=screens.GAIN)
    write_model_texture('pc_chart',screens.cabinet(),clamp=True,plus=screens.GAIN)
    write_model_texture('pc_water',bamboo.desk('pc_water'),clamp=True,plus=screens.GAIN)
    write_model_texture('pc_level',bamboo.fluid_level(),clamp=True,plus=screens.GAIN)


def service():
    # Match the metered panel on Last down to its original silver sill.
    # A single front plane replaces fourteen raised bars and two labels.
    from fittings import panel,block,smd
    m=panel(False)
    m.name='pc_service_glass'
    block(m,2.58,3.13,-16.8,16.8,72.,89.,151)
    block(m,3.05,3.24,-16.,16.,72.75,88.25,59)
    p=[[(3.29,y,z) for y in (-15.96,15.96)] for z in (88.21,72.79)]
    m.grid('pc_chart',smd(p),[[(0.,0.),(1.,0.)],[(0.,1.),(1.,1.)]],reverse=True)
    return m


def console(style):
    # The EXIT wall is 35 units behind the pivot, the IT wall just 34.
    # Preserve the keyboard, chair and solid base positions on both teams.
    m=booth.console(style,False,rear_inset=2.25)
    m.name='pc_instrument_'+str(style)
    old=len(m.tri)
    m.tri=[tri for tri in m.tri if not tri.startswith(booth.GLASS+'\n')]
    assert old-len(m.tri)==2
    # Work in real distances along the sloped face. The positive u axis
    # points right for a player standing at the keyboard in either room.
    tilt=.298
    length=math.hypot(1.,tilt)
    def position(u,v,d):
        return [-u,11.98-tilt*(55.3-42.)+(d-tilt*v)/length,55.3+(v+tilt*d)/length]
    def plate(x,y,w,h,r,profile,col):
        rings=[]
        for inset,depth,_ in profile:
            pts,_=booth.rounded(x-w*.5+inset,x+w*.5-inset,y-h*.5+inset,y+h*.5-inset,max(.05,r-inset))
            rings.append(np.array([position(u,v,depth) for u,v in pts]))
        booth.skin(m,rings,[[g] for _,_,g in profile],col,loop=True)
        ring=rings[-1]
        c=ring[:-1].mean(0)
        booth.skin(m,[ring,c+(ring-c)*.0001],profile[-1][2],col,loop=True)
    # Ceramic insert, one inset LCD and a thin folded bezel.
    plate(0,0,73.6,22.72,1.3,[(0,.08,.51),(.24,.30,.86),(.55,.35,.98)],booth.SILVER)
    plate(-18.05,0,34.4,18.05,1.03,[(0,.36,.46),(.25,.68,.94),(.58,.93,.87)],booth.SLATE)
    p=[[position(u,v,.978) for u in (-34.05,-2.05)] for v in (8.,-8.)]
    m.grid('pc_scope_'+str(style),booth.smd(p),[[(0.,0.),(1.,0.)],[(0.,1.),(1.,1.)]])
    # Actual raised switches, grey wells, translucent status keys and
    # two short faders with caps at different heights on the two desks.
    for j in range(3):
        for i in range(4):
            x=3.0+4.37*i
            y=5.1-5.0*j
            plate(x,y,3.8,4.0,.6,[(0,.37,.45),(.16,.55,.81)],booth.SLATE)
            col=booth.WHITE
            if (i,j) in ((0,0),(1,0),(0,1+style//2)):col=booth.CITRUS
            if (i,j)==(3,2):col=booth.HONEY
            plate(x,y,2.95,3.23,.46,[(0,.54,.56),(.17,1.35,.8),(.35,1.5,.99)],col)
    for i,x in enumerate((21.,25.7)):
        plate(x,0,1.2,15.2,.43,[(0,.37,.58),(.12,.49,.79)],booth.SLATE)
        y=(3.9 if i else -2.0)*(-1 if style==2 else 1)
        plate(x,y,3.67,2.65,.42,[(0,.47,.54),(.14,1.61,.71),(.31,1.79,.96)],booth.WHITE)
    for y in (-4.2,4.2):
        plate(32.,y,5.6,5.6,2.72,[(0,.36,.32),(.19,.62,.48),(.47,1.0,.87)],booth.SLATE)
        plate(32.,y,4.2,4.2,2.08,[(0,.96,.53),(.12,2.6,.81),(.35,2.82,.98)],booth.WHITE)
        plate(32.,y+.84,.42,1.09,.1,[(0,2.84,.96),(.04,2.875,.96)],booth.SLATE)
    return m
