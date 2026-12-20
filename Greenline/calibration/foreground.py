"""Analytic lightmap color for the RED entrance corner.

The caller supplies canonical RED coordinates (also for the mirrored end).
Coordinates are in Source units. The returned display target is sRGB 0–255.
The pattern stays fixed in world space, independent of the player's view.
"""
import numpy as np


def _soft(distance, blur):
    """Smooth coverage for positive signed distance."""
    t = np.clip(.5 + (.5 / blur) * distance, 0., 1.)
    return t*t*(3.-2.*t)


def _leaf(u, z, x0, z0, dx, dz, radius, bend):
    """A bowed, tapered blade in wall coordinates."""
    # One unit of X on the diagonal has sqrt(2) units of physical width.
    length = (2.*dx*dx + dz*dz)**.5
    along = np.clip(((u-x0)*(2.*dx) + (z-z0)*dz)/(length*length), 0., 1.)
    arch = 4.*along*(1.-along)
    across = ((z-z0)*dx - (u-x0)*dz) * (2.**.5/length) - bend*arch
    taper = arch*(1.17-.38*along)
    return _soft(radius*taper-np.abs(across), 1.45) * _soft(arch, .28) * np.minimum(1., arch*6.)


# Two fans of bamboo and a smaller group above the establishing view.
# Each record is (base x offset, base height, dx, dz, half-width, bow).
_LEAVES = (
    (34., 731., -6.8, 15.0, 1.85, 1.15),
    (34., 731., -1.2, 14.6, 1.60, -.75),
    (34., 731.,  4.9, 10.1, 1.40,  .90),
    (34., 731., -9.1,  3.5, 1.65,  .85),
    (34., 731., -5.0, -6.7, 1.25,  .30),
    (34., 731.,  1.6, -8.0, 1.05, -.60),
    (36., 708., -6.6, 13.3, 1.70, 1.20),
    (36., 708., -9.9,  5.0, 1.70,  .65),
    (36., 708., -8.5, -4.1, 1.58, -.65),
    (36., 708., -5.4,-10.0, 1.70, -.30),
    (36., 708., -1.5,-12.1, 1.33, -.95),
    (36., 708.,  4.2, -8.9, 1.27,  .66),
    (36., 708.,  4.1,  8.3, 1.58, -.73),
    (15., 854., -8.6, 12.1, 1.90, 1.40),
    (15., 854.,  1.3, 16.2, 2.00, -.70),
    (15., 854., 10.9,  4.2, 1.70, 1.30),
    (15., 854.,  8.8, -8.4, 1.88,  .45),
    (15., 854., -7.5, -6.0, 1.64, -.75),
)


def _glazing(u, z):
    """Sun through the canopy, its mullions and a softly cast bamboo shadow."""
    # The upper and lower boundaries are projected independently, leaving
    # a taper at the bottom of the diagonal face.
    west = 7.7 + .005*(720.-z) + .022*np.maximum(675.-z, 0.)
    east = 40.1 + .029*(740.-z) - 1.65*np.exp(-((z-705.)/26.)**2)
    east += 1.2*np.exp(-((z-787.)/21.)**2)
    left = _soft(u-west, 1.4)
    right = _soft(east-u, 1.5)
    foot = _soft(z - (637.-2.39*(u-9.)), 5.0)
    pane = left*right*foot*_soft(987.-z-.9*u, 9.0)
    # A thin adjacent pane peeks through on the right, separating the return
    # from the opening without converting the whole corner into a light box.
    slash = _soft(5.5-np.abs(u-48.-.25*(697.-z)), 2.1)
    slash *= _soft(z-653., 12.)*_soft(701.-z, 6.)
    upper = _soft(7.5-np.abs(u-54.+.23*(z-778.)), 2.4)
    upper *= _soft(z-762., 10.)*_soft(837.-z, 10.)

    cross = _soft(6.6-np.abs(z - (685.-2.24*(u-8.))), 3.6)
    lintel = _soft(3.1-np.abs(z - (776.-.24*(u-18.))), 2.0)
    narrow = _soft(2.1-np.abs(u - (20.2+.016*(733.-z))), 1.15)
    narrow *= _soft(734.-z, 7.)
    return_bar = _soft(1.-np.abs(u-13.25), .8)*_soft(676.-z, 3.)
    stalk_x = 34. + .108*(732.-z)
    stalk = _soft(1.64-np.abs(u-stalk_x), 1.05)*_soft(740.-z, 5.)
    stalk2 = _soft(.78-np.abs(u-15.+.055*(z-854.)), .82)
    stalk2 *= _soft(855.-z, 4.)*_soft(z-790., 10.)
    shadow = np.maximum(.60*cross, .91*lintel)
    shadow = np.maximum(shadow, .66*narrow)
    shadow = np.maximum(shadow, .83*return_bar)
    shadow = np.maximum(shadow, .83*np.maximum(stalk, stalk2))
    leaves = np.zeros_like(u)
    for x0, z0, dx, dz, w, bend in _LEAVES:
        inside = ((np.abs(u-x0) < abs(dx)+3.5)
                  & (np.abs(z-z0) < abs(dz)+4.0))
        if np.any(inside):
            shape = _leaf(u[inside], z[inside], x0, z0, dx, dz, 1.13*w, bend)
            leaves[inside] = np.maximum(leaves[inside], shape)
    shadow = np.maximum(shadow, .94*leaves)
    return np.maximum(pane, .49*slash+.26*upper)*(1.-shadow)


