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
# ---------- 细分市场规模：用真实车型加总，不再假设100万辆 ----------
SEGMENT=(15,25)          # 官方价区间的中点落在15–25万元
def segment():
 rows=read_csv('segment.csv')
 for r in rows:
  for k in ['price_low','price_high','nov_units','ytd_units']:r[k]=float(r[k])
  r['mid']=(r['price_low']+r['price_high'])/2
  assert SEGMENT[0]<=r['mid']<=SEGMENT[1],r['model']
  r['known']=r['bev_share_nov']!=''
  r['nov_bev']=r['nov_units']*float(r['bev_share_nov'] or 1)      # 动力未拆分的车型按全部计入，只进入上限
  r['ytd_bev']=r['ytd_units']*float(r['bev_share_ytd'] or 1)
 known=[r for r in rows if r['known']]
 low=sum(r['ytd_bev'] for r in known)/11*12                        # 前11个月折成全年
 high=sum(r['nov_bev'] for r in known)*12                          # 11月是旺季，折年偏高
 below,above=[sum(r['nov_bev'] for r in known if (r['mid']<18)==c) for c in (True,False)]
 names={r['model']:r for r in rows}
 return rows,{'low':low,'mid':(low+high)/2,'high':high,'unsplit_nov':sum(r['nov_units'] for r in rows if not r['known']),
  'nov_below_18':below,'nov_18_up':above,'share_below_18':below/(below+above),
  'g6_nov':names['小鹏G6']['nov_units'],'l05_nov':names['小鹏MONA L05']['nov_units'],'ti7_phev_nov':names['钛7']['nov_units']-names['钛7']['nov_bev']}
# ---------- 价格：含税指导价 → 未税净售价；消费者实际支出 ----------
def net_price(list_price,discount,vat=0.13):return list_price/(1+vat)*(1-discount)
def consumer_cost(price,p,vat=0.13):
 full=price/(1+vat)*0.10
 tax=max(price/(1+vat)*p['purchase_tax'],full-p['tax_relief_cap']) if p['tax_relief_cap'] else full
 return price+tax-min(price*p['new_buy_rate'],p['new_buy_cap'])
def policy_effect(d,pol):
 now,later=pol['years']['2027'],pol['years']['2028'];price=d['list_price'];base=d['cases']['base']
 a,b=consumer_cost(price,now),consumer_cost(price,later)
 equal=a/(1+0.10/1.13)                                             # 2028年要让消费者支出不变，指导价要降到多少
 margin=net_price(price,base['discount'])-base['variable_cost'];margin_later=net_price(equal,base['discount'])-base['variable_cost']
 return {'cost_2027':a,'cost_2028':b,'increase':b-a,'equal_price':equal,'price_cut':price-equal,'margin_2027':margin,'margin_2028':margin_later,
  'break_even_2027':d['fixed_expense']/margin,'break_even_2028':d['fixed_expense']/margin_later if margin_later>0 else None}
def decision(d,x,seg):
 if not (0<=x['share']<=1) or x['channel_capacity']<0:raise ValueError('share/capacity')
 demand=seg[x['segment']]*x['share'];units=min(demand,x['channel_capacity']);asp=net_price(d['list_price'],x['discount'])
 margin=asp-x['variable_cost'];be=d['fixed_expense']/margin if margin>0 else None
 return {**x,'segment_units':seg[x['segment']],'net_asp':asp,'units':units,'revenue':units*asp,'contribution':units*margin-d['fixed_expense'],
  'margin_per_vehicle':margin,'margin_rate':margin/asp,'break_even_units':be,'break_even_share':be/seg[x['segment']] if be else None,'capacity_binding':units<demand}
def target_cost(d,seg):
 # 给定指导价和年销量，单车变动成本最高不能超过多少
 rows={r['model']:r for r in segment()[0]};base=d['cases']['base']
 vol={'小鹏G6前11月折年':rows['小鹏G6']['ytd_bev']/11*12,'基准情景销量':seg['mid']*base['share'],'乐道L60前11月折年':rows['乐道L60']['ytd_bev']/11*12}
 return [{'price':p,'net':net_price(p,base['discount']),**{k:net_price(p,base['discount'])-d['fixed_expense']/v for k,v in vol.items()}} for p in d['target_cost_prices']],vol
def peers():
 v={(r['company'],r['item']):float(r['value']) for r in read_csv('peers.csv')}
 asp=v['小鹏','单车收入'];gm=v['小鹏','汽车毛利率']
 return {'xpeng_asp':asp,'xpeng_cost':asp*(1-gm),'xpeng_gm':gm,'xpeng_sga':v['小鹏','单车销管费用'],'leap_rev_per_unit':v['零跑','收入']/v['零跑','交付量'],'leap_gm':v['零跑','毛利率']}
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
 m,mb=market();b,bs=bench();d=json.loads((R/'data/scenarios.json').read_text());sr,seg=segment();pol=json.loads((R/'data/policy.json').read_text());cases={k:decision(d,v,seg) for k,v in d['cases'].items()};tc,vol=target_cost(d,seg)
 f=read_csv('funnel.csv')
 for x in f:
  for k in ['leads','test_drives','orders','deliveries','asp','variable_cost','fixed_expense']:x[k]=int(x[k])
 periods={x['period'] for x in f};bridges={}
 for pr in sorted(periods):bridges[pr]=bridge(*[next(x for x in f if x['period']==pr and x['kind']==k) for k in ['budget','synthetic_observed']])
 data={'market':m,'market_bridge':mb,'benchmarks':b,'benchmark_summary':bs,'assumptions':d,'segment_rows':sr,'segment':seg,'scenarios':cases,'target_cost':tc,'target_volumes':vol,'policy':policy_effect(d,pol),'policy_note':pol,'peers':peers(),'funnel':f,'bridges':bridges}
 (R/'outputs/results.json').write_text(json.dumps(data,ensure_ascii=False,indent=2));(R/'docs/index.html').write_text((R/'src/dashboard.html').read_text().replace('__DATA__',json.dumps(data,ensure_ascii=False).replace('</','<\\/')))
 with (R/'outputs/scenarios.csv').open('w',encoding='utf-8-sig',newline='') as out:
  rows=[{'scenario':k,**v} for k,v in cases.items()];w=csv.DictWriter(out,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
 with (R/'outputs/variance_bridge.csv').open('w',encoding='utf-8-sig',newline='') as out:
  w=csv.writer(out);w.writerow(['period','bridge','factor','effect']);w.writerows([pr,ty,k,v] for pr,x in bridges.items() for ty in ('funnel_effects','contribution_effects') for k,v in x[ty].items())
 return data
if __name__=='__main__':
 d=generate();print(d['benchmark_summary']);print({k:(v['units'],v['contribution']) for k,v in d['scenarios'].items()});print(d['bridges'])
