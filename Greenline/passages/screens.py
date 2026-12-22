"""Shared models and material settings for the Bamboo Glass displays."""
from math import pi
import numpy as np
from passages import bamboo

ATLAS = 'materials/models/greenline/sp_telemetry.vtf'
ATLAS_VMT = ATLAS[:-4] + '.vmt'
GAIN = {'$color2': bamboo.DESK_POWER}


def cabinet():
    """A frosted ammeter with one bamboo spray and a legible load profile."""
    p = bamboo.Panel(512, 256, 31.92 / 15.42)
    x, y = p.x, p.y
    # Keep the instrument clear of both the curved sill and the forward leaves.
    lip = .49 + .34*np.sin(pi*x)**.84 + .12*x + .046*np.sin(2*pi*x)
    p.paint(bamboo.ramp((159,203,44),(132,170,28),y),
            bamboo.smooth((y-lip)/.052)*(.66+.26*np.cos(2*pi*x)))
    p.paint((248,248,232), .81*np.exp(-((y-lip+.008)/.029)**2))
    bamboo.shoot(p,.18,1.105,1.205,-.078,-1,1.10,(131,159,61),.24,blur=.009)
    bamboo.shoot(p,.059,1.015,.965,.101,1,1.44,(106,139,31),.94)

    # Seven wide marks survive the reduced mip levels used across the room.
    # Measure the corner radius in face units so the caps stay round in play.
    for i, height in enumerate((.15,.22,.33,.41,.30,.21,.26)):
        u = .502 + i*.064
        top = .691 - height
        dx = np.maximum(0., np.abs(x-u)*p.a-.022)
        dy = np.maximum(0., np.abs(y-(top+.691)/2) - height/2+.014)
        coverage = bamboo.smooth((.017-np.hypot(dx,dy))/.006)
        p.paint(bamboo.ramp((105,128,64),(84,102,62),y), .89*coverage)
    return p.finish()
