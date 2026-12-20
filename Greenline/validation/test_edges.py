"""Small numerical checks for sub-split edges and exact shared texture phase."""
from pathlib import Path
import sys
import struct
from types import SimpleNamespace
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parent))
import numpy as np
from edges import shared_segments, material_id, Survey
from joins import mullion_offsets
from edge_views import reflection_lines
from reflections import RED, BLU, bowl_layout, check_probes


class Geometry(unittest.TestCase):
    def setUp(self):
        self.base = np.array([[0,0,0],[0,20,0],[10,20,0],[10,0,0]],float)
        self.left = np.array([[10,0,0],[10,8,0],[18,8,0],[18,0,0]],float)
        self.right = np.array([[10,8,0],[10,20,0],[18,20,0],[18,8,0]],float)

    def test_t_joint(self):
        p = [self.base,self.left,self.right]
        i,j,a,b = shared_segments(np.arange(3),p)
        self.assertEqual(len(i),3)
        lengths = sorted(np.linalg.norm(a-b,axis=1).tolist())
        self.assertEqual(lengths,[8.,8.,12.])

    def test_close_distinct_planes(self):
        p = [self.base,self.left+[0,0,.03]]
        self.assertEqual(len(shared_segments(np.arange(2),p)[0]),0)

    def test_corner(self):
        p = [self.base,self.left.copy()]
        p[1][:,2] = p[1][:,0]-10.
        p[1][:,0] = 10.
        i,j,a,b = shared_segments(np.arange(2),p)
        self.assertEqual(len(i),1)
        self.assertAlmostEqual(np.linalg.norm(a-b),8.)

    def test_uv_phase(self):
        test = Survey.__new__(Survey)
        test.axes = np.array([[[4,0,0,0],[0,0,-4,1024]],[[4,0,0,0],[0,0,-4,512]]],float)
        uv = test.uv([0,1],np.array([[11,4,91],[11,4,91]],float))
        np.testing.assert_array_equal(uv[0]-uv[1],[0.,512.])

    def test_painted_mullions(self):
        image = np.full((32,512,3),160,np.uint8)
        image[:,[128,256,384]] = 10
        xyz = np.array([-.5,511.5])
        pos = mullion_offsets(image, [512.,-.5],xyz)
        neg = mullion_offsets(image, [-512.,512.5],-xyz+512)
        np.testing.assert_array_equal(pos,[0.,0.,0.])
        np.testing.assert_array_equal(neg,pos)
        shift = mullion_offsets(image, [512.,15.5],xyz+16)
        np.testing.assert_array_equal(shift,[16.,16.,16.])

    def test_equal_midpoint_opposite_orientation(self):
        test = Survey.__new__(Survey)
        test.custom = np.ones(2,bool)
        test.key = np.array(['floor','floor'])
        test.centers = np.array([[5.,10.,0.],[-5.,-10.,0.]])
        test.flip = np.array([[1.,1.,1.],[-1.,-1.,1.]])
        test.n = np.array([[0.,0.,1.],[0.,0.,1.]])
        test.sign = test.flip[:,0]
        test.polygons = [self.base,self.base]
        test.dims = np.full((2,2),1024)
        test.axes = np.array([[[4,0,0,0],[0,4,0,0]],[[4,0,0,1024],[0,4,0,0]]],float)
        self.assertEqual(test.mirrors()[0]['phase'],[])
        test.axes[1,0] = [-4.,0.,0.,40.]
        for result in test.mirrors():
            warning, = result['phase']
            self.assertEqual(warning['texels'],0)
            self.assertEqual(warning['drift_per_unit'],8)


class FloorReflections(unittest.TestCase):
    def test_floor_variant(self):
        self.assertEqual(material_id(RED),material_id(BLU))
        self.assertNotEqual(material_id('greenline/gl_floor_b'),material_id('greenline/gl_floor'))
        ids = np.arange(2)
        floor = SimpleNamespace(names=[RED,BLU], mats=np.array([RED,BLU]),
            faces={'tx':ids,'first':ids},sidx=ids,tid=ids,
            verts=np.array([[3000.,1280.,480.],[-3000.,-1280.,480.]]),
            lumps={2:np.full((2,8),1024,dtype='<i').tobytes()},
            tinfo=np.array([[2,0,0,0,0,2,0,0],[-2,0,0,0,0,-2,0,1024]],float))
        self.assertEqual(bowl_layout(floor),dict(red=1,blu=1))
        floor.tinfo[1,-1] += 3.
        with self.assertRaisesRegex(ValueError,'projection'):
            bowl_layout(floor)
        floor.mats = floor.mats[::-1]
        with self.assertRaisesRegex(ValueError,'Wrong team'):
            bowl_layout(floor)

    def test_mirrored_cubemap(self):
        header = bytearray(80)
        struct.pack_into('<4s3IHHIHH',header,0,b'VTF\0',7,2,80,4,4,0x4000,1,0)
        struct.pack_into('<IBIBBH',header,52,2,1,13,0,0,1)
        red = np.arange(7*4*4*3,dtype=np.uint8).reshape(7,4,4,3)
        blu = red[[1,0,3,2,4,5,6],::-1,::-1]
        data = {}
        for mat,side,cube in ((RED,'a',red),(BLU,'b',blu)):
            data[f'materials/{mat}.vmt'] = (
                f'"$basetexture" "{RED}"\n"$envmap" "greenline/{side}"').encode()
            data[f'materials/greenline/{side}.vtf'] = bytes(header)+cube.tobytes()
        self.assertEqual(check_probes(data.get)['rotation_error'],0)
        data['materials/greenline/b.vtf'] = bytes(header)+red.tobytes()
        self.assertGreater(check_probes(data.get)['rotation_error'],1)
        data[f'materials/{BLU}.vmt'] = data[f'materials/{RED}.vmt']
        with self.assertRaisesRegex(ValueError,'distinct'):
            check_probes(data.get)

    def test_reflection_discontinuity(self):
        pose = np.array([3000.,1124.,612.,45.,0.])
        mask = np.ones((180,320),bool)
        image = np.zeros(mask.shape)
        clean = reflection_lines(pose,mask,image)
        self.assertEqual(clean['longest_run_over_7'],0)
        image[90:] = 20.
        split = reflection_lines(pose,mask,image)
        self.assertGreater(split['longest_run_over_7'],20)


if __name__ == '__main__':
    unittest.main()

