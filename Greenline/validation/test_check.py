"""Mutation tests for the standalone Process BSP validator. No test writes a map."""
from copy import copy
from pathlib import Path
import struct
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check
from assets import check_vtf, compare_vhv, pathkey


class TestValidation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base = check.VMap()

    def setUp(self):
        self.map = copy(self.base)
        self.map.lumps = self.base.lumps.copy()
        self.map.info = self.base.info.copy()

    def test_bad_material_lookup(self):
        self.map.tid = self.map.tid.copy()
        self.map.tid[1] = -1
        with self.assertRaisesRegex(ValueError, 'texinfo'):
            check.material_table(self.base, self.map, [])

    def test_physics(self):
        self.map.lumps[29] = self.map.lumps[29][:-4]
        with self.assertRaisesRegex(ValueError, '29'):
            check.layout(self.base, self.map, [])

    def test_normal_table_preserved(self):
        table = bytearray(self.map.lumps[30])
        table[3] ^= 1
        self.map.lumps[30] = bytes(table)
        with self.assertRaisesRegex(ValueError, 'overwritten'):
            check.layout(self.base, self.map, [])

    def test_normal_invalid_index(self):
        self.map.lumps[31] = b'\xff\xff' + self.map.lumps[31][2:]
        with self.assertRaisesRegex(ValueError, 'Invalid corner index'):
            check.layout(self.base, self.map, [])

    def test_normal_wrong_face(self):
        index = bytearray(self.map.lumps[31])
        index[0] ^= 1
        self.map.lumps[31] = bytes(index)
        with self.assertRaisesRegex(ValueError, 'Stock or invisible'):
            check.layout(self.base, self.map, [])

    def test_normal_no_extra(self):
        self.map.lumps[30] += struct.pack('<3f', 1., 0., 0.)
        with self.assertRaisesRegex(ValueError, 'Unreferenced'):
            check.check_corner_normals(self.base, self.map, [])

    def test_normal_wrong_plane(self):
        np = check.np
        self.map.mats = self.map.mats.astype(object)
        i = int(np.flatnonzero(self.base.faces['disp']==-1)[0])
        self.map.mats[i] = 'greenline/gl_wall'
        table = np.frombuffer(self.base.lumps[30],'<f').reshape(-1,3)
        bad = int(np.argmin(table @ self.base.norm[i]))
        index = bytearray(self.map.lumps[31])
        struct.pack_into('<H', index, int(self.base.faces['n'][:i].sum())*2, bad)
        self.map.lumps[31] = bytes(index)
        self.map.mats = self.map.mats.astype(str)
        with self.assertRaisesRegex(ValueError, 'original face plane'):
            check.check_corner_normals(self.base, self.map, [])

    def test_entities(self):
        self.map.ent = self.map.ent.replace('cp_blu1', 'cp_red1', 1)
        with self.assertRaisesRegex(ValueError, 'Entity'):
            check.entities(self.base, self.map, [], self.fail)

    def test_light_outside_room(self):
        self.map.ent = self.map.ent.replace('"renderamt" "160"', '"renderamt" "70"', 1)
        with self.assertRaisesRegex(ValueError, 'outside last'):
            check.entities(self.base, self.map, [], self.fail)

    def test_color_only(self):
        i = self.map.ent.index('"origin" "3831.46 1280 1061.54"')
        self.map.ent = self.map.ent[:i] + self.map.ent[i:].replace('"renderamt" "255"', '"renderamt" "70"', 1)
        self.assertNotEqual(self.base.ent, self.map.ent)
        check.entities(self.base, self.map, [], self.fail)

    def test_prop_solid(self):
        self.map.gl = self.base.gl.copy()
        for idx, (tag, ver, data) in enumerate(self.map.gl):
            if tag != 'sprp':
                continue
            p = len(data) - len(self.map.parse_props()[-1])
            edited = bytearray(data)
            edited[p+30] = 0  # First prop has VPhysics collision in the source.
            self.map.gl[idx] = (tag, ver, bytes(edited))
        with self.assertRaisesRegex(ValueError, 'Solidity'):
            check.props(self.base, self.map, [], self.fail)

    def test_lighting(self):
        for key, mode in ((7, 'LDR'), (58, 'HDR')):
            with self.subTest(mode=mode):
                rows = check.np.frombuffer(self.base.lumps[key], self.base.faces.dtype).copy()
                face = check.np.flatnonzero(rows['lofs'] > 0)[0]
                rows['lofs'][face] = len(self.base.lumps[8])
                self.map.lumps[key] = rows.tobytes()
                with self.assertRaisesRegex(ValueError, mode + ' lightmap overrun'):
                    check.lighting(self.base, self.map, [], self.fail)
                self.map.lumps[key] = self.base.lumps[key]

    def test_lightmap_coverage(self):
        rows = self.base.faces.copy()
        rows['lmin'][6983] += 3
        self.map.lumps[7] = rows.tobytes()
        with self.assertRaisesRegex(ValueError, 'clipped lightmap UVs'):
            check.lighting(self.base, self.map, [], self.fail)

    def test_bad_pak_names(self):
        for name in ('../outside', '/absolute', 'folder\\..\\outside', 'C:\\absolute', 'dup//slash'):
            with self.assertRaisesRegex(ValueError, 'path'):
                pathkey(name)

    def test_vhv(self):
        old = self.base.zip.read('sp_0.vhv')
        start = struct.unpack_from('<I', old, 48)[0]
        color = bytearray(old)
        color[start] ^= 0x80
        compare_vhv(old, color, 'sp_0.vhv')
        color[start+3] ^= 0x80
        with self.assertRaisesRegex(ValueError, 'non-color'):
            compare_vhv(old, color, 'sp_0.vhv')

    def test_texture_payload(self):
        header = bytearray(80)
        struct.pack_into('<4s3IHHIHH', header, 0, b'VTF\0', 7, 2, 80, 2, 2, 0, 1, 0)
        struct.pack_into('<IBIBBH', header, 52, 2, 2, 13, 0, 0, 1)
        check_vtf(header + bytes(15), 'test')
        with self.assertRaisesRegex(ValueError, 'expected'):
            check_vtf(header + bytes(14), 'test')


if __name__ == '__main__':
    unittest.main()

