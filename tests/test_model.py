import unittest,sys,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from model import *
class OemTests(unittest.TestCase):
 def test_market_bridge(self):
  _,x=market();self.assertAlmostEqual(x['delta_10k'],x['total_effect_10k']+x['penetration_effect_10k'])
 def test_scope(self):
  x,s=bench();self.assertEqual(s['evidence_rows'],11);self.assertEqual(s['brands'],5);self.assertEqual(s['within_price_band_rows'],8)
 def test_capacity_and_risk(self):
  d=json.loads((R/'data/scenarios.json').read_text());x=decision(d,d['cases']['base']);self.assertEqual(x['units'],28000);self.assertEqual(x['contribution'],340000000);self.assertTrue(x['capacity_binding'])
 def test_bridges(self):
  for x in generate()['bridges'].values():
   self.assertAlmostEqual(x['delivery_delta'],sum(x['funnel_effects'].values()))
   self.assertEqual(x['contribution_delta'],sum(x['contribution_effects'].values()))
 def test_order_invalid(self):
  with self.assertRaises(ValueError):bridge(dict(deliveries=9,orders=1,test_drives=10,leads=20),{})
