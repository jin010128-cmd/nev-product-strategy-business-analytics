const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict'),path=require('node:path');
const html=fs.readFileSync(path.join(__dirname,'../docs/index.html'),'utf8'),data=html.match(/<script id="data" type="application\/json">([\s\S]*?)<\/script>/)[1],js=html.match(/<script>\s*([\s\S]*?)<\/script>/)[1];
const nodes=new Map(),init={'#price':'199800','#disc':'5','#cost':'148000','#units':'23500','#brand':'','#period':'2027-04'};
const el=x=>{if(!nodes.has(x))nodes.set(x,{innerHTML:'',textContent:'',value:init[x]||''});return nodes.get(x)};
el('#data').textContent=data;const ctx=vm.createContext({document:{querySelector:el}});vm.runInContext(js,ctx);
assert.match(el('#scen').innerHTML,/167,973/);                       // 19.98万 ÷ 1.13 × 95%
assert.match(el('#scen').innerHTML,/25,034 辆/);
assert.match(el('#top').innerHTML,/−0\.32亿元/);
el('#cost').value='168000';vm.runInContext('scenario()',ctx);assert.match(el('#scen').innerHTML,/无法平衡/);
el('#brand').value='小鹏';vm.runInContext('benchmark()',ctx);assert.match(el('#bench').innerHTML,/小鹏/);assert(!el('#bench').innerHTML.includes('乐道'));
for(const id of ['#segchart','#segtable','#cases','#tcbody','#policy','#fun','#profit'])assert(el(id).innerHTML.length>50&&!/NaN|undefined/.test(el(id).innerHTML),id);
console.log('PASS: 价格与盈亏平衡、筛选、细分市场、目标成本、政策和偏差分解均能正常显示')
