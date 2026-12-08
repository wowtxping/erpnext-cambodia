const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const path=process.argv[2]||'fixtures/customisations.json';
const raw=fs.readFileSync(path,'utf8');
const bundle=path.endsWith('.json')?JSON.parse(raw):null;
const source=bundle?bundle['Client Script'].find(x=>x.name==='Quality Inspection: tablet grid').script:raw;
const masters=JSON.parse(fs.readFileSync('fixtures/customisations.json','utf8'))['QC Defect'];
const byName=Object.fromEntries(masters.map(r=>[r.name,r]));
function harness(code){
 const dialogs=[],calls=[],rowNode={},button={length:1,off(){return this},on(_event,fn){this.click=fn;return this}};
 const empty={length:0,css(){return this}};
 const cell={length:1,find:s=>s==='.qc-prev-btn'?button:empty};
 const row={length:1,find:s=>s.includes("preview_photo")?cell:empty};
 const ctx={console,Promise,__:s=>s,setTimeout:()=>0,clearTimeout(){},MutationObserver:class{},
  document:{},$:obj=>obj===rowNode?row:empty,
  frappe:{qc_defects:{loaded:true,map:{OLD:{name:'OLD',defect_name_zh:'旧疵点',defect_name_en:'Old defect',defect_name_kh:'ចាស់'}}},
   provide(){},ui:{form:{on(){}},Dialog:class{constructor(opts){this.opts=opts;this.fields_dict={pic:{$wrapper:{html(){}}}};this.$wrapper={find:()=>({css(){return this}})};dialogs.push(this)}show(){}}},
   utils:{escape_html:s=>String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]))},
   db:{get_value:async(dt,name,fields)=>{calls.push({dt,name,fields});return {message:byName[name]}}}}};
 vm.createContext(ctx);vm.runInContext(source,ctx);
 const savedMap=ctx.frappe.qc_defects.map;
 // Reproduce the already-open browser's stale map while the picker has newer rows.
 ctx.frappe.qc_defects.map={OLD:{name:'OLD',defect_name_zh:'旧疵点',defect_name_en:'Old defect',defect_name_kh:'ចាស់'}};
 const doc={name:'test-child',defect:code,photo:'/files/test-photo.jpg'};
 const frm={fields_dict:{defect_log:{grid:{grid_rows:[{doc,row:rowNode}]}}}};
 return {ctx,dialogs,calls,button,frm,savedMap};
}
(async()=>{
 for(const code of ['FPMJ-18','FPMJ-19']){
  const h=harness(code);h.ctx.frappe.qc_defects.paint(h.frm);
  h.button.click({preventDefault(){},stopPropagation(){}});
  await new Promise(r=>setImmediate(r));
  assert.equal(h.dialogs.length,1);
  for(const field of ['defect_name_zh','defect_name_en','defect_name_kh'])assert(h.dialogs[0].opts.title.includes(byName[code][field]),`${code} preview title missing ${field} with stale cache`);
  assert.equal(h.calls.length,1,'missing metadata must be fetched by code');
  assert.equal(h.ctx.frappe.qc_defects.map[code].name,code);
 }
 const old=harness('OLD');old.ctx.frappe.qc_defects.paint(old.frm);old.button.click({preventDefault(){},stopPropagation(){}});await new Promise(r=>setImmediate(r));
 assert.equal(old.calls.length,0,'cached complete names need no lookup');
 assert(old.dialogs[0].opts.title.includes('Old defect'));
 assert(old.savedMap?.OLD,'reevaluating script must preserve an already-loaded map');
 const loading=harness('FPMJ-18');loading.ctx.frappe.qc_defects.loaded=false;
 let attempts=0;loading.ctx.frappe.db.get_list=()=>{attempts++;return attempts===1?Promise.reject(new Error('temporary failure')):Promise.resolve([byName['FPMJ-18']]);};
 await loading.ctx.frappe.qc_defects.load(null);
 assert.equal(loading.ctx.frappe.qc_defects.loaded,false,'failed initial fetch must remain retryable');
 await loading.ctx.frappe.qc_defects.load(null);
 assert.equal(attempts,2);assert.equal(loading.ctx.frappe.qc_defects.loaded,true);
 assert.equal(loading.ctx.frappe.qc_defects.map['FPMJ-18'].defect_name_en,'poor neck shape');
 console.log('PASS: FPMJ-18/19 stale-cache photo titles include three languages; cache-hit, map-preservation and load-retry regressions');
})().catch(e=>{console.error(e);process.exitCode=1});
