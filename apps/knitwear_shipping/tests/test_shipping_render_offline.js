'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const path = require('node:path');
const file = path.join(__dirname, '../knitwear_shipping/public/js/shipping_render.js');
const renderer = require(file);

class Element {
    constructor(tag, doc) { this.tagName = tag; this.ownerDocument = doc; this.children = []; this.style = {}; this._text = ''; }
    appendChild(child) { this.children.push(child); return child; }
    replaceChildren() { this.children = []; this._text = ''; }
    set textContent(value) { this._text = String(value); this.children = []; }
    get textContent() { return this._text + this.children.map(c => c.textContent).join(''); }
    set innerHTML(_) { throw new Error('HTML injection'); }
    setAttribute() { throw new Error('attribute assignment forbidden'); }
}
const doc = { createElement(tag) { assert.ok(!['script', 'iframe', 'img', 'a'].includes(tag)); return new Element(tag, doc); } };
const root = () => new Element('root', doc);
function all(node) { return [node, ...node.children.flatMap(all)]; }
function rowWith(node, needle) { return all(node).find(n => n.tagName === 'tr' && n.textContent.includes(needle)); }
const attack = '<img src=x onerror=alert(1)>';

assert.equal(typeof renderer.overview, 'function');
assert.equal(typeof renderer.documents, 'function');
assert.equal(typeof renderer.permits, 'function');
{
    const el = root();
    renderer.overview(el, {imports: [{name: attack, unit: 'KG', approved: '0', remaining: null, remaining_status: 'unknown'}],
        opa_exports: [{name: 'out', unit: 'PCS', approved: '5.001', remaining: '0', remaining_status: 'known'}],
        weights: [{brand: 'brand', category: 'YARN', unit: 'KG', remaining: null, remaining_status: 'unknown'}]});
    assert.ok(el.textContent.includes(attack));
    assert.ok(rowWith(el, attack).textContent.includes('未知'));
    assert.ok(rowWith(el, 'out').textContent.includes('0 PCS'));
    assert.ok(rowWith(el, 'brand').textContent.includes('未知'));
    renderer.overview(el, {imports: [], opa_exports: [], weights: []});
    assert.ok(!el.textContent.includes(attack), 'rerender replaces old data');
}
{
    const el = root();
    const base = {unit: 'KG', approved: '100', baseline: '0', consumed: '0', total_used: '0', remaining: '100'};
    renderer.permits(el, {opa: [
        {...base, name: 'ninety', usage_rate: '0.9', usage_color: 'red', expiry: '2026-01-01', expiry_color: 'red', expiry_status: 'expired'},
        {...base, name: 'half', usage_rate: '0.5', usage_color: 'yellow', expiry: '2026-02-15', expiry_color: 'red', expiry_status: 'expiring'},
        {...base, name: 'almost ninety', usage_rate: '0.899999', usage_color: 'yellow', expiry: '2026-01-02', expiry_color: 'red', expiry_status: 'expiring'},
        {...base, name: 'below', usage_rate: '0.499999', usage_color: 'green', expiry: '2026-02-16', expiry_color: 'none', expiry_status: 'valid'},
        {...base, name: 'unknown', usage_rate: null, usage_color: 'unknown', expiry: null, expiry_color: 'unknown', expiry_status: 'unknown'}],
        master: [{...base, name: 'master', usage_rate: '1', usage_color: 'red', expiry: '2026-01-02', expiry_color: 'red', expiry_status: 'expiring'}]});
    const headers = all(el).filter(n => n.tagName === 'tr' && n.children.some(c => c.tagName === 'th'));
    assert.equal(headers.length, 2);
    headers.forEach(row => assert.equal(row.children[1].textContent, '到期日'));
    const text = el.textContent;
    assert.ok(text.indexOf('OPA') < text.indexOf('ninety'));
    assert.ok(text.indexOf('unknown') < text.indexOf('Master List'));
    assert.ok(text.indexOf('Master List') < text.indexOf('master'));
    for (const [name, expected] of [['ninety','red'],['half','yellow'],['almost ninety','yellow'],['below','green']]) {
        assert.ok(all(rowWith(el, name)).some(n => n.style.color === expected), name);
    }
    for (const name of ['ninety', 'half', 'master']) {
        const row = rowWith(el, name);
        assert.ok(all(row).some(n => n.textContent === (name === 'half' ? '2026-02-15' : name === 'master' ? '2026-01-02' : '2026-01-01') && n.style.color === 'red'));
    }
    assert.ok(rowWith(el, 'unknown').textContent.includes('未知'));
    assert.ok(rowWith(el, 'ninety').textContent.includes('已过期'));
}
{
    const el = root();
    renderer.documents(el, [{month: '2026-01', direction: 'import', amounts: [
        {currency: 'USD', basis: 'FOB', value: '123.456', status: 'complete'},
        {currency: 'EUR', basis: 'CIF', value: null, status: 'incomplete'}],
        net_kg: {value: null, status: 'incomplete'}, entries: [
            {date: '2026-01-03', invoice_id: 'I1', declaration_id: 'D1', brand: attack, category: 'YARN', country: 'US', invoice_amount: '123.456', invoice_currency: 'USD', invoice_basis: 'FOB', amount_scope: 'invoice_total_not_additive_by_declaration', net_kg: '0', scan_status: 'unverified'},
            {date: '2026-01-03', invoice_id: 'I1', declaration_id: 'D2', brand: 'B', category: 'YARN', country: 'US', invoice_amount: '123.456', invoice_currency: 'USD', invoice_basis: 'FOB', amount_scope: 'invoice_total_not_additive_by_declaration', net_kg: '2', scan_status: 'missing'}]}]);
    assert.ok(rowWith(el, 'USD').textContent.includes('FOB'));
    assert.ok(rowWith(el, 'EUR').textContent.includes('CIF'));
    assert.ok(rowWith(el, 'EUR').textContent.includes('不完整'));
    assert.ok(rowWith(el, 'D1').textContent.includes('123.456 USD FOB'));
    assert.ok(rowWith(el, 'D1').textContent.includes('0 KG'));
    assert.ok(el.textContent.includes('发票总额'));
    assert.ok(el.textContent.includes('不可按报关单相加'));
    assert.ok(el.textContent.includes('未验证'));
    assert.ok(el.textContent.includes('缺失'));
    assert.ok(el.textContent.includes(attack));
}
{
    const el = root();
    renderer.documents(el, [
        {month: '2026-01', direction: 'import', net_kg: {status: 'incomplete'}, amounts: [{currency: 'USD', basis: 'FOB', value: '10', status: 'complete'}], entries: [
            {invoice_id: 'IM1', category: 'YARN', net_kg: null, scan_status: 'unverified'},
            {invoice_id: 'IM2', category: null, scan_status: 'missing'}]},
        {month: '2026-01', direction: 'export', net_kg: {value: '7', status: 'complete'}, amounts: [{currency: 'USD', basis: 'FOB', value: '20', status: 'complete'}], entries: [{invoice_id: 'EX1', category: 'FINISHED'}]}
    ]);
    assert.ok(el.textContent.includes('进出口月度对比'));
    const comparison = rowWith(el, '2026-01');
    assert.ok(comparison.textContent.includes('10') && comparison.textContent.includes('20'));
    assert.ok(comparison.textContent.includes('USD') && comparison.textContent.includes('FOB'));
    assert.ok(el.textContent.includes('进口类别分组'));
    assert.ok(el.textContent.includes('YARN') && el.textContent.includes('未知'));
    assert.ok(rowWith(el, 'IM1').textContent.includes('未知 KG'));
    assert.ok(rowWith(el, 'IM1').textContent.includes('待接入'));
    assert.ok(el.textContent.includes('时间') && el.textContent.includes('品牌') && el.textContent.includes('分类') && el.textContent.includes('国家'));
    assert.ok(el.textContent.includes('筛选待接入'));
    assert.ok(!all(el).some(n => ['input', 'select', 'button', 'a'].includes(n.tagName)));
}
{
    const el = root();
    renderer.documents(el, [
        {month: '2026-02', direction: 'import', entries: [], amounts: [{currency: 'USD', basis: 'FOB', value: '4', status: 'complete'}, {currency: 'EUR', basis: 'CIF', value: '8', status: 'complete'}]},
        {month: '2026-02', direction: 'import', entries: [], amounts: [{currency: 'USD', basis: 'FOB', value: '5', status: 'complete'}]},
        {month: '2026-02', direction: 'export', entries: [], amounts: [{currency: 'USD', basis: 'CIF', value: '9', status: 'complete'}]}
    ]);
    const rows = all(el).filter(n => n.tagName === 'tr' && n.children.length === 5 && n.children[0].textContent === '2026-02');
    assert.equal(rows.length, 3);
    const usdFob = rows.find(r => r.children[1].textContent === 'USD' && r.children[2].textContent === 'FOB');
    assert.equal(usdFob.children[3].textContent, '不完整（未知）');
    assert.equal(usdFob.children[4].textContent, '未知');
    assert.ok(el.textContent.includes('未提供'));
}
{
    const forbidden = () => { throw new Error('network or execution attempted'); };
    const context = {fetch: forbidden, XMLHttpRequest: forbidden, WebSocket: forbidden, eval: forbidden, Function: forbidden};
    vm.runInNewContext(fs.readFileSync(file, 'utf8'), context, {timeout: 1000});
    assert.equal(typeof context.knitwear_shipping_render.documents, 'function');
    context.knitwear_shipping_render.documents(root(), []);
}
{
    const el = root();
    renderer.permits(el, {opa: ['__proto__', 'constructor'].map((status, i) => ({name: 'permit-' + i, expiry_status: status})), master: []});
    for (const [i, status] of ['__proto__', 'constructor'].entries()) {
        assert.equal(rowWith(el, 'permit-' + i).children[2].textContent, status);
    }
    renderer.documents(el, [{month: '2026-03', direction: 'import', amounts: [], entries: [
        {invoice_id: 'scan-proto', scan_status: '__proto__'}, {invoice_id: 'scan-constructor', scan_status: 'constructor'}]}]);
    assert.equal(rowWith(el, 'scan-proto').children[8].textContent, '__proto__');
    assert.equal(rowWith(el, 'scan-constructor').children[8].textContent, 'constructor');
}
{
    const complete = {imports: [], opa_exports: [], weights: []};
    const permitModel = {opa: [], master: []};
    const month = {month: '2026-01', direction: 'import', amounts: [], entries: []};
    const cases = [
        ...Object.keys(complete).map(key => { const model = {...complete}; delete model[key]; return ['overview', model]; }),
        ...Object.keys(permitModel).map(key => { const model = {...permitModel}; delete model[key]; return ['permits', model]; }),
        ...['amounts', 'entries'].map(key => { const model = {...month}; delete model[key]; return ['documents', [model]]; }),
        ...['imports', 'opa_exports', 'weights'].flatMap(key => [undefined, null, {}].map(v => ['overview', {...complete, [key]: v}])),
        ...['opa', 'master'].flatMap(key => [undefined, null, {}].map(v => ['permits', {...permitModel, [key]: v}])),
        ...[undefined, null, {}].map(v => ['documents', v]),
        ...['amounts', 'entries'].flatMap(key => [undefined, null, {}].map(v => ['documents', [{...month, [key]: v}]])),
        ['documents', [null]], ['documents', [{...month, entries: [null]}]], ['documents', [{...month, amounts: [null]}]],
        ['overview', null], ['permits', null], ['permits', {opa: [null], master: []}],
        ['overview', {...complete, imports: [null]}]
    ];
    for (const [method, model] of cases) {
        const el = root();
        renderer.permits(el, {opa: [{name: 'old-record'}], master: []});
        renderer[method](el, model);
        assert.ok(el.textContent.includes('数据不可用'), method + ' ' + JSON.stringify(model));
        assert.ok(!el.textContent.includes('暂无记录'), 'incomplete data is not empty data');
        assert.ok(!el.textContent.includes('old-record'), 'unavailable rerender clears old data');
    }
    for (const [method, model] of [['overview', complete], ['permits', permitModel], ['documents', []], ['documents', [month]]]) {
        const el = root();
        renderer[method](el, model);
        assert.ok(el.textContent.includes('暂无记录'), method + ' empty');
        assert.ok(!el.textContent.includes('数据不可用'));
    }
}
console.log('shipping renderer offline tests passed');
