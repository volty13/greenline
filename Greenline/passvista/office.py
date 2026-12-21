"""An empty return corridor behind the IT room, built around an open left turn."""
import numpy as np
from passvista.interior import Room,rect,Z,SLATE

FLOOR=-18.
TOP=115.
DEPTH=183.
WIDTH=154.
# Local finishes for the cool IT hall. Leave the sunlit plant and supply
# windows on the shared, warmer interior palette.
WHITE=(219,224,235)
PEARL=(198,207,222)
LAMP=(239,246,255)


def plaster(g,p):
    x,y,z=np.moveaxis(p,-1,0)
    # Continuous across adjacent faces and over the radiused return.
    k=x+.71*y
    roll=.003*np.sin(.9*k+.1*z+.3*np.sin(k))+.004*np.cos(.17*k+.16*z+.5*np.cos(z*.54))
    return (.7*g+.30)*(1.+roll[...,None])


def ash(g,p):
    x,y,z=np.moveaxis(p,-1,0)
    # Straight pale ash with occasional wider growth rings.
    grain=x+.13*np.sin(x*.48+z*.088)+.13*np.sin(x*.18+z*.046)
    rays=np.sin(5.2*grain)+np.sin(2.12*grain+.5*np.cos(z*.11))
    rings=np.sin(.89*grain+.85*np.sin(grain*.48))
    return (.78*g+.22)*(1.+.014*rays+.021*rings)[...,None]


def lining(g,p):
    # The return is lit by the ceiling diffusers, with a little green bounce
    # directly beneath the fascia. The vertical joint lands on a floor joint.
    x,y,z=np.moveaxis(p,-1,0)
    lip=np.exp(-np.maximum(0.,79.-z)/6.)*(z<79.)
    light=plaster(g,p)+lip[...,None]*np.array([.021,.030,.002])
    gap=np.minimum(abs(z-46.),abs(x-34.))
    return light*(1.-.11*np.exp(-(gap/.41)**2))[...,None]


def floor(g,p):
    x,y,z=np.moveaxis(p,-1,0)
    grout=np.minimum(abs((x+44)%52-26),abs((y+9)%52-26))
    return (.73*g+.27)*(.91-.13*np.exp(-(grout/.43)**2))[...,None]


def service_door(r):
    # The leaf sits well inside the opening. The upper track is concealed by
    # the plaster header and there is a narrow return at each side of the jamb.
    x=-108.
    y=166.
    z=FLOOR
    r.box((-WIDTH,y,z),(x-26.,y+7.,TOP),WHITE,pitch=.84,detail=plaster)
    r.box((x+26.,y,z),(WIDTH,y+7.,TOP),WHITE,pitch=.84,detail=plaster)
    r.box((x-26.,y,z+96.),(x+26.,y+7.,TOP),WHITE,pitch=.92,detail=plaster)
    r.box((x-26,y+4.4,z),(x+26.,DEPTH,z+96.),SLATE)
    # Front-only grain keeps the wood resolution on the visible surface.
    r.quad(rect((x-24.65,y+4.,z+.77),(x+24.65,y+4.,z+.77),
                (x+24.65,y+4.,z+94.55),(x-24.65,y+4.,z+94.55)),
           (210,181,146),(0.,-1.,0.),detail=ash,pitch=4.2)
    r.box((x+18.,y+3.46,z+32.),(x+20.4,y+4.05,z+49.),(91,88,77))
    r.box((x+18.55,y+3.38,z+33.),(x+19.65,y+3.52,z+48.),(73,67,61))
    for a,b in ((-WIDTH,x-26.),(x+26.,WIDTH)):
        r.box((a,y-.65,z),(b,y+.2,z+3.8),(143,155,153),pitch=.56)


def corner(r):
    # The front of the projecting wall stops short of the end wall, leaving a
    # broad, walkable return behind. A milled cove follows the entire radius.
    def path(d):
        t=np.linspace(-np.pi,-np.pi*.5,12)
        x=-19.+(11.+d)*np.cos(t)
        y=93.+(11.+d)*np.sin(t)
        return [(-30.-d,112.),*zip(x,y),(WIDTH,82.-d)]
    def fascia(g,p):
        edge=np.exp(-((p[:,:,2:3]-96.)/4.5)**2)
        return .72+.18*g+edge*np.array([.32,.23,1.1])
    for offset,low,high,c,detail,emit,pitch in (
          (0.,FLOOR,TOP,WHITE,lining,.03,2.8),
          (.58,FLOOR,FLOOR+4.,(133,146,156),None,.16,.95),
          (.56,79.,96.3,(164,202,25),fascia,.48,1.4),
          (.67,96.,97.,LAMP,None,1.,1.)):
        edge=path(offset)
        for a,b in zip(edge,edge[1:]):
            n=np.array([b[1]-a[1],a[0]-b[0],0.])
            r.quad(rect((*a,low),(*b,low),(*b,high),(*a,high)),
                   c,n/np.linalg.norm(n),detail=detail,emit=emit,pitch=pitch)
    r.quad(rect((-30.,112.,FLOOR),(WIDTH,112.,FLOOR),(WIDTH,112.,TOP),(-30.,112.,TOP)),
           WHITE,(0.,1.,0.))


def passage(r):
    # Neutral floor, ceiling and side returns close the view at grazing angles.
    for z,col,n,detail in ((FLOOR,PEARL,Z,floor),(TOP,WHITE,-Z,plaster)):
        r.quad(rect((-WIDTH,6.,z),(WIDTH,6.,z),(WIDTH,DEPTH,z),(-WIDTH,DEPTH,z)),
               col,n,detail=detail,pitch=1.42 if z==FLOOR else .92,emit=.15)
    for s in (-1,1):
        a=s*WIDTH
        r.quad(rect((a,6.,FLOOR),(a,DEPTH,FLOOR),(a,DEPTH,TOP),(a,6.,TOP)),
               WHITE,(-s,0.,0.),detail=plaster,pitch=1.)
        x=s*(WIDTH-.4)
        r.box((x-.48,6.,FLOOR),(x+.48,DEPTH,FLOOR+4.),(145,156,154),pitch=.48)
    for a,b,lo,hi in ((-WIDTH,-53.2,FLOOR,TOP),(53.2,WIDTH,FLOOR,TOP),
                      (-53.2,53.2,FLOOR,2.7),(-53.2,53.2,101.3,TOP)):
        r.quad(rect((a,6.1,lo),(b,6.1,lo),(b,6.1,hi),(a,6.1,hi)),
               PEARL,(0.,1.,0.),pitch=.77)
    # Flush, broad diffusers turn with the corridor.
    for x,y,w,d in ((-8.,53.,92.,8.),(-88.,111.,9.,38.)):
        r.box((x-w-1.,y-d-1.,TOP-1.6),(x+w+1.,y+d+1.,TOP-.25),(180,191,187))
        r.box((x-w,y-d,TOP-1.8),(x+w,y+d,TOP-1.),LAMP,emit=1.)
    r.cool.extend([[-8.,53.,111.,89.,0.,0.,.80,120.],[-88.,111.,111.,0.,37.,0.,.67,114.],
                   [31.,149.,96.,66.,0.,0.,.55,84.]])
    r.warm.append([14.,20.,95.,56.,0.,0.,.09,108.])


def office(m):
    r=Room(m,'pv_office')
    passage(r)
    service_door(r)
    corner(r)
    r.finish()
