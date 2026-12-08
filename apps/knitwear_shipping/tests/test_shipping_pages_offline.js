'use strict';
// Offline contract test: synthetic DOM and Frappe stubs, no server or business data.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const { execFileSync } = require('node:child_process');
const base = path.join(__dirname, '../knitwear_shipping/knitwear_shipping/page');
const pages = [
  ['shipping-overview', '船务总览'],
  ['shipping-documents', '进出口单据'],
  ['shipping-permits', '许可证与额度'],
];
class Element {
  constructor(tag) { this.tagName = tag; this.children = []; this.textContent = ''; this.disabled = false; this.listeners = {}; this.style = {}; this.className = ''; }
  appendChild(child) { this.children.push(child); return child; }
  replaceChildren(...children) { this.children = children; }
  setAttribute(key, value) { this[key] = value; }
  addEventListener(event, fn) { this.listeners[event] = fn; }
}
function flatten(node) { return [node, ...node.children.flatMap(flatten)]; }
const navigation = [...pages, ['export-dispatch', '出货派车']];

for (const [slug, title] of pages) {
  const dir = slug.replaceAll('-', '_');
  const prefix = path.join(base, dir, dir);
  assert.ok(fs.existsSync(prefix + '.json'), `missing Page metadata: ${slug}`);
  const meta = JSON.parse(fs.readFileSync(prefix + '.json', 'utf8'));
  assert.equal(meta.doctype, 'Page');
  assert.equal(meta.name, slug);
  assert.equal(meta.page_name, slug);
  assert.equal(meta.module, 'Knitwear Shipping');
  assert.equal(meta.standard, 'Yes');
  assert.ok(slug.length <= 20);
  execFileSync(process.execPath, ['--check', prefix + '.js']);
  const main = new Element('main');
  const routes = [];
  const frappe = {
    pages: {[slug]: {}},
    ui: {make_app_page: options => { assert.equal(options.title, title); return {main: [main]}; }},
    set_route: (...args) => routes.push(args),
    call: () => {},
    db: new Proxy({}, {get() { throw Error('database access forbidden'); }}),
  };
  const source = fs.readFileSync(prefix + '.js', 'utf8');
  const unsafe = /innerHTML|outerHTML|insertAdjacentHTML|\bfetch\s*\(|XMLHttpRequest|frappe\.(?:xcall|db)\b/;
  assert.doesNotMatch(source, unsafe);
  if (slug === 'shipping-permits') {
    assert.match(source, /frappe\.call\(\{\s*method:\s*"shipping_permit_lines"/);
  } else {
    assert.doesNotMatch(source, /frappe\.call\b/);
  }
  vm.runInNewContext(source, {frappe, document: {createElement: tag => new Element(tag)}});
  assert.equal(typeof frappe.pages[slug].on_page_load, 'function');
  frappe.pages[slug].on_page_load({});
  let nodes = flatten(main);
  let text = nodes.map(n => n.textContent).join(' ');
  if (slug !== 'shipping-permits') {
    assert.match(text, /开发中，未接入数据/);
    assert.match(text, /未接入/);
  }
  for (const [, label] of navigation) assert.ok(text.includes(label), `missing navigation ${label}`);
  for (const n of nodes.filter(n => n.tagName === 'button' && n.listeners.click)) n.listeners.click({preventDefault() {}});
  assert.equal(routes.length, navigation.length);
  assert.deepEqual(routes.map(r => r[0]).sort(), navigation.map(p => p[0]).sort());
  assert.ok(routes.every(r => r.length === 1 && navigation.some(p => p[0] === r[0])));
  assert.ok(nodes.filter(n => ['input', 'select'].includes(n.tagName)).every(n => n.disabled));
  assert.ok(nodes.every(n => n.tagName !== 'a' && n.tagName !== 'form'));
  if (slug === 'shipping-documents') {
    for (const label of ['开始日期', '结束日期', '方向', '品牌', '分类', '国家', '扫描件', '月度汇总', '进出口比较']) assert.ok(text.includes(label), label);
  }
  if (slug === 'shipping-permits') {
    assert.ok(text.includes('CDC-MASTER-LIST-2026'));
    assert.ok(text.includes('OPA 031/26 JCTI'));
    assert.ok(text.includes('剩余'));
    assert.ok(!text.includes('开发中，未接入数据'));
  }
  // A second render must replace, rather than duplicate, page content.
  frappe.pages[slug].on_page_load({});
  const marker = slug === 'shipping-permits' ? 'CDC-MASTER-LIST-2026' : '开发中，未接入数据';
  const hits = flatten(main).filter(n => (n.textContent || '').includes(marker));
  assert.equal(hits.length, 1);
  console.log(`PASS ${slug}: metadata, syntax, empty render, fixed routes`);
}
