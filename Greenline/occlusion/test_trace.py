"""Independent geometric checks for the local ambient occlusion sampler."""
from pathlib import Path
import math
import sys
import unittest

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from occlusion.trace import trace, receivers


def plane(axis, distance, radius=110):
    u = np.eye(3)[(axis+1)%3] * radius
    v = np.eye(3)[(axis+2)%3] * radius
    c = np.eye(3)[axis] * distance
    return np.array([[c-u-v,c+u-v,c+u+v],[c+u+v,c-u+v,c-u-v]],dtype='f')


def expected_ceiling(distance, radius):
    # For cosine sampling, cos(theta) has density 2t over t=[0,1].
    t = (np.arange(100_000)+.5)/100_000.
    u = np.minimum(1, distance/(radius*t))
    return np.mean(2*t*(1-u)**2/(1+2*u))


def expected_wall(distance, radius):
    # Each accepted ray points into the x>0 half of a uniform disk.
    x = (np.arange(100_000)+.5)/100_000.
    density = (2/math.pi)*np.sqrt(1.-x*x)
    u = np.minimum(1, distance/(radius*x))
    return np.mean(density*(1-u)**2/(1+2*u))


def oracle(triangles, o, rays=64):
    # Möller–Trumbore intersections without a hierarchy, double precision.
    k = np.arange(rays)
    a = 2*np.pi*(k*.6180339887498949+.2321)
    r = np.sqrt((k+.5)/rays)
    d = np.column_stack((r*np.sin(a), -r*np.cos(a), np.sqrt(1.-r*r)))
    t = np.full(rays,100.)
    for a,b,c in triangles:
        edge1,edge2 = b-a,c-a
        h = np.cross(d,edge2)
        det = h @ edge1
        good = np.abs(det)>1e-10
        inv = np.divide(1.,det,where=good,out=np.zeros_like(det))
        x = o-a
        u = (h @ x)*inv
        q = np.cross(x,edge1)
        v = (d @ q)*inv
        distance = (edge2@q)*inv
        good &= (u>=-.00002)&(v>=-.00002)&(u+v<=1.00002)&(distance>.015)
        t[good] = np.minimum(t[good],distance[good])
    z = t/100.
    return np.mean((1-z)**2/(1+2*z))


class TestAmbient(unittest.TestCase):
    def test_self_and_back(self):
        for h in (0,-1,-50,101,300):
            out = trace(plane(2,h), [[0,0,0]], [[0,0,1]])
            self.assertEqual(out[0],0.)

    def test_soft_ceiling(self):
        hits = []
        for h in (1,5,20,50,80,100):
            out = trace(plane(2,h),[[0,0,0]], [[0,0,1]],bias=0.,rays=256)
            hits.append(out[0])
            self.assertAlmostEqual(out[0],expected_ceiling(h,100.),delta=.0005)
        self.assertTrue(np.all(np.diff(hits)<0))

    def test_only_nearest(self):
        near,far = plane(2,10),plane(2,20)
        options = dict(xyz=[[0,0,0]], normals=[[0,0,1]], rays=128)
        a = trace(near, **options)
        b = trace(np.concatenate((far,near,near[:,::-1])), **options)
        np.testing.assert_allclose(a,b,rtol=1e-6,atol=1e-7)

    def test_wall_contact(self):
        dist = [.2,2,5,10,20,50,99,101]
        out = trace(plane(0,0),[[d,0,0] for d in dist], [[0,0,1]]*len(dist),rays=1024)
        for d,actual in zip(dist,out):
            self.assertAlmostEqual(actual,expected_wall(d,100.),delta=.0025)
        self.assertTrue(np.all(np.diff(out)<=0))
        self.assertEqual(out[-1],0)

    def test_scalar_reference(self):
        rng = np.random.default_rng(411)
        tri = rng.uniform((-24,-24,1),(24,24,55),(36,3,3))
        p = rng.uniform((-8,-8,0),(8,8,0),(16,3))
        expected = [oracle(tri,pt+[0,0,.25]) for pt in p]
        out = trace(tri,p,[[0,0,1]]*len(p),rays=64)
        np.testing.assert_allclose(out,expected,rtol=4e-6,atol=4e-6)

    def test_deterministic_parallel(self):
        tri = np.concatenate([plane(0,25),plane(1,11),plane(2,40)])
        rng = np.random.default_rng(2026)
        pos = rng.normal(size=(18_191,3))*6
        normals = np.tile([0,0,1],(len(pos),1))
        a = trace(tri,pos,normals,workers=1)
        b = trace(tri,pos,normals,workers=4)
        np.testing.assert_array_equal(a,b)

    def test_overhanging_luxels(self):
        class Square:
            xyz = [np.array([[0,0,0],[0,2,0],[0,5,0],[10,5,0],[10,0,0]])]
            nrm = np.array([[0.,0.,1.]])
            flip = np.ones((1,3))
        p = [[0,0,0],[5,1,0],[1,1,0],[30,40,0],[-.2,3,0]]
        result = receivers(Square(),p,[0]*len(p),margin=.25)
        np.testing.assert_allclose(result,[[.25,.25,0],[5,1,0],[1,1,0],[9.75,4.75,0],[.25,3,0]])

    def test_invalid_inputs(self):
        for n in ([[0,0,0]],[[1,2]],[[np.nan,1,0]]):
            with self.assertRaises(ValueError):
                trace(plane(2,10),[[0,0,0]],n)

    def test_opaque_fittings(self):
        from occlusion.fittings import model
        import struct
        for pack in ('garden','trim','survey'):
            for path in (HERE.parent/pack/'tf/models/greenline').glob('*.mdl'):
                if pack=='garden' and path.stem!='gd_fitting':
                    continue
                xyz = model(path).reshape((-1,3))
                if not len(xyz):
                    continue
                limits = np.array(struct.unpack_from('<6f',path.read_bytes(),104)).reshape(2,3)
                actual = np.array([xyz.min(0),xyz.max(0)])
                self.assertTrue((limits[0]-.01 <= actual[0]).all(),path)
                self.assertTrue((limits[1]+.01 >= actual[1]).all(),path)


if __name__ == '__main__':
    unittest.main(verbosity=2)
