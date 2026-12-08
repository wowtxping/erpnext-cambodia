"use strict";
frappe.pages["shipping-documents"].on_page_load = function (wrapper) {
    const page = frappe.ui.make_app_page({ parent: wrapper, title: "进出口单据", single_column: true });
    const main = page.main[0];
    main.replaceChildren();
    const el = (tag, text, parent) => {
        const node = document.createElement(tag);
        if (text) node.textContent = text;
        parent.appendChild(node);
        return node;
    };
    const root = el("div", "", main);
    root.setAttribute("class", "container-fluid py-4");
    const nav = el("nav", "", root);
    nav.setAttribute("aria-label", "页面导航");
    [["船务总览", "shipping-overview"], ["进出口单据", "shipping-documents"], ["许可证与额度", "shipping-permits"], ["出货派车", "export-dispatch"]].forEach(([label, route]) => {
        const button = el("button", label, nav);
        button.setAttribute("type", "button");
        button.setAttribute("class", "btn btn-default btn-sm mr-2 mb-3");
        button.addEventListener("click", () => frappe.set_route(route));
    });
    const notice = el("p", "开发中，未接入数据", root);
    notice.setAttribute("class", "alert alert-warning");
    el("p", "此页面仅为结构占位，列表、筛选、汇总及提醒均未接入，不代表实际业务状态。", root);
    const section = (title, columns) => {
        const area = el("section", "", root);
        area.setAttribute("class", "card p-3 my-3");
        el("h2", title, area);
        const wrap = el("div", "", area);
        wrap.setAttribute("class", "table-responsive");
        const table = el("table", "", wrap);
        table.setAttribute("class", "table table-bordered");
        const header = el("tr", "", el("thead", "", table));
        columns.forEach(column => { const th = el("th", column, header); th.setAttribute("scope", "col"); });
        const row = el("tr", "", el("tbody", "", table));
        const empty = el("td", "开发中，数据未接入", row);
        empty.setAttribute("colspan", String(columns.length));
    };
    const filters = el("fieldset", "", root);
    filters.setAttribute("disabled", "disabled");
    el("legend", "筛选（未接入）", filters);
    [["开始日期", "date"], ["结束日期", "date"], ["方向", "text"], ["品牌", "text"], ["分类", "text"], ["国家", "text"]].forEach(([label, type]) => {
        const group = el("label", label + " ", filters);
        group.setAttribute("class", "mr-3 mb-2");
        const input = el("input", "", group);
        input.setAttribute("type", type);
        input.disabled = true;
    });
    section("进口单据列表", ["日期 / 单号", "品牌", "分类", "国家", "金额 / 币种 / 贸易术语", "净重 kg", "扫描件"]);
    section("出口单据列表", ["日期 / 单号", "品牌", "分类", "国家", "金额 / 币种 / 贸易术语", "净重 kg", "扫描件"]);
    el("p", "Google Drive 扫描件链接未接入。", root);
    section("月度汇总", ["月份", "方向", "币种 / 贸易术语", "金额", "净重 kg"]);
    section("进出口比较", ["月份", "方向", "币种 / 贸易术语", "金额", "净重 kg"]);
};
