const fs = require('node:fs');
const vm = require('node:vm');
const assert = require('node:assert/strict');
// Usage: node tests/native_dispatch.cjs fixtures/customisations.json
// Or pass the list and form JS paths separately.
const bundle = process.argv[2].endsWith('.json') ? JSON.parse(fs.readFileSync(process.argv[2], 'utf8')) : null;
const source = bundle ? bundle['Client Script'].find(s=>s.name==='QC Inspection Task: list').script : fs.readFileSync(process.argv[2], 'utf8');
const form = bundle ? bundle['Client Script'].find(s=>s.name==='QC Inspection Task: form').script : fs.readFileSync(process.argv[3], 'utf8');
function harness(manager) {
 const callbacks = [], dialogs = [];
 const chain = new Proxy({}, {get:(_,k)=>k==='length'?0:()=>chain});
 const page = {add_inner_button(){}, set_primary_action(label,fn){callbacks.push(fn);return chain;}};
 const context = {console, __:x=>x, $:()=>chain, setTimeout:()=>0, clearTimeout(){},
  document:{getElementById:()=>({}),body:{classList:{remove(){}}},addEventListener(){}},
  MutationObserver:class{observe(){}}, sessionStorage:{getItem:()=>null,removeItem(){}},
  window:{innerWidth:390},
  frappe:{listview_settings:{},get_route:()=>['List','QC Inspection Task','List'],router:{on(){}},
   user:{has_role:()=>manager},session:{user:'unit-test'},utils:{escape_html:s=>s},
   datetime:{get_today:()=> '2026-11-13'},
   call:()=>Promise.resolve({message:{qc_users:[{value:'unit-id',label:'QC test'}]}}),
   ui:{Dialog:class{constructor(opts){this.opts=opts;this.fields_dict={qcs_hint:{$wrapper:chain},quick_dates:{$wrapper:chain}};dialogs.push(this)}show(){}hide(){this.onhide?.()}}}
  }};
 context.window.MutationObserver=context.MutationObserver;
 vm.createContext(context);vm.runInContext(source,context);
 const lv={settings:context.frappe.listview_settings['QC Inspection Task'],page,refresh(){},filter_area:{get:()=>[],add(){},clear:()=>Promise.resolve()},
  set_primary_action(){page.set_primary_action('添加',()=>this.settings.primary_action?this.settings.primary_action():assert.fail('native new-document route was used'))}};
 lv.settings.onload(lv);
 return {lv,callbacks,dialogs};
}
(async()=>{
 const h=harness(true);
 assert.equal(typeof h.lv.settings.primary_action,'function','manager must use native settings.primary_action');
 // Initial button and rebuilt buttons use the same native hook, with no new-form fallback.
 for (let n=0;n<3;n++) {
  h.lv.set_primary_action();
  await h.callbacks.at(-1)(); await new Promise(r=>setImmediate(r));
  assert.equal(h.dialogs.length,n+1);
  h.dialogs.at(-1).hide();
 }
 const q=harness(false);
 assert.equal(q.lv.settings.primary_action,undefined,'ordinary QC action must not be replaced');
 assert(!source.includes('qd_open_dispatch'),'remove obsolete route-bounce flag');
 assert(!source.includes('listview.new_doc ='),'remove ineffective new_doc override');
 assert(!form.includes('qd_dispatch_dialog'),'remove form auto-popup builder');
 assert(!form.includes('setTimeout'),'new form must not trigger delayed popup');
 assert(form.includes('qc_task_start'),'existing task Start Inspection must stay intact');
 console.log('PASS: native dispatch hook, native button rebuild, QC scope, no form-popup workaround');
})().catch(e=>{console.error(e);process.exitCode=1});
