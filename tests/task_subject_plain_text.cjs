const fs = require('node:fs');
const vm = require('node:vm');
const assert = require('node:assert/strict');
// The Subject is assigned to link.textContent by Frappe v16, not innerHTML.
// It must stay plain while DOM cards are waiting for their deferred paint.
const path = process.argv[2] || 'fixtures/customisations.json';
const raw = fs.readFileSync(path, 'utf8');
const source = path.endsWith('.json')
  ? JSON.parse(raw)['Client Script'].find(s => s.name === 'QC Inspection Task: list').script
  : raw;
for (const width of [390, 767, 768, 1280]) {
  const ctx = {
    frappe: {listview_settings: {}, router: {on() {}},
      utils: {escape_html: s => String(s)}, get_route: () => ['List', 'QC Inspection Task']},
    window: {innerWidth: width}, document: {body: {}},
    setTimeout: () => 0, clearTimeout() {}, __: s => s
  };
  vm.createContext(ctx);
  vm.runInContext(source, ctx);
  const formatter = ctx.frappe.listview_settings['QC Inspection Task'].formatters.name;
  const doc = {name: 'QT26-0001', status: '待接单 Open', assigned_name: 'Test QC',
    customer_style: 'Test Style', quality_inspection: 'TEST-REPORT', qi_signed: 1};
  for (let paint = 0; paint < 3; paint++) {
    assert.equal(formatter(doc.name, {}, doc), doc.name,
      `${width}px paint ${paint}: Subject must not expose card HTML before DOM rendering`);
  }
  assert.equal(formatter(doc.name, {}, null), doc.name);
}
assert(source.includes('function qd_card_html(doc)'), 'keep the DOM card builder');
assert(source.includes('cell.html(qd_card_html(doc))'), 'keep DOM card rendering');
assert(source.includes('frappe.set_route("Form", "QC Inspection Task"'), 'keep task card navigation');
assert(source.includes('frappe.set_route("Form", "Quality Inspection"'), 'keep report navigation');
console.log('PASS: plain Subject at 390/767/768/1280px, repeated paints, card and report routes retained');
