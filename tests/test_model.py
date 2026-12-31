import unittest,sys,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from model import *
class OemTests(unittest.TestCase):
 def test_market_bridge(self):
  _,x=market();self.assertAlmostEqual(x['delta_10k'],x['total_effect_10k']+x['penetration_effect_10k'])
 def test_scope(self):
  x,s=bench();self.assertEqual(s['evidence_rows'],11);self.assertEqual(s['brands'],5);self.assertEqual(s['within_price_band_rows'],8)
 def setUp(self):
  self.d=json.loads((R/'data/scenarios.json').read_text());self.pol=json.loads((R/'data/policy.json').read_text());_,self.s=segment()
 def test_net_price_never_exceeds_list_price_without_vat(self):
  # 旧版基准净售价17.8万元、乐观18.1万元，高于19.98万元÷1.13=17.68万元，这里防止再次出现
  for x in self.d['cases'].values():self.assertLess(decision(self.d,x,self.s)['net_asp'],self.d['list_price']/1.13)
 def test_segment_is_built_from_models(self):
  rows,s=segment();self.assertLess(s['low'],s['mid']);self.assertLess(s['mid'],s['high'])
  self.assertEqual(len({r['model'] for r in rows}),len(rows))
  self.assertAlmostEqual(s['nov_below_18']+s['nov_18_up'],s['high']/12)
 def test_break_even_really_breaks_even(self):
  for x in self.d['cases'].values():
   y=decision(self.d,x,self.s);self.assertAlmostEqual(y['break_even_units']*y['margin_per_vehicle'],self.d['fixed_expense'],places=2)
  self.assertLess(decision(self.d,self.d['cases']['base'],self.s)['contribution'],0)
 def test_target_cost_gives_zero_contribution(self):
  rows,vol=target_cost(self.d,self.s)
  for r in rows:
   for k,v in vol.items():self.assertAlmostEqual((r['net']-r[k])*v,self.d['fixed_expense'],places=2)
 def test_policy(self):
  a=self.pol['years']['2027'];b=self.pol['years']['2028']
  self.assertAlmostEqual(consumer_cost(199800,a),199800+199800/1.13*.05-11988)
  self.assertAlmostEqual(consumer_cost(400000,a),400000+400000/1.13*.1-15000-13000)     # 两个上限都触发
  e=policy_effect(self.d,self.pol);self.assertAlmostEqual(consumer_cost(e['equal_price'],b),e['cost_2027'])
 def test_bridges(self):
  for x in generate()['bridges'].values():
   self.assertAlmostEqual(x['delivery_delta'],sum(x['funnel_effects'].values()))
   self.assertAlmostEqual(x['contribution_delta'],sum(x['contribution_effects'].values()))
 def test_order_invalid(self):
  with self.assertRaises(ValueError):bridge(dict(deliveries=9,orders=1,test_drives=10,leads=20),{})
