"""Bamboo Glass world chart for the inclined displays in the main spawns."""
from math import sqrt
from PIL import Image
from passages.bamboo import Panel, ramp, shoot


def diagram():
    """Spawn retains a north-up world chart, with a matching pair of etched stems."""
    from passages.inlays import coastlines
    p = Panel(2048,1024,247.44/155.22)
    p.field((203,208,198),(216,220,211))
    p.c += p.at(.33,.31,.52,.52)[...,None]*14
    shoot(p,.031,1.02,1.132,.063,1,.95,(120,153,36),.29,blur=.001)
    shoot(p,.942,1.02,1.29,-.056,-1,1.03,(120,153,36),.22,blur=.0015)
    p.paint((233,236,215),.39*p.at(.5,.46,.39,.39))

    def project(lon,lat):
        q = (lat+62)/147
        return .5+.465*sqrt(1-.50*(2*q-1)**2)*lon/180, .914-.822*q

    for lat in range(-60,85,20):
        p.path([project(lon,lat) for lon in (-180,180)],.0026)
    for lon in range(-180,181,20):
        p.path([project(lon,lat) for lat in range(-60,85,2)],.0026)
    p.stamp((136,153,97),.25)
    for line in coastlines():
        p.poly([project(*v) for v in line])
    p.stamp(ramp((144,179,40),(111,146,46),p.y),.88)
    for line in coastlines():
        p.path([project(*v) for v in list(line)+[line[0]]],.003)
    p.stamp((234,235,227),.58)
    for loc in [(-119,37),(-74,41),(-46,-23),(3,50),(79,23),(138,36),(150,-31)]:
        p.dot(*project(*loc),.009)
    p.stamp((242,243,210),.88)
    return Image.fromarray(p.finish())