def shade(x, y, z):
    """Return one float32 sRGB triple per sample on the three corner faces."""
    x, y, z = (np.asarray(a, dtype=np.float32).reshape(-1)
               for a in np.broadcast_arrays(x, y, z))
    colors = np.empty((x.size, 3), dtype=np.float32)
    diagonal = (y >= 1086.) & (x >= 2942.)

    # Front jamb facing the player. A little lime bounce reaches its edge.
    on_front = ~diagonal
    if np.any(on_front):
        x1, y1, h = x[on_front], y[on_front], z[on_front]
        t = np.clip((x1-2924.)/20., 0., 1.)
        edge = t**3*(5.0+16.*np.exp(-((h-700.)/30.)**2))
        return_face = _soft(y1-1050., 2.)
        top = _soft(h-775., 58.)*_soft(1045.-h, 80.)
        warm = _soft(h-675., 63.)
        base = _soft(611.-h, 41.)
        red = 124.+10.*warm+6.*base+edge+11.*top-11.*return_face
        green = 167.+7.*warm+3.*base+.75*edge+9.*top-9.*return_face
        blue = 3.3+.9*warm+1.6*base+.7*top
        colors[on_front] = np.column_stack((red,green,blue))

    if np.any(diagonal):
        u, h = x[diagonal]-2944., z[diagonal]
        sun = _glazing(u,h)
        edge = np.clip(u/64., 0., 1.)
        base = _soft(565.-h, 48.)
        warm = _soft(h-695., 58.)
        glow = np.exp(-((u-7.)/6.)**2-((h-709.)/35.)**2)
        ambient_r = 130.+11.*edge+5.*warm+(36.-20.*edge)*base+21.*glow
        ambient_g = 171.+10.*edge+4.*warm+(21.-11.*edge)*base+16.*glow
        # A soft cast over the top of the first pane, brighter toward the sky.
        upper = _soft(h-732., 10.)*_soft(830.-h,38.)
        cool = 1.-_soft(u-26., 9.)
        peak_r = 221.-upper*(15.+25.*cool)-10.*base-4.*cool
        peak_g = 239.-upper*(7.+14.*cool)-6.*base-2.*cool
        red = ambient_r + sun*(peak_r-ambient_r)
        green = ambient_g + sun*(peak_g-ambient_g)
        blue = 3.2+1.1*warm+1.3*sun+4.5*base
        pane = np.column_stack((red,green,blue))
        # White skirting, material change at z536. No drawn panel seams here.
        white = h < 536.
        if np.any(white):
            bounce = 11.*edge[white]+7.*_soft(h[white]-510.,25.)
            pane[white] = np.column_stack((176.+bounce,177.+bounce,162.+bounce))
        colors[diagonal] = pane
    return np.clip(colors,0.,255.)
