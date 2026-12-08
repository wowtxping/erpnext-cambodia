/*
 * Offline, presentation only. The caller supplies authorized, complete view models
 * from domain/page_view.py (JSON dates and decimal values should be strings).
 * No page registration, data loading, filtering, calculations or URL activation.
 * Usage: knitwear_shipping_render.overview(element, model), .documents(...),
 *        or .permits(...). Each call replaces the element's previous contents.
 * Permit order, exact alert classification and dates come from the view model;
 * consumers must not infer permission or correctness from this renderer.
 */
(function (root, factory) {
    'use strict';
    const api = factory();
    if (typeof module === 'object' && module.exports) module.exports = api;
    else root.knitwear_shipping_render = api;
}(typeof globalThis === 'object' ? globalThis : this, function () {
    'use strict';
    const unknown = '未知';
    function value(v) {
        return v === null || v === undefined || v === '' ? unknown : String(v);
    }
    function mappedValue(mapping, key) {
        return Object.prototype.hasOwnProperty.call(mapping, key) ? mapping[key] : value(key);
    }
    function quantity(v, unit) {
        return value(v) + ' ' + value(unit);
    }
    function node(parent, tag, text) {
        const element = parent.ownerDocument.createElement(tag);
        if (text !== undefined) element.textContent = text;
        parent.appendChild(element);
        return element;
    }
    function heading(parent, text) { node(parent, 'h2', text); }
    function record(v) { return v !== null && typeof v === 'object' && !Array.isArray(v); }
    function records(v) { return Array.isArray(v) && Array.from(v).every(record); }
    function hasRecords(model, key) {
        return record(model) && Object.prototype.hasOwnProperty.call(model, key) && records(model[key]);
    }
    function unavailable(el) { node(el, 'p', '数据不可用'); }
    function table(parent, columns, rows) {
        if (!rows.length) node(parent, 'p', '暂无记录');
        const t = node(parent, 'table');
        const head = node(node(t, 'thead'), 'tr');
        columns.forEach(c => node(head, 'th', c.label));
        const body = node(t, 'tbody');
        rows.forEach(row => {
            const tr = node(body, 'tr');
            columns.forEach(c => {
                const td = node(tr, 'td');
                const result = c.get(row);
                const span = node(td, 'span', result.text);
                if (['red', 'yellow', 'green'].includes(result.color)) span.style.color = result.color;
            });
        });
    }
    function col(label, get) { return {label, get: r => ({text: get(r)})}; }
    function plain(label, key) { return col(label, r => value(r[key])); }
    function qty(label, key) { return col(label, r => quantity(r[key], r.unit)); }
    function begin(el, title) {
        el.replaceChildren();
        node(el, 'h1', title);
    }
    function overview(el, model) {
        begin(el, '船务总览');
        if (!['imports', 'opa_exports', 'weights'].every(key => hasRecords(model, key))) return unavailable(el);
        heading(el, '进口许可共享额度');
        table(el, [plain('许可', 'name'), qty('批准额度', 'approved'), qty('剩余', 'remaining'), plain('余额状态', 'remaining_status')], model.imports);
        heading(el, 'OPA 出口共享额度');
        table(el, [plain('许可', 'name'), qty('批准额度', 'approved'), qty('剩余', 'remaining'), plain('余额状态', 'remaining_status')], model.opa_exports);
        heading(el, '品牌及类别重量');
        table(el, [plain('品牌', 'brand'), plain('类别', 'category'), qty('剩余重量', 'remaining'), plain('余额状态', 'remaining_status')], model.weights);
    }
    function permits(el, model) {
        begin(el, '许可额度');
        if (!['opa', 'master'].every(key => hasRecords(model, key))) return unavailable(el);
        const usage = {label: '使用率（比例）', get: r => ({text: value(r.usage_rate), color: r.usage_color})};
        const expiry = {label: '到期日', get: r => ({text: value(r.expiry), color: r.expiry_color})};
        const status = col('到期状态', r => mappedValue({expired: '已过期', expiring: '即将到期', valid: '有效', unknown: unknown}, r.expiry_status));
        const columns = [plain('许可', 'name'), expiry, status, qty('批准额度', 'approved'), qty('期初使用', 'baseline'),
            qty('新增使用', 'consumed'), qty('总使用', 'total_used'), qty('剩余', 'remaining'), usage];
        heading(el, 'OPA'); table(el, columns, model.opa);
        heading(el, 'Master List'); table(el, columns, model.master);
    }
    function total(v, unit) {
        if (!v || v.status !== 'complete') return '不完整（未知）';
        return unit ? quantity(v.value, unit) : value(v.value);
    }
    function documents(el, model) {
        begin(el, '进出口单据');
        if (!records(model) || !model.every(month => hasRecords(month, 'amounts') && hasRecords(month, 'entries'))) return unavailable(el);
        const months = model;
        if (!months.length) node(el, 'p', '暂无记录');
        node(el, 'p', '时间、品牌、分类、国家筛选待接入');
        node(el, 'p', '每行金额为发票总额；同一发票的金额不可按报关单相加。月度金额按币种及计价基础分别列示。');
        heading(el, '进出口月度对比');
        const comparison = new Map();
        months.forEach(month => {
            month.amounts.forEach(amount => {
                const key = JSON.stringify([month.month, amount.currency, amount.basis]);
                if (!comparison.has(key)) comparison.set(key, {month: month.month, currency: amount.currency, basis: amount.basis});
                const row = comparison.get(key);
                if (month.direction === 'import' || month.direction === 'export') {
                    // Duplicate source groups are ambiguous, never silently add or overwrite.
                    const field = month.direction;
                    row[field] = row[field] === undefined ? total(amount) : '不完整（未知）';
                }
            });
        });
        table(el, [plain('月份', 'month'), plain('币种', 'currency'), plain('计价基础', 'basis'),
            plain('进口金额', 'import'), plain('出口金额', 'export')], Array.from(comparison.values()));
        heading(el, '进口类别分组');
        const categories = new Map();
        months.filter(m => m.direction === 'import').forEach(month => {
            month.entries.forEach(entry => {
                const category = value(entry.category);
                if (!categories.has(category)) categories.set(category, []);
                categories.get(category).push(entry);
            });
        });
        const entryColumns = [plain('日期', 'date'), plain('发票', 'invoice_id'), plain('报关单', 'declaration_id'),
            plain('品牌', 'brand'), plain('类别', 'category'), plain('国家', 'country'),
            col('发票总额（不可相加）', r => value(r.invoice_amount) + ' ' + value(r.invoice_currency) + ' ' + value(r.invoice_basis)),
            col('净重', r => quantity(r.net_kg, 'KG')),
            col('扫描件状态', r => mappedValue({missing: '缺失', unverified: '未验证'}, r.scan_status)),
            col('Google Drive 来源', () => '未提供/待接入')];
        if (!categories.size) node(el, 'p', '未提供');
        categories.forEach((entries, category) => { heading(el, category); table(el, entryColumns, entries); });
        months.forEach(month => {
            heading(el, value(month.month) + ' · ' + value(month.direction));
            node(el, 'p', '月度净重：' + total(month.net_kg, 'KG'));
            table(el, [plain('币种', 'currency'), plain('计价基础', 'basis'),
                col('月度金额', r => total(r)), plain('状态', 'status')], month.amounts);
            table(el, entryColumns, month.entries);
        });
    }
    return {overview, documents, permits};
}));
