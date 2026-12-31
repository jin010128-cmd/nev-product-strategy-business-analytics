"""Independent OEM product/operating decision. Python + SQLite + exact variance bridge."""
import json,csv,sqlite3
from pathlib import Path
R=Path(__file__).resolve().parents[1]
def read_csv(name):return list(csv.DictReader((R/'data'/name).open(encoding='utf-8')))
def market():
 rows=read_csv('market.csv')
 for r in rows:
  for k in ['total_retail_10k','nev_penetration','total_yoy']:r[k]=float(r[k])
  assert r['scope']=='全国乘用车国内零售'
  r['implied_nev_10k']=r['total_retail_10k']*r['nev_penetration']
  r['implied_non_nev_10k']=r['total_retail_10k']-r['implied_nev_10k']
 a,b=rows[-2:]
 volume=(b['total_retail_10k']-a['total_retail_10k'])*a['nev_penetration']
 mix=b['total_retail_10k']*(b['nev_penetration']-a['nev_penetration'])
 return rows,{'total_effect_10k':volume,'penetration_effect_10k':mix,'delta_10k':b['implied_nev_10k']-a['implied_nev_10k']}
def bench():
 rows=read_csv('benchmarks.csv')
 conn=sqlite3.connect(':memory:')
 conn.execute('CREATE TABLE benchmark (id TEXT PRIMARY KEY, brand TEXT, low INTEGER, high INTEGER, scope TEXT, url TEXT)')
 for x in rows:
  for k in ['price_low','price_high']:x[k]=int(x[k])
  assert x['price_low']<=x['price_high'] and x['source'].startswith('https://')
  conn.execute('INSERT INTO benchmark VALUES(?,?,?,?,?,?)',(x['id'],x['brand'],x['price_low'],x['price_high'],x['scope'],x['source']))
 count,brands,units=conn.execute("SELECT COUNT(*),COUNT(DISTINCT brand),SUM(CASE WHEN low>=150000 AND high<=250000 THEN 1 ELSE 0 END) FROM benchmark").fetchone()
 return rows,{'evidence_rows':count,'brands':brands,'within_price_band_rows':units,'interpretation':'Row types differ: price interval is not a trim, page snapshot price is not observed transaction. Do not calculate average price or trim penetration.'}
def decision(d,x):
 if not (0<=x['share']<=1) or x['channel_capacity']<0:raise ValueError('share/capacity')
 units=min(d['segment_annual_units']*x['share'],x['channel_capacity'])
 margin=x['net_asp']-x['variable_cost']
 return {**x,'units':units,'revenue':units*x['net_asp'],'contribution':units*margin-d['fixed_expense'],'margin_per_vehicle':margin,'break_even_units':d['fixed_expense']/margin if margin>0 else None,'capacity_binding':units<x['share']*d['segment_annual_units']}
def bridge(b,a):
 # Same acquisition cohorts: leads -> test -> order -> vehicle delivered by cohort window; simplistic full closed-cohort expectation.
 for x in (b,a):
  if not 0<x['deliveries']<=x['orders']<=x['test_drives']<=x['leads']:raise ValueError('cohort')
 def rates(x):return [x['leads'],x['test_drives']/x['leads'],x['orders']/x['test_drives'],x['deliveries']/x['orders']]
 old,new=rates(b),rates(a);v=old.copy();effects={}
 from math import prod
 for i,k in enumerate(['lead_volume','test_drive_rate','order_rate','delivery_rate']):
  before=prod(v);v[i]=new[i];effects[k]=prod(v)-before
 bm=b['asp']-b['variable_cost']
 contribution=lambda x:x['deliveries']*(x['asp']-x['variable_cost'])-x['fixed_expense']
 p={'delivery_volume':(a['deliveries']-b['deliveries'])*bm,'net_price':a['deliveries']*(a['asp']-b['asp']),'unit_cost':-a['deliveries']*(a['variable_cost']-b['variable_cost']),'fixed_cost':b['fixed_expense']-a['fixed_expense']}
 return {'budget_deliveries':b['deliveries'],'observed_deliveries':a['deliveries'],'delivery_delta':a['deliveries']-b['deliveries'],'funnel_effects':effects,'budget_contribution':contribution(b),'observed_contribution':contribution(a),'contribution_delta':contribution(a)-contribution(b),'contribution_effects':p}
def generate():
 m,mb=market();b,bs=bench();d=json.loads((R/'data/scenarios.json').read_text());cases={k:decision(d,v) for k,v in d['cases'].items()}
 f=read_csv('funnel.csv')
 for x in f:
  for k in ['leads','test_drives','orders','deliveries','asp','variable_cost','fixed_expense']:x[k]=int(x[k])
 periods={x['period'] for x in f};bridges={}
 for pr in sorted(periods):bridges[pr]=bridge(*[next(x for x in f if x['period']==pr and x['kind']==k) for k in ['budget','synthetic_observed']])
 data={'market':m,'market_bridge':mb,'benchmarks':b,'benchmark_summary':bs,'assumptions':d,'scenarios':cases,'funnel':f,'bridges':bridges}
 (R/'outputs/results.json').write_text(json.dumps(data,ensure_ascii=False,indent=2));(R/'docs/index.html').write_text((R/'src/dashboard.html').read_text().replace('__DATA__',json.dumps(data,ensure_ascii=False).replace('</','<\\/')))
 with (R/'outputs/scenarios.csv').open('w',encoding='utf-8-sig',newline='') as out:
  rows=[{'scenario':k,**v} for k,v in cases.items()];w=csv.DictWriter(out,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
 with (R/'outputs/variance_bridge.csv').open('w',encoding='utf-8-sig',newline='') as out:
  w=csv.writer(out);w.writerow(['period','bridge','factor','effect']);w.writerows([pr,ty,k,v] for pr,x in bridges.items() for ty in ('funnel_effects','contribution_effects') for k,v in x[ty].items())
 return data
if __name__=='__main__':
 d=generate();print(d['benchmark_summary']);print({k:(v['units'],v['contribution']) for k,v in d['scenarios'].items()});print(d['bridges'])
