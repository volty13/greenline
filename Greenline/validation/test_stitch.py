"""Lightmap sampling at seams, independent of the installed map."""
import unittest
from pathlib import Path
import sys
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from stitch import weights,solve

class StitchTests(unittest.TestCase):
    def test_footprint(self):
        uv=np.array([[.4,.1],[1.,1.],[2.,-1.]])
        ids,w=weights(uv,np.full((3,2),1),np.array([10,14,18]))
        np.testing.assert_array_equal(ids[0],[10,11,12,13])
        np.testing.assert_allclose(w[0],[.54,.36,.06,.04])
        np.testing.assert_allclose(w.sum(1),[1.,1.,1.])
        np.testing.assert_array_equal(ids[:,0],[10,17,19])
    def test_flat(self):
        shade=np.tile([400.,375.,317.],(6,1))
        copy=shade.copy()
        ids=np.array([[0,1,2,3],[2,3,4,5]])
        blend=np.tile([.25,.75,-.5,-.5],(2,1))
        self.assertEqual(solve(shade,ids,blend),(6,0.,0.))
        np.testing.assert_array_equal(shade,copy)
    def test_single_pair(self):
        shade=np.array([[320.,240.,200.],[400.,364.,300.],[22.,60.,80.]])
        total,err,new=solve(shade,np.array([[0,1]]),np.array([[1.,-1.]]))
        self.assertEqual(total,2)
        self.assertAlmostEqual(new,err/19.)
        np.testing.assert_allclose(shade[:2].sum(0),[720.,604.,500.])
        np.testing.assert_array_equal(shade[2],[22.,60.,80.])
    def test_t_joint(self):
        shade=np.repeat([[400.],[320.],[380.],[410.],[331.]],3,axis=1)
        cols=np.array([[0,2,2],[0,1,3],[1,4,4]])
        blend=np.array([[1.,-.5,-.5],[.5,.5,-1.],[1.,-1.,0.]])
        total,err,new=solve(shade,cols,blend,penalty=32.)
        self.assertEqual(total,5)
        self.assertLess(new,.04*err)
    def test_cap_steep_gradient(self):
        shade=np.array([[390.,355.,320.],[24.,38.,24.]])
        original=shade.copy()
        solve(shade,np.array([[0,1]]),np.array([[1.,-1.]]))
        self.assertTrue((shade>=original*.72).all())
        self.assertTrue((shade<=original*1.35).all())

if __name__=='__main__':unittest.main()

