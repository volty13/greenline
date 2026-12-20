"""Read the opaque portions of Greenline's own compiled static fittings for AO.

Uses the single body, single LOD, no-fixup layout emitted by this build's
StudioMDL. Vertex indices for each material are relative to that mesh.
"""
from pathlib import Path
import json
import struct
import numpy as np

BASE = Path(__file__).resolve().parents[1]


def u(data, p):
    return struct.unpack_from('<I', data, p)[0]


def model(path):
    mdl = path.read_bytes()
    vvd = path.with_suffix('.vvd').read_bytes()
    vtx = path.with_suffix('.dx90.vtx').read_bytes()
    if not (mdl[:4]==b'IDST' and vvd[:4]==b'IDSV' and u(mdl,8)==u(vvd,8)==u(vtx,16)):
        raise ValueError(f'Inconsistent model files at {path}.')
    if u(mdl,232)!=1 or u(vtx,28)!=1 or u(vvd,12)!=1 or u(vvd,48)!=0:
        raise ValueError(f'Unexpected model layout at {path}.')
    vertices = np.frombuffer(vvd, '<f4', u(vvd,16)*12, u(vvd,56)).reshape((-1,12))[:,4:7]
    body = u(mdl,236)
    mdl_model = body + u(mdl,body+12)
    mesh = mdl_model + u(mdl,mdl_model+76)
    body = u(vtx,32)
    tx_model = body + u(vtx,body+4)
    lod = tx_model + u(vtx,tx_model+4)
    if u(vtx,lod)!=u(mdl,mdl_model+72):
        raise ValueError(f'Mesh count mismatch at {path}.')
    parts = []
    for j in range(u(vtx,lod)):
        block = mesh + 116*j
        start = u(mdl,block+12)
        tex = u(mdl,208)+64*u(mdl,block)
        name_pos = tex + u(mdl,tex)
        name = mdl[name_pos:mdl.index(0,name_pos)].decode('ascii')
        if name.startswith('tr_') and name!='tr_alloy':
            continue
        tx = lod + u(vtx,lod+4) + j*9
        for g in range(u(vtx,tx)):
            group = tx + u(vtx,tx+4) + 25*g
            nv,vo,ni,io,ns,so = struct.unpack_from('<6I',vtx,group)
            remap = np.ndarray((nv,),dtype='<u2',buffer=vtx,offset=group+vo+4,strides=(9,))
            indices = np.frombuffer(vtx,'<u2',ni,group+io)
            for k in range(ns):
                h = group + so + k*27
                count, first = struct.unpack_from('<2I',vtx,h)
                if vtx[h+18]!=1 or count%3:
                    raise ValueError(f'Expected triangle list in {path}.')
                relative = remap[indices[first:first+count]].astype(np.int32)
                if relative.max()>=u(mdl,block+8):
                    raise ValueError(f'Out-of-range mesh index in {path}.')
                parts.append(vertices[relative+start].reshape((-1,3,3)))
    if not parts:
        return np.zeros((0,3,3), np.float32)
    return np.concatenate(parts)


def place(vertices, p, a):
    pitch,yaw,roll = np.deg2rad(a)
    sp,sy,sr = np.sin([pitch,yaw,roll])
    cp,cy,cr = np.cos([pitch,yaw,roll])
    basis = np.array([[cp*cy, sp*sr*cy-cr*sy, sp*cr*cy+sr*sy],
                      [cp*sy, sp*sr*sy+cr*cy, sp*cr*sy-sr*cy],
                      [-sp, cp*sr, cp*cr]], dtype=np.float32)
    return vertices @ basis.T + np.asarray(p, np.float32)


def fittings(s):
    """Opaque guardrails, cases, trims, signs and the garden's frame only."""
    from props import PROP
    placements = []
    swaps = BASE / 'survey/replacements.json'
    if swaps.is_file():
        blob = s.v.parse_props()[-1]
        for idx,name in json.loads(swaps.read_text()).items():
            if name=='hide':
                continue
            p = PROP.unpack_from(blob, PROP.size*int(idx))
            if p[0]>0:
                placements.append(('survey',name,p[:3],p[3:6]))
    for pack in ('garden','trim','fixtures','survey'):
        spec = BASE / pack / 'props.json'
        if spec.is_file():
            for name,p,a,*_ in json.loads(spec.read_text()):
                if pack=='garden' and name!='gd_fitting':
                    continue
                if name in ('tr_firmament','sp_booth_contact'):
                    continue
                placements.append((pack,name,p,a))
    models = {}
    pieces = []
    for pack,name,p,a in placements:
        if name not in models:
            models[name] = model(BASE/pack/'tf/models/greenline'/f'{name}.mdl')
        pieces.append(place(models[name],p,a))
    return np.concatenate(pieces) if pieces else np.zeros((0,3,3),np.float32)
