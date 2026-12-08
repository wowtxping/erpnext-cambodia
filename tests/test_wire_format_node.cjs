'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const renderer = require('../apps/knitwear_shipping/knitwear_shipping/public/js/shipping_render.js');
const data = JSON.parse(fs.readFileSync(0, 'utf8'));
class Element {
    constructor(tag, doc) { this.tagName = tag; this.ownerDocument = doc; this.children = []; this.style = {}; this._text = ''; }
    appendChild(child) { this.children.push(child); return child; }
    replaceChildren() { this.children = []; this._text = ''; }
    set textContent(v) { this._text = String(v); this.children = []; }
    get textContent() { return this._text + this.children.map(c => c.textContent).join(''); }
    set innerHTML(_) { throw Error('unsafe HTML'); }
    setAttribute() { throw Error('unsafe attribute'); }
}
const doc = {createElement: tag => new Element(tag, doc)};
const root = new Element('root', doc);
renderer.permits(root, data);
const all = node => [node, ...node.children.flatMap(all)];
for (const [name, display, color] of [['third', '33.33%', 'green'], ['almost', '89.99%', 'yellow'],
                                      ['half', '50.00%', 'yellow'], ['ninety', '90.00%', 'red']]) {
    const row = all(root).find(e => e.tagName === 'tr' && e.textContent.includes(name));
    assert.ok(row, name);
    assert.ok(all(row).some(e => e.textContent === display && e.style.color === color), name);
}
const unknown = all(root).find(e => e.tagName === 'tr' && e.textContent.includes('unknown'));
assert.ok(unknown.textContent.includes('未知'));
assert.equal(data.opa.find(r => r.name === 'third').usage_exact.denominator, '3');
console.log('wire renderer passed');
