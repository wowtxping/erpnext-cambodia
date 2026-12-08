/* 中转仓：筛选 → 发货 / 收货 → 织机 / 缝盘 / 后整 已外发明细（按组别分组的卡片） */
frappe.pages["transit-home"].on_page_load = function (wrapper) {
	const page = frappe.ui.make_app_page({
		parent: wrapper,
		title: __("中转仓 Transit Warehouse"),
		single_column: true,
	});
	wrapper.transit_board = new TransitBoard(page);
};

frappe.pages["transit-home"].on_page_show = function (wrapper) {
	if (wrapper.transit_board) wrapper.transit_board.load();
};

const TW_API = "transit_warehouse.api.";
const TW_STAGES = ["织机", "缝盘", "后整"];
const TW_STAGE_EN = { 织机: "Knitting", 缝盘: "Linking", 后整: "Finishing" };
const TW_STAGE_CLASS = { 织机: "knit", 缝盘: "link", 后整: "fin" };

function tw_esc(v) {
	return frappe.utils.escape_html(v == null ? "" : String(v));
}

function tw_int(v) {
	const n = parseInt(String(v == null ? "" : v).replace(/,/g, ""), 10);
	return isNaN(n) ? 0 : n;
}

function tw_short_dt(raw) {
	if (!raw) return "";
	const s = String(raw);
	return s.slice(5, 16).replace("T", " ");
}

function tw_now_local() {
	const d = new Date();
	const p = (n) => String(n).padStart(2, "0");
	return d.getFullYear() + "-" + p(d.getMonth() + 1) + "-" + p(d.getDate()) + "T" + p(d.getHours()) + ":" + p(d.getMinutes());
}

function tw_local_to_server(v) {
	if (!v) return "";
	return v.replace("T", " ") + (v.length === 16 ? ":00" : "");
}

function tw_inject_css() {
	if (document.getElementById("tw-css")) return;
	$('<style id="tw-css">').html(`
.tw-wrap { display: flex; flex-direction: column; gap: 12px; padding: 8px 2px 32px; }
.tw-filters { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; background: #fff; border: 1px solid #e2e8f0;
	border-radius: 14px; padding: 10px; }
.tw-filters .tw-f-style { flex: 1 1 220px; min-width: 0; height: 38px; font-size: 15px; }
.tw-f-btn { height: 38px; border-radius: 10px; border: 1px solid #cbd5e1; background: #fff; padding: 0 12px; font-size: 13.5px;
	font-weight: 600; color: #334155; white-space: nowrap; max-width: 100%; overflow: hidden; text-overflow: ellipsis; }
.tw-f-btn[aria-pressed="true"] { border-color: #2563eb; background: #eff6ff; color: #1d4ed8; }
.tw-seg { display: inline-flex; border: 1px solid #cbd5e1; border-radius: 10px; overflow: hidden; height: 38px; }
.tw-seg button { border: 0; background: #fff; padding: 0 12px; font-size: 13.5px; font-weight: 600; color: #475569; }
.tw-seg button + button { border-left: 1px solid #cbd5e1; }
.tw-seg button.active { background: #1e293b; color: #fff; }
.tw-f-reset { height: 38px; border: 0; background: transparent; color: #64748b; font-size: 13px; padding: 0 6px; }
/* 发货 / 收货 / 收片 三个按钮：电脑上和下面织机 / 缝盘 / 后整三栏同宽（gap 同 .tw-board），平板上和三个分类按钮同宽（gap 同 .tw-tabs） */
.tw-actions { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 12px; }
.tw-act { display: flex; align-items: center; gap: 12px; min-height: 72px; border-radius: 16px; border: 0; color: #fff; padding: 12px 16px;
	text-align: left; box-shadow: 0 2px 6px rgba(15,23,42,0.12); transition: transform .1s; }
.tw-act:active { transform: scale(0.98); }
.tw-act.send { background: linear-gradient(135deg, #2563eb, #4f46e5); }
.tw-act.recv { background: linear-gradient(135deg, #059669, #0d9488); }
.tw-act.piece { background: linear-gradient(135deg, #d97706, #ea580c); }
.tw-act[disabled] { opacity: .45; }
.tw-act-icon { width: 42px; height: 42px; border-radius: 12px; background: rgba(255,255,255,.2); display: flex; align-items: center;
	justify-content: center; flex-shrink: 0; }
.tw-act-title { font-size: 19px; font-weight: 800; line-height: 1.2; }
.tw-act-sub { font-size: 12px; opacity: .85; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.tw-act-text { min-width: 0; }
.tw-tabs { display: none; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 8px; }
.tw-tab { border: 1px solid #cbd5e1; background: #fff; border-radius: 12px; min-height: 54px; padding: 6px 4px; font-weight: 700;
	font-size: 15px; color: #334155; display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 2px; }
.tw-tab small { font-size: 11.5px; font-weight: 600; color: #64748b; }
.tw-tab.active.knit { background: #2563eb; border-color: #2563eb; color: #fff; }
.tw-tab.active.link { background: #7c3aed; border-color: #7c3aed; color: #fff; }
.tw-tab.active.fin { background: #0d9488; border-color: #0d9488; color: #fff; }
.tw-tab.active small { color: rgba(255,255,255,.88); }
.tw-board { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 12px; align-items: start; }
.tw-area { background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 16px; overflow: hidden; min-width: 0; }
.tw-area-head { padding: 10px 14px; color: #fff; display: flex; justify-content: space-between; align-items: baseline; gap: 8px; }
.tw-area.knit .tw-area-head { background: #2563eb; }
.tw-area.link .tw-area-head { background: #7c3aed; }
.tw-area.fin .tw-area-head { background: #0d9488; }
.tw-area-title { font-size: 17px; font-weight: 800; }
.tw-area-title small { font-size: 12px; font-weight: 600; opacity: .8; margin-left: 4px; }
.tw-area-sum { font-size: 12px; opacity: .92; white-space: nowrap; font-variant-numeric: tabular-nums; }
.tw-area-body { padding: 10px; display: flex; flex-direction: column; gap: 12px; }
.tw-empty { color: #94a3b8; text-align: center; padding: 22px 8px; font-size: 13px; }
.tw-truncated { margin: 0 0 10px; padding: 8px 12px; border-radius: 8px; background: #fff7e6; color: #8a5a00; font-size: 13px; }
.tw-truncated small { display: block; font-size: 11.5px; opacity: .85; }
.tw-group-head { display: flex; align-items: center; justify-content: space-between; gap: 8px; margin-bottom: 6px; }
.tw-group-chip { display: inline-flex; align-items: center; gap: 6px; font-weight: 800; font-size: 14px; color: #0f172a; }
.tw-group-chip b { display: inline-flex; min-width: 30px; height: 26px; padding: 0 8px; border-radius: 8px; background: #1e293b;
	color: #fff; align-items: center; justify-content: center; font-size: 13.5px; }
.tw-group-sum { font-size: 12px; color: #475569; white-space: nowrap; font-variant-numeric: tabular-nums; }
.tw-group-sum .owed { color: #dc2626; font-weight: 700; }
.tw-cards { display: flex; flex-direction: column; gap: 8px; }
.tw-card { background: #fff; border: 1px solid #e2e8f0; border-radius: 12px; padding: 10px 12px; cursor: pointer;
	box-shadow: 0 1px 2px rgba(15,23,42,.05); transition: border-color .15s, transform .1s; min-width: 0; }
.tw-card:hover { border-color: #94a3b8; }
.tw-card:active { transform: scale(.99); }
.tw-card-top { display: flex; justify-content: space-between; align-items: center; gap: 8px; min-width: 0; }
.tw-card-style { font-size: 15px; font-weight: 800; color: #0f172a; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; min-width: 0; }
.tw-card-proc { flex-shrink: 0; font-size: 12px; font-weight: 700; padding: 2px 8px; border-radius: 999px; background: #f1f5f9; color: #334155; }
.tw-card-meta { font-size: 11.5px; color: #64748b; margin-top: 2px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap;
	font-variant-numeric: tabular-nums; }
.tw-stats { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 6px; margin-top: 8px; }
.tw-stat { background: #f8fafc; border-radius: 8px; padding: 4px 6px; text-align: center; min-width: 0; }
.tw-stat label { display: block; margin: 0; font-size: 11px; color: #64748b; font-weight: 600; }
.tw-stat b { display: block; font-size: 16px; font-weight: 800; color: #0f172a; font-variant-numeric: tabular-nums; }
.tw-stat.owed b { color: #dc2626; }
.tw-stat.done b { color: #16a34a; }
.tw-bar { height: 4px; border-radius: 4px; background: #e2e8f0; margin-top: 8px; overflow: hidden; }
.tw-bar span { display: block; height: 100%; background: #16a34a; }
.tw-loading { color: #64748b; text-align: center; padding: 30px 0; }
/* dialogs */
.tw-dlg-search { height: 44px; font-size: 16px; margin-bottom: 8px; }
/* 收货：款号搜索框上方的 织机/缝盘/后整 · 组别 · 工序 筛选 */
.tw-recv-filters { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; margin-bottom: 8px; }
.tw-recv-filters .tw-seg button { padding: 0 16px; }
.tw-results { max-height: 260px; overflow: auto; border-radius: 10px; }
.tw-result { display: block; width: 100%; text-align: left; padding: 10px 12px; border: 0; border-bottom: 1px solid #e2e8f0; background: #fff; }
.tw-result.active { background: #eef4ff; }
.tw-order-head { display: flex; flex-wrap: wrap; align-items: baseline; gap: 4px 10px; padding: 10px 12px; background: #f1f5f9;
	border-radius: 12px; margin: 6px 0 8px; }
.tw-order-head b { font-size: 18px; color: #0f172a; }
.tw-order-head span { color: #475569; font-size: 13px; }
.tw-matrix-wrap { overflow-x: auto; margin-top: 8px; border: 1px solid #e2e8f0; border-radius: 10px; }
.tw-matrix { width: 100%; border-collapse: collapse; font-size: 12.5px; font-variant-numeric: tabular-nums; }
.tw-matrix th, .tw-matrix td { border-bottom: 1px solid #e2e8f0; padding: 5px 7px; text-align: right; white-space: nowrap; }
.tw-matrix th { background: #f8fafc; color: #475569; font-weight: 700; }
.tw-matrix .l { text-align: left; }
.tw-matrix tfoot td { font-weight: 800; background: #f8fafc; }
.tw-matrix input { width: 58px; height: 30px; text-align: right; border: 1px solid #cbd5e1; border-radius: 6px; padding: 0 5px; font-size: 14px; }
.tw-matrix .hint { display: block; font-size: 10.5px; color: #94a3b8; }
.tw-section-title { font-weight: 800; font-size: 15px; color: #0f172a; margin: 14px 0 8px; display: flex; align-items: center; gap: 8px; }
.tw-step-no { display: inline-flex; width: 22px; height: 22px; border-radius: 50%; background: #1e293b; color: #fff; font-size: 12px;
	align-items: center; justify-content: center; flex-shrink: 0; }
.tw-step-big { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 10px; }
.tw-step-big button { min-height: 76px; border-radius: 14px; border: 1px solid #cbd5e1; background: #fff; font-weight: 800; font-size: 20px; color: #334155;
	display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 2px; }
.tw-step-big button small { font-size: 12px; font-weight: 600; color: #94a3b8; }
.tw-step-big button.knit { border-top: 4px solid #2563eb; }
.tw-step-big button.link { border-top: 4px solid #7c3aed; }
.tw-step-big button.fin { border-top: 4px solid #0d9488; }
.tw-picked { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; margin-bottom: 4px; }
.tw-picked-chip { display: inline-flex; align-items: center; gap: 6px; border: 0; border-radius: 10px; padding: 6px 12px; font-size: 15px; font-weight: 800; color: #fff; }
.tw-picked-chip.knit { background: #2563eb; } .tw-picked-chip.link { background: #7c3aed; } .tw-picked-chip.fin { background: #0d9488; }
.tw-picked-chip.grp { background: #1e293b; }
.tw-picked-chip small { font-weight: 600; opacity: .8; font-size: 11.5px; }
.tw-table { border: 1px solid #e2e8f0; border-radius: 12px; overflow: hidden; background: #fff; }
.tw-row { display: grid; grid-template-columns: minmax(0, 1.7fr) minmax(0, 1fr) 90px 120px 40px; gap: 8px; align-items: center; padding: 8px 10px;
	border-bottom: 1px solid #f1f5f9; }
.tw-row.head { background: #f8fafc; font-size: 12.5px; font-weight: 700; color: #475569; padding-top: 7px; padding-bottom: 7px; }
.tw-row .num { text-align: right; font-variant-numeric: tabular-nums; }
.tw-cell-btn { width: 100%; min-width: 0; height: 40px; border: 1px solid #cbd5e1; border-radius: 8px; background: #fff; padding: 0 10px; text-align: left;
	font-size: 15px; font-weight: 700; color: #0f172a; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.tw-cell-btn.empty { color: #94a3b8; font-weight: 600; font-size: 13.5px; border-style: dashed; }
.tw-cell-sub { display: block; font-size: 11px; color: #94a3b8; font-weight: 500; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.tw-order-qty { font-size: 15px; font-weight: 700; color: #475569; }
.tw-row .tw-qty { height: 40px; font-size: 16px; font-weight: 700; text-align: right; }
.tw-row-del { height: 40px; width: 40px; border: 1px solid #fecaca; border-radius: 8px; background: #fff; color: #dc2626; font-size: 18px; }
.tw-row .lbl { display: none; }
.tw-add-line { width: 100%; border: 1px dashed #93c5fd; color: #1d4ed8; background: #eff6ff; border-radius: 10px; min-height: 42px; font-weight: 700; margin-top: 8px; }
/* 外发单：左「添加款」右「添加行」；添加行 = 同一款下面按颜色分行（颜色 / 包数 / 件数），外发数量自动合计 */
.tw-add-btns { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 8px; }
.tw-add-line.sub { border-color: #86efac; color: #15803d; background: #f0fdf4; }
.tw-line { border-bottom: 1px solid #f1f5f9; }
.tw-line > .tw-row { border-bottom: 0; }
.tw-subrows:empty { display: none; }
.tw-subrows { padding: 0 10px 8px; }
.tw-sub { display: grid; grid-template-columns: minmax(0, 2.7fr) 90px 120px 40px; gap: 8px; align-items: center; margin-top: 6px; }
.tw-sub .c-color { display: flex; align-items: center; gap: 6px; min-width: 0; }
.tw-sub .c-color::before { content: "└"; color: #94a3b8; font-weight: 700; padding-left: 8px; }
.tw-sub input { height: 38px; font-size: 15px; }
.tw-sub .tw-sub-pk, .tw-sub .tw-sub-qty { text-align: right; font-weight: 700; }
.tw-sub .lbl { display: none; }
.tw-sub-head { font-size: 11.5px; font-weight: 700; color: #94a3b8; margin-top: 2px; }
.tw-sub-head .num { text-align: right; padding-right: 12px; } .tw-sub-head .c-color::before { visibility: hidden; }
.tw-sub-del { height: 38px; width: 40px; border: 0; border-radius: 8px; background: #fef2f2; color: #dc2626; font-size: 18px; }
.tw-row .tw-qty[readonly] { background: #f0fdf4; border-color: #86efac; color: #15803d; }
.tw-sub-sum { font-size: 11.5px; color: #15803d; font-weight: 600; text-align: right; }
.tw-recv-colors { margin-top: 10px; border: 1px solid #e2e8f0; border-radius: 12px; overflow: hidden; }
.tw-rc-row { display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 1.3fr) 110px; gap: 8px; align-items: center; padding: 8px 10px; border-bottom: 1px solid #f1f5f9; }
.tw-rc-row:last-child { border-bottom: 0; }
.tw-rc-row.head { background: #f8fafc; font-size: 12px; font-weight: 700; color: #475569; padding-top: 6px; padding-bottom: 6px; }
.tw-rc-row b { font-size: 15px; } .tw-rc-row small { color: #64748b; font-variant-numeric: tabular-nums; }
.tw-rc-row input { height: 40px; font-size: 16px; font-weight: 700; text-align: right; }
.tw-rc-row.done { opacity: .5; }
.tw-total { text-align: right; font-size: 13.5px; color: #334155; margin-top: 6px; font-variant-numeric: tabular-nums; }
.tw-total b { font-size: 16px; }
.tw-grp-hits { display: flex; flex-wrap: wrap; gap: 8px; min-height: 48px; }
.tw-grp-hit { min-width: 64px; height: 48px; padding: 0 14px; border-radius: 10px; border: 1px solid #cbd5e1; background: #fff; font-size: 17px; font-weight: 800; color: #0f172a; }
.tw-grp-hit.exact { background: #1e293b; border-color: #1e293b; color: #fff; }
.tw-grp-tip { color: #94a3b8; font-size: 13px; padding: 12px 2px; }
.tw-card-tags { display: inline-flex; gap: 4px; flex-shrink: 0; align-items: center; }
.tw-sign-pill { font-size: 11.5px; font-weight: 800; padding: 2px 7px; border-radius: 999px; }
.tw-sign-pill.go { background: #fef3c7; color: #92400e; }
.tw-sign-pill.ok { background: #dcfce7; color: #15803d; }
.tw-ship-list { margin-top: 14px; background: #f4f6f8; border-radius: 10px; padding: 8px; }
.tw-ship-head { font-size: 12.5px; font-weight: 700; color: #475569; margin: 2px 2px 6px; }
.tw-ship-card { display: flex; justify-content: space-between; align-items: center; gap: 8px; width: 100%; text-align: left; background: #fff;
	border: 1px solid #e2e8f0; border-radius: 10px; padding: 9px 11px; margin-bottom: 6px; }
.tw-ship-card b { font-size: 14px; }
.tw-ship-card small { color: #64748b; display: block; font-size: 12px; }
.tw-doc-bar { display: flex; align-items: center; gap: 8px; margin-bottom: 8px; font-size: 13px; color: #475569; }
.tw-doc-bar .pill { padding: 2px 9px; border-radius: 999px; font-weight: 800; font-size: 12px; background: #f1f5f9; color: #334155; }
.tw-doc-bar .pill.dirty { background: #fef3c7; color: #92400e; }
.tw-doc-bar .pill.saved { background: #dbeafe; color: #1d4ed8; }
.tw-sig-sum { background: #f8fafc; border-radius: 10px; padding: 10px 12px; font-size: 14px; margin-bottom: 10px; }
.tw-qr-panel { text-align: center; }
.tw-qr-panel .st { display: inline-block; padding: 4px 12px; border-radius: 999px; background: #fef3c7; color: #92400e; font-weight: 800; margin-bottom: 8px; }
.tw-qr-meta { font-size: 12.5px; color: #64748b; margin-top: 8px; }
.tw-proc-list { display: flex; flex-direction: column; max-height: 48vh; overflow: auto; border-radius: 10px; }
.tw-proc-item { display: flex; justify-content: space-between; align-items: center; width: 100%; text-align: left; border: 0; border-bottom: 1px solid #f1f5f9;
	background: #fff; padding: 12px; font-size: 15.5px; font-weight: 600; }
.tw-proc-item.active { background: #eef4ff; color: #1d4ed8; }
.tw-proc-item small { color: #94a3b8; font-weight: 500; }
.tw-proc-item.add { color: #1d4ed8; font-weight: 800; }
.tw-meta-row { display: grid; grid-template-columns: 220px minmax(0, 1fr); gap: 8px; margin-top: 10px; }
.tw-meta-row.tw-meta-3 { grid-template-columns: 220px 220px; }
.tw-meta-row label { display: block; font-size: 12px; color: #64748b; margin-bottom: 3px; font-weight: 600; }
.tw-recv-stats { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 6px; margin: 8px 0; }
.tw-recv-qty { display: flex; gap: 8px; align-items: end; }
.tw-recv-qty .form-control { height: 44px; font-size: 18px; font-weight: 700; max-width: 180px; }
.tw-history { margin-top: 10px; font-size: 12.5px; color: #475569; }
.tw-history div { padding: 4px 0; border-bottom: 1px dashed #e2e8f0; font-variant-numeric: tabular-nums; }
.tw-pick-grid { display: flex; flex-direction: column; gap: 8px; }
.tw-pick-row { display: grid; gap: 6px; }
.tw-pick-row button { min-height: 46px; min-width: 0; padding: 0 2px; font-size: 14px; font-weight: 600; }
.tw-check-list { display: flex; flex-direction: column; gap: 4px; max-height: 50vh; overflow: auto; }
.tw-check-list label { display: flex; align-items: center; gap: 8px; padding: 8px 6px; border-bottom: 1px solid #f1f5f9; margin: 0; font-size: 14.5px; }
.tw-fac { background: #fff; border: 1px solid #e2e8f0; border-radius: 14px; padding: 14px; margin-bottom: 14px; }
.tw-fac-head { display: flex; justify-content: space-between; align-items: center; gap: 10px; flex-wrap: wrap; margin-bottom: 10px; }
.tw-fac-title { font-size: 18px; font-weight: 800; color: #0f172a; }
.tw-fac-title small { display: block; font-size: 12.5px; font-weight: 600; color: #64748b; }
.tw-photos { display: flex; gap: 10px; flex-wrap: wrap; }
.tw-photo { position: relative; width: 96px; height: 96px; border-radius: 12px; border: 1.5px dashed #cbd5e1; background: #f8fafc;
	display: flex; align-items: center; justify-content: center; flex-direction: column; color: #64748b; font-size: 12px; font-weight: 600;
	overflow: hidden; cursor: pointer; padding: 0; }
.tw-photo.has { border: 1px solid #e2e8f0; background: #fff; }
.tw-photo img { width: 100%; height: 100%; object-fit: cover; display: block; }
.tw-photo .plus { font-size: 26px; line-height: 1; font-weight: 400; margin-bottom: 4px; }
.tw-photo .x { position: absolute; top: 4px; right: 4px; width: 24px; height: 24px; border-radius: 999px; border: 0; background: rgba(15,23,42,.72);
	color: #fff; font-size: 15px; line-height: 24px; text-align: center; padding: 0; }
.tw-photo.busy::after { content: attr(data-msg); position: absolute; inset: 0; background: rgba(255,255,255,.86); display: flex;
	align-items: center; justify-content: center; font-size: 12px; color: #1d4ed8; }
.tw-photo-label { display: block; font-size: 12px; color: #64748b; margin: 12px 0 4px; font-weight: 600; }
.tw-thumbs { display: flex; gap: 6px; flex-wrap: wrap; }
.tw-thumbs a { width: 56px; height: 56px; border-radius: 8px; overflow: hidden; border: 1px solid #e2e8f0; display: block; }
.tw-thumbs img { width: 100%; height: 100%; object-fit: cover; }
.tw-xfer-tag { font-size: 11.5px; font-weight: 800; padding: 2px 7px; border-radius: 999px; background: #ede9fe; color: #6d28d9; white-space: nowrap; }
.tw-card-xfer { font-size: 12px; color: #6d28d9; font-weight: 700; margin-top: 4px; }
.tw-fac-actions { display: flex; flex-wrap: wrap; justify-content: flex-end; gap: 8px; margin: 10px 0 2px; }
.tw-fac-stats { border: 1px solid #cbd5e1; border-radius: 10px; background: #fff; color: #0f766e; font-weight: 800; font-size: 15px; padding: 10px 14px; min-height: 44px; }
.tw-fac-xfer { border: 0; border-radius: 10px; background: #7c3aed; color: #fff; font-weight: 800; font-size: 15px; padding: 10px 16px; min-height: 44px; }
.tw-fac-xfer:disabled { background: #c4b5fd; }
.tw-xfer-src { display: flex; flex-wrap: wrap; gap: 8px; margin-bottom: 8px; }
.tw-xfer-src button { border: 1px solid #cbd5e1; background: #fff; border-radius: 10px; padding: 8px 12px; font-weight: 700; }
.tw-xfer-src button.active { border-color: #7c3aed; background: #f5f3ff; color: #6d28d9; }
.tw-xfer-row { display: grid; grid-template-columns: minmax(0, 1fr) 110px; gap: 10px; align-items: center; padding: 8px 0; border-bottom: 1px dashed #e2e8f0; }
.tw-xfer-row .s { font-weight: 800; }
.tw-xfer-row .m { font-size: 12px; color: #64748b; }
.tw-xfer-row .m b { color: #dc2626; }
.tw-xfer-row input { height: 40px; text-align: right; font-size: 16px; }
.tw-fac-seg { display: inline-grid; grid-template-columns: repeat(3, minmax(0, 1fr)); background: #f1f5f9; border-radius: 10px; padding: 3px; }
.tw-fac-seg button { border: 0; background: transparent; padding: 7px 14px; border-radius: 8px; font-weight: 700; color: #475569; }
.tw-fac-seg button.active { background: #fff; color: #0f172a; box-shadow: 0 1px 2px rgba(15,23,42,.12); }
.tw-fac-list { display: grid; grid-template-columns: repeat(auto-fill, minmax(300px, 1fr)); gap: 10px; }
.tw-fac-card { border: 1px solid #e2e8f0; border-radius: 12px; padding: 12px; background: #fff; display: flex; flex-direction: column; gap: 6px; min-width: 0; }
.tw-fac-card .top { display: flex; justify-content: space-between; align-items: center; gap: 8px; }
.tw-fac-card .no { font-weight: 800; font-size: 15px; }
.tw-fac-card .meta { font-size: 12.5px; color: #64748b; }
.tw-fac-card table { width: 100%; font-size: 13.5px; }
.tw-fac-card td { padding: 3px 0; border-bottom: 1px dashed #eef2f7; }
.tw-fac-card td.q { text-align: right; font-weight: 700; font-variant-numeric: tabular-nums; }
.tw-fac-card .tot { display: flex; justify-content: space-between; font-weight: 800; }
.tw-fac-sign { min-height: 46px; border: 0; border-radius: 10px; background: #059669; color: #fff; font-size: 16px; font-weight: 800; }
.tw-fac-done { font-size: 13px; color: #15803d; font-weight: 700; }
/* 收片（国内来片） */
.tw-pc-note { font-size: 12.5px; color: #b45309; background: #fffbeb; border: 1px solid #fde68a; border-radius: 10px; padding: 6px 10px; margin-bottom: 8px; }
.tw-pc-draft { display: inline-block; font-size: 11.5px; font-weight: 700; color: #b45309; background: #fffbeb; border: 1px solid #fde68a; border-radius: 6px; padding: 0 6px; margin-left: 4px; vertical-align: 1px; }
.tw-pc-head, .tw-pc-row { display: grid; grid-template-columns: 128px 128px minmax(0, 1fr) 110px 40px; gap: 8px; align-items: center; }
.tw-pc-head { font-size: 12px; color: #64748b; font-weight: 700; padding: 0 2px 4px; }
.tw-pc-row { background: #fff; border: 1px solid #e2e8f0; border-radius: 12px; padding: 8px; margin-bottom: 8px; row-gap: 8px; }
.tw-pc-row .tw-seg { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); width: 100%; height: 42px; }
.tw-pc-row .tw-seg button { padding: 0 4px; font-size: 14.5px; }
.tw-pc-row .tw-seg button.active.jtl { background: #2563eb; } .tw-pc-row .tw-seg button.active.cn { background: #dc2626; }
.tw-pc-row .tw-seg button.active.k1 { background: #7c3aed; } .tw-pc-row .tw-seg button.active.k2 { background: #0d9488; }
.tw-pc-row input { height: 42px; font-size: 15px; }
.tw-pc-row .c-qty input { font-weight: 800; text-align: right; }
.tw-pc-del { width: 40px; height: 42px; border: 0; border-radius: 10px; background: #fef2f2; color: #dc2626; font-size: 20px; line-height: 1; }
.tw-pc-del[disabled] { opacity: .3; }
.tw-pc-recent .tw-ship-card { cursor: pointer; }
.tw-pc-recent .lines { font-size: 12px; color: #475569; margin-top: 2px; }
@media (max-width: 991px) {
	.tw-tabs { display: grid; }
	.tw-actions { gap: 8px; }
	.tw-board { grid-template-columns: minmax(0, 1fr); }
	.tw-board .tw-area { display: none; }
	.tw-board .tw-area.show { display: block; }
	/* 手机：区域标题由上方按钮代替，这里只留一行合计（发 / 收 / 欠，随日期筛选重算） */
	.tw-board .tw-area.knit .tw-area-head, .tw-board .tw-area.link .tw-area-head, .tw-board .tw-area.fin .tw-area-head {
		background: #f1f5f9; color: #334155; border-radius: 10px; padding: 8px 12px; margin-bottom: 8px; }
	.tw-board .tw-area-head .tw-area-title { font-size: 14px; }
	.tw-board .tw-area-head .tw-area-title small { display: none; }
	.tw-board .tw-area-sum { font-size: 13px; font-weight: 700; opacity: 1; }
	.tw-board .tw-area { background: transparent; border: 0; }
	.tw-board .tw-area-body { padding: 0; }
}
@media (max-width: 640px) {
	.tw-filters { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); }
	.tw-filters .tw-f-style { grid-column: 1 / -1; }
	.tw-filters .tw-seg { grid-column: 1 / -1; display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); }
	.tw-f-btn { width: 100%; }
	.tw-f-reset { grid-column: 1 / -1; height: 22px; justify-self: end; }
	.tw-recv-filters { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); }
	.tw-recv-filters .tw-seg { grid-column: 1 / -1; display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); }
	/* 手机：三个按钮仍和下面三个分类按钮同宽，图标在上、文字在下 */
	.tw-act { flex-direction: column; justify-content: center; text-align: center; min-height: 86px; padding: 8px 4px; gap: 4px; border-radius: 14px; }
	.tw-act-icon { width: 32px; height: 32px; border-radius: 10px; }
	.tw-act-icon svg { width: 19px; height: 19px; }
	.tw-act-title { font-size: 16.5px; }
	.tw-act-sub { font-size: 11px; white-space: normal; }
	.tw-act-sub .en { display: none; }
	.tw-pc-row { grid-template-columns: minmax(0, 1fr) minmax(0, 1fr) 40px; grid-template-areas: "grp kind del" "color qty qty"; }
	.tw-pc-row > .c-grp { grid-area: grp; } .tw-pc-row > .c-kind { grid-area: kind; } .tw-pc-row > .c-del { grid-area: del; }
	.tw-pc-row > .c-color { grid-area: color; } .tw-pc-row > .c-qty { grid-area: qty; }
	.tw-pc-head { display: none; }
	.tw-step-big button { min-height: 64px; font-size: 18px; }
	.tw-row.head { display: none; }
	.tw-row { grid-template-columns: minmax(0, 1fr) minmax(0, 1fr) 40px; grid-template-areas: "style proc del" "oq qty qty"; row-gap: 6px; }
	.tw-row > .c-style { grid-area: style; } .tw-row > .c-proc { grid-area: proc; } .tw-row > .c-del { grid-area: del; }
	.tw-row > .c-oq { grid-area: oq; text-align: left; } .tw-row > .c-qty { grid-area: qty; }
	.tw-row .lbl { display: inline; font-size: 12px; color: #94a3b8; font-weight: 600; margin-right: 4px; white-space: nowrap; }
	.tw-row > .c-qty { display: flex; align-items: center; gap: 6px; }
	.tw-subrows { padding: 0 8px 8px; }
	.tw-sub { grid-template-columns: minmax(0, 1fr) minmax(0, 1fr) 40px; grid-template-areas: "color color del" "pk qty qty"; row-gap: 6px;
		background: #f8fafc; border-radius: 10px; padding: 6px; }
	.tw-sub > .c-color { grid-area: color; } .tw-sub > .c-pk { grid-area: pk; } .tw-sub > .c-qty { grid-area: qty; } .tw-sub > .c-del { grid-area: del; }
	.tw-sub > .c-pk, .tw-sub > .c-qty { display: flex; align-items: center; gap: 6px; }
	.tw-sub-head { display: none; }
	.tw-sub .lbl { display: inline; font-size: 12px; color: #94a3b8; font-weight: 600; white-space: nowrap; }
	.tw-rc-row { grid-template-columns: minmax(0, 1fr) 100px; }
	.tw-rc-row .c-info { grid-column: 1; } .tw-rc-row .c-in { grid-column: 2; grid-row: 1 / span 2; }
	.tw-rc-row.head { display: none; }
	.tw-meta-row { grid-template-columns: minmax(0, 1fr); }
	.tw-meta-row.tw-meta-3 { grid-template-columns: minmax(0, 1fr) minmax(0, 1fr); }
}
`).appendTo("head");
}

const TW_ICON_SEND = '<svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M1 3h15v13H1z"/><path d="M16 8h4l3 3v5h-7z"/><circle cx="5.5" cy="18.5" r="2.5"/><circle cx="18.5" cy="18.5" r="2.5"/></svg>';
const TW_ICON_RECV = '<svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M21 8v13H3V8"/><path d="M1 3h22v5H1z"/><path d="M10 12h4"/></svg>';
const TW_ICON_PIECE = '<svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M21 16V8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73l7 4a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16z"/><path d="M3.27 6.96 12 12.01l8.73-5.05"/><path d="M12 22.08V12"/></svg>';

class TransitBoard {
	constructor(page) {
		tw_inject_css();
		this.page = page;
		this.filters = this.defaultFilters();
		this.sort = "desc";
		this.activeStage = TW_STAGES[0];
		this.data = null;
		this.groupRows = null;
		this.seq = 0;
		this.access = null;
		this.$fac = $('<div class="tw-fac-host"></div>').appendTo(page.body);
		page.set_secondary_action(__("刷新"), () => this.load(), "refresh");
		this.init();
	}

	async init() {
		try {
			this.access = await frappe.xcall(TW_API + "get_my_access");
		} catch (e) {
			this.access = { staff: true, factory_receiver: false, factories: [] };
		}
		if (this.access.factory_receiver) this.factory = new TransitFactoryPanel(this.$fac);
		if (this.access.staff) {
			this.render();
			this.page.add_menu_item(__("数据看板（按组别 / 款号 / 工序汇总）"), () => frappe.set_route("transit-stats"));
			this.page.add_menu_item(__("发货单（每车）列表"), () => frappe.set_route("List", "Transit Shipment"));
			this.page.add_menu_item(__("外发单（每条）列表"), () => frappe.set_route("List", "Transit Dispatch"));
			this.page.add_menu_item(__("收货单列表"), () => frappe.set_route("List", "Transit Receipt"));
			this.page.add_menu_item(__("收片单（国内来片）列表"), () => frappe.set_route("List", "Transit Piece Arrival"));
			this.page.add_menu_item(__("工序管理"), () => frappe.set_route("List", "Transit Process"));
			this.page.add_menu_item(__("分厂和收货员"), () => frappe.set_route("List", "Transit Factory"));
		}
		this.load();
	}

	defaultFilters() {
		return { style: "", work_groups: [], processes: [], status: "open", period: "", from_date: "", to_date: "" };
	}

	render() {
		const $w = $('<div class="tw-wrap"></div>').appendTo(this.page.body);
		$w.html(`
			<div class="tw-filters">
				<input type="search" class="form-control tw-f-style" placeholder="${__("搜索款号 / 生产单号")}">
				<button type="button" class="tw-f-btn tw-f-group" aria-pressed="false">${__("组别")}</button>
				<button type="button" class="tw-f-btn tw-f-process" aria-pressed="false">${__("工序")}</button>
				<div class="tw-seg tw-f-period">
					<button type="button" data-v="today">${__("今天")}</button>
					<button type="button" data-v="week">${__("本周")}</button>
					<button type="button" data-v="month">${__("本月")}</button>
				</div>
				<button type="button" class="tw-f-btn tw-f-date" aria-pressed="false">${__("发出日期")}</button>
				<button type="button" class="tw-f-btn tw-f-sort" aria-pressed="false"></button>
				<div class="tw-seg tw-f-status">
					<button type="button" data-v="open">${__("有欠数")}</button>
					<button type="button" data-v="done">${__("已收齐")}</button>
					<button type="button" data-v="all">${__("全部")}</button>
				</div>
				<button type="button" class="tw-f-reset">${__("重置")}</button>
				<button type="button" class="tw-f-btn tw-f-stats">${__("数据看板")} →</button>
			</div>
			<div class="tw-actions">
				<button type="button" class="tw-act send"><span class="tw-act-icon">${TW_ICON_SEND}</span>
					<span class="tw-act-text"><div class="tw-act-title">${__("发货")}</div><div class="tw-act-sub"><span class="en">Send out · </span>外发到组别</div></span></button>
				<button type="button" class="tw-act recv"><span class="tw-act-icon">${TW_ICON_RECV}</span>
					<span class="tw-act-text"><div class="tw-act-title">${__("收货")}</div><div class="tw-act-sub"><span class="en">Receive · </span>从组别收回</div></span></button>
				<button type="button" class="tw-act piece"><span class="tw-act-icon">${TW_ICON_PIECE}</span>
					<span class="tw-act-text"><div class="tw-act-title">${__("收片")}</div><div class="tw-act-sub"><span class="en">Pieces in · </span>国内来片</div></span></button>
			</div>
			<div class="tw-tabs">${TW_STAGES.map((s) => `<button type="button" class="tw-tab ${TW_STAGE_CLASS[s]}" data-stage="${s}">${s}<small>-</small></button>`).join("")}</div>
			<div class="tw-board"><div class="tw-loading">${__("加载中…")}</div></div>
		`);
		this.$w = $w;
		this.$board = $w.find(".tw-board");
		let timer;
		$w.on("input", ".tw-f-style", (e) => {
			clearTimeout(timer);
			timer = setTimeout(() => { this.filters.style = e.target.value.trim(); this.load(); }, 300);
		});
		$w.on("click", ".tw-f-status button", (e) => { this.filters.status = $(e.currentTarget).attr("data-v"); this.load(); });
		$w.on("click", ".tw-f-group", () => this.pickGroupFilter());
		$w.on("click", ".tw-f-process", () => this.pickProcessFilter());
		$w.on("click", ".tw-f-date", () => this.pickDateFilter());
		$w.on("click", ".tw-f-period button", (e) => {
			const v = $(e.currentTarget).attr("data-v");
			// 再点一次取消；快捷范围和自定义日期只用一个
			this.filters.period = this.filters.period === v ? "" : v;
			this.filters.from_date = ""; this.filters.to_date = "";
			this.load();
		});
		$w.on("click", ".tw-f-sort", () => { this.sort = this.sort === "desc" ? "asc" : "desc"; this.load(); });
		$w.on("click", ".tw-f-reset", () => { this.filters = this.defaultFilters(); this.sort = "desc"; $w.find(".tw-f-style").val(""); this.load(); });
		$w.on("click", ".tw-f-stats", () => frappe.set_route("transit-stats"));
		$w.on("click", ".tw-act.send", () => new TransitDispatchDialog(this).show());
		$w.on("click", ".tw-act.recv", () => new TransitReceiveDialog(this).show());
		$w.on("click", ".tw-act.piece", () => new TransitPieceDialog(this).show());
		$w.on("click", ".tw-tab", (e) => { this.activeStage = $(e.currentTarget).attr("data-stage"); this.paintTabs(); });
		$w.on("click", ".tw-card", (e) => {
			const name = $(e.currentTarget).attr("data-name");
			if (this.data && this.data.can_receive) new TransitReceiveDialog(this, name).show();
			else frappe.set_route("Form", "Transit Dispatch", name);
		});
		this.paintFilters();
	}

	paintFilters() {
		const f = this.filters;
		const $w = this.$w;
		$w.find(".tw-f-status button").each(function () { $(this).toggleClass("active", $(this).attr("data-v") === f.status); });
		$w.find(".tw-f-group").attr("aria-pressed", String(!!f.work_groups.length))
			.text(f.work_groups.length ? __("组别") + "：" + f.work_groups.join("、") : __("组别"));
		$w.find(".tw-f-process").attr("aria-pressed", String(!!f.processes.length))
			.text(f.processes.length ? __("工序") + "：" + f.processes.join("、") : __("工序"));
		$w.find(".tw-f-period button").each(function () { $(this).toggleClass("active", $(this).attr("data-v") === f.period); });
		const range = f.period && this.data && this.data.range && this.data.range.period === f.period ? this.data.range : f;
		const a = range.from_date || "", b = range.to_date || "";
		const label = !a && !b ? __("发出日期") : a === b ? a.slice(5) : (a ? a.slice(5) : "…") + " ~ " + (b ? b.slice(5) : "…");
		$w.find(".tw-f-date").attr("aria-pressed", String(!!(a || b))).text(label);
		$w.find(".tw-f-sort").text(this.sort === "desc" ? __("发出时间 新→旧") : __("发出时间 旧→新"))
			.attr("aria-pressed", String(this.sort !== "desc"));
	}

	paintTabs() {
		const areas = (this.data && this.data.areas) || [];
		this.$w.find(".tw-tab").each((_, el) => {
			const stage = $(el).attr("data-stage");
			const area = areas.find((a) => a.stage === stage) || { count: 0, owed_qty: 0 };
			$(el).toggleClass("active", stage === this.activeStage)
				.find("small").text(area.count + __(" 单") + " · " + __("欠") + " " + area.owed_qty);
		});
		this.$board.find(".tw-area").each((_, el) => $(el).toggleClass("show", $(el).attr("data-stage") === this.activeStage));
	}

	async load() {
		if (!this.access) return;
		if (this.factory) this.factory.load();
		if (!this.access.staff) return;
		this.paintFilters();
		const req = ++this.seq;
		try {
			const data = await frappe.xcall(TW_API + "get_board", { filters: this.filters, sort: this.sort });
			if (req !== this.seq) return;
			this.data = data;
			this.groupRows = data.group_rows;
			this.paintFilters();
			this.$w.find(".tw-act.send").prop("disabled", !data.can_dispatch);
			this.$w.find(".tw-act.recv").prop("disabled", !data.can_receive);
			this.$w.find(".tw-act.piece").prop("disabled", !data.can_arrive);
			this.paintBoard();
		} catch (e) {
			if (req === this.seq) this.$board.html(`<div class="tw-empty">${__("加载失败，请刷新重试")}</div>`);
		}
	}

	paintBoard() {
		const areas = this.data.areas || [];
		const more = this.data.truncated
			? `<div class="tw-truncated">${__("只显示最近 {0} 张外发单，请加日期范围或搜款号", [this.data.limit])}<small>Showing the latest ${tw_esc(this.data.limit)} dispatches only. Add a date range or search a style.</small></div>`
			: "";
		this.$board.html(more + areas.map((a) => this.areaHtml(a)).join(""));
		this.paintTabs();
	}

	areaHtml(area) {
		const groups = area.groups.length
			? area.groups.map((g) => this.groupHtml(g)).join("")
			: `<div class="tw-empty">${__("没有外发记录")}</div>`;
		return `<div class="tw-area ${TW_STAGE_CLASS[area.stage]}" data-stage="${tw_esc(area.stage)}">
			<div class="tw-area-head"><div class="tw-area-title">${tw_esc(area.stage)}<small>${TW_STAGE_EN[area.stage] || ""}</small></div>
			<div class="tw-area-sum">${area.count}${__(" 单")} · ${__("发")} ${area.qty} · ${__("收")} ${area.received_qty} · ${__("欠")} ${area.owed_qty}</div></div>
			<div class="tw-area-body">${groups}</div></div>`;
	}

	groupHtml(g) {
		return `<div class="tw-group">
			<div class="tw-group-head"><span class="tw-group-chip">${__("组别")} <b>${tw_esc(g.work_group || "-")}</b></span>
			<span class="tw-group-sum">${g.count}${__(" 单")} · ${__("发")} ${g.qty} · ${__("收")} ${g.received_qty} · <span class="owed">${__("欠")} ${g.owed_qty}</span></span></div>
			<div class="tw-cards">${g.cards.map((c) => this.cardHtml(c)).join("")}</div></div>`;
	}

	cardHtml(c) {
		const qty = tw_int(c.qty), got = tw_int(c.received_qty), owed = tw_int(c.owed_qty), moved = tw_int(c.transferred_qty);
		const net = qty - moved;
		const pct = net > 0 ? Math.min(100, Math.round((got / net) * 100)) : 100;
		return `<div class="tw-card" data-name="${tw_esc(c.name)}">
			<div class="tw-card-top"><span class="tw-card-style">${tw_esc(c.style_no || c.production_order)}</span>
				<span class="tw-card-tags">${c.from_group ? `<span class="tw-xfer-tag">${__("转自")} ${tw_esc(c.from_group)}</span>` : ""}${c.sign_status ? `<span class="tw-sign-pill ${c.sign_status === "已签收" ? "ok" : "go"}">${tw_esc(c.sign_status)}</span>` : ""}<span class="tw-card-proc">${tw_esc(c.work_process)}</span></span></div>
			<div class="tw-card-meta">${__("发出")} ${tw_esc(tw_short_dt(c.dispatch_time))} · ${tw_esc(c.name)}</div>
			<div class="tw-stats">
				<div class="tw-stat"><label>${__("已外发")}</label><b>${qty}</b></div>
				<div class="tw-stat"><label>${__("已收回")}</label><b>${got}</b></div>
				<div class="tw-stat ${owed > 0 ? "owed" : "done"}"><label>${__("欠数")}</label><b>${owed > 0 ? owed : "✓ 0"}</b></div>
			</div>
			${moved ? `<div class="tw-card-xfer">${__("转给别的组别")} ${moved} ${__("件")}${c.receive_status === "已全部转出" ? " · " + __("已全部转出") : ""}</div>` : ""}
			<div class="tw-bar"><span style="width:${pct}%"></span></div>
		</div>`;
	}

	pickGroupFilter() {
		tw_pick_groups(this.groupRows, this.filters.work_groups, "织机", (v) => { this.filters.work_groups = v; this.load(); });
	}

	pickProcessFilter() {
		tw_pick_processes(this.filters.processes, [], (v) => { this.filters.processes = v; this.load(); });
	}

	pickDateFilter() {
		const d = new frappe.ui.Dialog({
			title: __("按发出日期筛选"),
			fields: [
				{ fieldtype: "Date", fieldname: "from_date", label: __("从"), default: this.filters.from_date || "" },
				{ fieldtype: "Date", fieldname: "to_date", label: __("到"), default: this.filters.to_date || "" },
			],
			primary_action_label: __("确定"),
			primary_action: (v) => { d.hide(); this.filters.period = ""; this.filters.from_date = v.from_date || ""; this.filters.to_date = v.to_date || ""; this.load(); },
		});
		d.set_secondary_action_label(__("清空"));
		d.set_secondary_action(() => { d.hide(); this.filters.period = ""; this.filters.from_date = ""; this.filters.to_date = ""; this.load(); });
		d.show();
	}
}

/* 组别多选（织机组别 / 缝盘后整组别 两个标签）：首页和收货共用 */
function tw_pick_groups(groupRows, current, startTab, onApply) {
	const chosen = new Set(current || []);
	const rows = groupRows || {};
	const d = new frappe.ui.Dialog({ title: __("按组别筛选（可多选）"), fields: [{ fieldtype: "HTML", fieldname: "body" }] });
	let tab = startTab === "缝盘" ? "缝盘" : "织机";
	const $b = d.fields_dict.body.$wrapper;
	const paint = () => {
		$b.empty();
		const $tabs = $('<div class="tw-stage-seg" style="grid-template-columns:repeat(2,minmax(0,1fr))"></div>').appendTo($b);
		[["织机", __("织机组别")], ["缝盘", __("缝盘后整组别")]].forEach(([key, label]) => {
			$(`<button type="button" class="${key === "织机" ? "knit" : "link"}"></button>`).text(label)
				.toggleClass("active", tab === key).on("click", () => { tab = key; paint(); }).appendTo($tabs);
		});
		// 「缝盘后整组别」用后整那套（= 缝盘全部 + 后整独有的 5）
		$b.append(tw_group_grid(rows[tab === "织机" ? "织机" : "后整"] || rows[tab] || [], (g) => chosen.has(g), (g, $btn) => {
			if (chosen.has(g)) chosen.delete(g); else chosen.add(g);
			$btn.toggleClass("btn-primary", chosen.has(g)).toggleClass("btn-default", !chosen.has(g));
		}));
	};
	paint();
	d.set_primary_action(__("确定"), () => { d.hide(); onApply(Array.from(chosen)); });
	d.set_secondary_action_label(__("清空"));
	d.set_secondary_action(() => { d.hide(); onApply([]); });
	d.$wrapper.one("hidden.bs.modal", () => d.$wrapper.remove());
	d.show();
}

/* 工序多选；stages 不为空时只列这些类别能用的工序（不分类别的工序都列） */
async function tw_pick_processes(current, stages, onApply) {
	let list = await frappe.xcall(TW_API + "get_processes", { include_disabled: 1 });
	const chosen = new Set(current || []);
	if (stages && stages.length) list = list.filter((p) => !p.stage || stages.includes(p.stage) || chosen.has(p.name));
	const d = new frappe.ui.Dialog({ title: __("按工序筛选（可多选）"), fields: [{ fieldtype: "HTML", fieldname: "body" }] });
	const $list = $('<div class="tw-check-list"></div>');
	list.forEach((p) => {
		const $l = $("<label></label>").appendTo($list);
		$('<input type="checkbox">').prop("checked", chosen.has(p.name))
			.on("change", function () { if (this.checked) chosen.add(p.name); else chosen.delete(p.name); }).appendTo($l);
		$("<span></span>").text(p.name).appendTo($l);
		if (p.stage) $('<small class="text-muted"></small>').text(p.stage).appendTo($l);
		if (!p.enabled) $('<small class="text-muted"></small>').text(__("已停用")).appendTo($l);
	});
	d.fields_dict.body.$wrapper.append($list);
	d.set_primary_action(__("确定"), () => { d.hide(); onApply(Array.from(chosen)); });
	d.set_secondary_action_label(__("清空"));
	d.set_secondary_action(() => { d.hide(); onApply([]); });
	d.$wrapper.one("hidden.bs.modal", () => d.$wrapper.remove());
	d.show();
}

function tw_group_grid(rows, isActive, onClick) {
	const $grid = $('<div class="tw-pick-grid"></div>');
	rows.forEach((row) => {
		const $row = $('<div class="tw-pick-row"></div>').css("grid-template-columns", "repeat(" + row.length + ",minmax(0,1fr))").appendTo($grid);
		row.forEach((g) => {
			const $btn = $('<button type="button" class="btn"></button>').text(g)
				.addClass(isActive(g) ? "btn-primary" : "btn-default").appendTo($row);
			$btn.on("click", () => onClick(g, $btn));
		});
	});
	return $grid;
}

function tw_open_group_picker(rows, current, onSelect) {
	const d = new frappe.ui.Dialog({ title: __("选择组别"), fields: [{ fieldtype: "HTML", fieldname: "body" }] });
	d.fields_dict.body.$wrapper.append(tw_group_grid(rows, (g) => g === current, (g) => { d.hide(); onSelect(g); }));
	d.$wrapper.one("hidden.bs.modal", () => d.$wrapper.remove());
	d.show();
}

/* 工序：点击后弹窗选择，可筛选，可手动添加 */
const tw_process_cache = {};
function tw_processes(stage) {
	if (!tw_process_cache[stage]) tw_process_cache[stage] = frappe.xcall(TW_API + "get_processes", { stage });
	return tw_process_cache[stage];
}

function tw_open_process_picker(stage, current, onSelect) {
	const d = new frappe.ui.Dialog({ title: __("选择工序") + " · " + stage, fields: [{ fieldtype: "HTML", fieldname: "body" }] });
	const $w = d.fields_dict.body.$wrapper;
	$w.html(`<input type="search" class="form-control tw-dlg-search" placeholder="${__("筛选工序，或输入新工序名称")}"><div class="tw-proc-list"></div>`);
	const $input = $w.find(".tw-dlg-search"), $list = $w.find(".tw-proc-list");
	const paint = async () => {
		const q = $input.val().trim();
		const all = await tw_processes(stage);
		const hits = all.filter((p) => !q || p.name.toLowerCase().includes(q.toLowerCase()));
		let html = hits.map((p) => `<button type="button" class="tw-proc-item ${p.name === current ? "active" : ""}" data-v="${tw_esc(p.name)}">
			<span>${tw_esc(p.name)}</span><small>${tw_esc(p.stage || __("通用"))}</small></button>`).join("");
		if (q && !all.some((p) => p.name === q)) {
			html += `<button type="button" class="tw-proc-item add" data-add="${tw_esc(q)}">＋ ${__("添加新工序")}「${tw_esc(q)}」</button>`;
		}
		$list.html(html || `<div class="tw-empty">${__("还没有工序，输入名称可添加")}</div>`);
	};
	$input.on("input", paint);
	$list.on("click", ".tw-proc-item", async (e) => {
		const $it = $(e.currentTarget);
		if ($it.attr("data-add")) {
			const r = await frappe.xcall(TW_API + "add_process", { process_name: $it.attr("data-add"), stage });
			Object.keys(tw_process_cache).forEach((k) => delete tw_process_cache[k]);
			frappe.show_alert({ message: __("已添加工序：") + r.name, indicator: "green" });
			d.hide();
			onSelect(r.name);
			return;
		}
		d.hide();
		onSelect($it.attr("data-v"));
	});
	d.$wrapper.one("hidden.bs.modal", () => d.$wrapper.remove());
	d.$wrapper.one("shown.bs.modal", () => $input.trigger("focus"));
	paint();
	d.show();
}

/* 款号：点击后弹出搜索框（同开始验货） */
function tw_open_style_search(onSelect) {
	const d = new frappe.ui.Dialog({ title: __("搜索款号"), fields: [{ fieldtype: "HTML", fieldname: "body" }] });
	const $w = d.fields_dict.body.$wrapper;
	$w.html(`<input type="search" class="form-control tw-dlg-search" placeholder="${__("搜索款号 / 生产单号 · Search style or order")}">
		<div class="tw-results" style="max-height:52vh"></div>`);
	tw_bind_order_search(d, $w, (o) => { d.hide(); onSelect(o); }, () => {});
	d.$wrapper.one("hidden.bs.modal", () => d.$wrapper.remove());
	d.show();
}

function tw_cell_key(po, color, size) {
	return [po || "", color || "", size || ""].join("\x1f");
}

/* 细数输入表：rows = [{po_no, color_name}], hint(key) 显示灰色提示 */
function tw_input_matrix(rows, sizes, hint, values, onSum) {
	const $wrap = $('<div class="tw-matrix-wrap"></div>');
	const head = `<tr><th class="l">PO</th><th class="l">${__("颜色")}</th>${sizes.map((s) => `<th>${tw_esc(s)}</th>`).join("")}<th>${__("合计")}</th></tr>`;
	const body = rows.map((r, i) => `<tr data-i="${i}"><td class="l">${tw_esc(r.po_no || "-")}</td><td class="l">${tw_esc(r.color_name)}</td>${sizes.map((s) => {
		const key = tw_cell_key(r.po_no, r.color_name, s);
		const h = hint(key);
		if (h === null) return "<td></td>";
		return `<td><input type="number" min="0" step="1" inputmode="numeric" data-key="${tw_esc(key)}" value="${values[key] || ""}"><span class="hint">${tw_esc(h)}</span></td>`;
	}).join("")}<td><b class="tw-row-sum">0</b></td></tr>`).join("");
	$wrap.html(`<table class="tw-matrix"><thead>${head}</thead><tbody>${body}</tbody><tfoot><tr><td class="l" colspan="2">${__("合计")}</td>${sizes.map(() => "<td></td>").join("")}<td class="tw-all-sum">0</td></tr></tfoot></table>`);
	const recalc = () => {
		let all = 0;
		$wrap.find("tbody tr").each(function () {
			let s = 0;
			$(this).find("input").each(function () {
				const v = Math.max(0, tw_int(this.value));
				const key = $(this).attr("data-key");
				if (v) values[key] = v; else delete values[key];
				s += v;
			});
			$(this).find(".tw-row-sum").text(s);
			all += s;
		});
		$wrap.find(".tw-all-sum").text(all);
		onSum(all);
	};
	$wrap.on("input", "input", recalc);
	setTimeout(recalc, 0);
	return $wrap;
}

function tw_values_to_items(values) {
	return Object.keys(values).filter((k) => values[k] > 0).map((k) => {
		const [po_no, color_name, size_code] = k.split("\x1f");
		return { po_no, color_name, size_code, qty: values[k] };
	});
}

function tw_bind_order_search(d, $w, onSelect, onClear) {
	const $input = $w.find(".tw-dlg-search");
	const $results = $w.find(".tw-results");
	let timer, gen = 0;
	$results.on("click", ".tw-result", function () {
		$results.find(".tw-result").removeClass("active");
		$(this).addClass("active");
		onSelect($(this).data("order"));
	});
	$input.on("input", function () {
		const q = this.value.trim();
		const req = ++gen;
		clearTimeout(timer);
		$results.empty();
		onClear();
		if (!q) return;
		timer = setTimeout(async () => {
			try {
				const rows = await frappe.xcall(TW_API + "search_orders", { query: q });
				if (req !== gen) return;
				if (!rows.length) { $results.html(`<div class="tw-empty">${__("没有匹配的生产单")}</div>`); return; }
				rows.forEach((o) => {
					const $r = $('<button type="button" class="tw-result"></button>').data("order", o).appendTo($results);
					$("<strong></strong>").text(o.style_no || o.name).appendTo($r);
					$('<div class="text-muted small"></div>').text(o.name + " · " + (o.qty || 0) + " " + __("件")).appendTo($r);
				});
			} catch (e) {
				if (req === gen) $results.html(`<div class="tw-empty">${__("搜索失败，请重试")}</div>`);
			}
		}, 300);
	});
	d.$wrapper.one("shown.bs.modal", () => $input.trigger("focus"));
}

/* 发货单照片：最多两张，使用公用 ErpCamera（≤100KB 压缩，私有文件，挂到发货单上） */
function tw_photo_slots(photos, onChange) {
	/* photos: 当前的文件地址数组（会被修改）；onChange() 在增删后调用 */
	const $wrap = $(`<div><span class="tw-photo-label">${__("照片（最多两张，可不填）")}</span><div class="tw-photos"></div></div>`);
	const $box = $wrap.find(".tw-photos");
	const paint = () => {
		$box.empty();
		photos.forEach((url, i) => {
			$(`<div class="tw-photo has" role="button"><img alt=""><button type="button" class="x" title="${__("删除")}">×</button></div>`)
				.find("img").attr("src", url).end()
				.on("click", (e) => { if (!$(e.target).is(".x")) window.open(url, "_blank"); })
				.find(".x").on("click", () => { photos.splice(i, 1); paint(); onChange(); }).end()
				.appendTo($box);
		});
		if (photos.length < 2) {
			$(`<button type="button" class="tw-photo add"><span class="plus">＋</span>${__("拍照 / 相册")}</button>`)
				.on("click", () => {
					if (!window.ErpCamera || !window.ErpCamera.open) {
						frappe.msgprint(__("拍照组件未加载，请刷新页面"));
						return;
					}
					// 点完成马上关框：本地照片先放进格子（虚线闪烁=上传中），传完换成服务器地址；保存前会等照片传完
					let local = null;
					window.ErpCamera.open({
						title: __("发货单拍照"),
						landscape: true,
						isPrivate: true,
						filePrefix: "shipment",
						background: true,
						doneMessage: __("照片已上传"),
						onPreview(localUrl) {
							if (photos.length < 2) {
								local = localUrl;
								photos.push(localUrl);
								paint();
								onChange();
							}
						},
						onUploaded(url) {
							const i = local ? photos.indexOf(local) : -1;
							if (i >= 0) photos[i] = url;
							else if (!local && photos.length < 2) photos.push(url);
							else return;
							paint();
							onChange();
						},
						onFailed() {
							const i = local ? photos.indexOf(local) : -1;
							if (i >= 0) {
								photos.splice(i, 1);
								paint();
								onChange();
							}
						},
					});
				})
				.appendTo($box);
		}
	};
	paint();
	return $wrap;
}

/* 保存前等后台照片传完，没传成功的本地照片（blob:）不提交 */
async function tw_photos_ready(photos) {
	if (window.ErpCamera && window.ErpCamera.waitForUploads && photos.some((u) => String(u).startsWith("blob:"))) {
		frappe.show_alert({ message: __("照片还在上传，传完自动保存"), indicator: "blue" }, 3);
		await window.ErpCamera.waitForUploads();
	}
	for (let i = photos.length - 1; i >= 0; i--) {
		if (String(photos[i]).startsWith("blob:")) photos.splice(i, 1);
	}
	return photos;
}

function tw_thumbs(photos) {
	return photos && photos.length
		? `<div class="tw-thumbs">${photos.map((u) => `<a href="${tw_esc(u)}" target="_blank" rel="noopener"><img src="${tw_esc(u)}" alt=""></a>`).join("")}</div>` : "";
}

/* 触屏签名：公用签名弹窗 ErpSignature.open（signature_compact.js：4:3 画布，裁白边 ≤480×240 4 级灰度 PNG；
 * 后台 shipment.compact_signature 再压成 2 位 PNG）。opts.onConfirm(signature) 成功才关窗；返回 true / false（取消）。 */
function tw_signature_dialog(opts) {
	return window.ErpSignature.open({
		app: "transit_warehouse",
		flow: opts.flow || "transit_sign",
		title: opts.title || __("签名确认"),
		summaryHtml: opts.summary || "",
		hint: opts.hint || __("请用手指在框内签名"),
		okLabel: opts.okLabel || __("确认"),
		onConfirm: (res) => opts.onConfirm(res.signature),
	}).then(() => true, () => false);
}

/* 分厂签收：分厂收货员登录后只看到发给自己分厂的发货单，签名确认签收 */
class TransitFactoryPanel {
	constructor($host) {
		this.tab = "pending";
		this.data = null;
		this.$el = $('<div class="tw-fac"></div>').appendTo($host);
		this.$el.html(`<div class="tw-fac-head"><div class="tw-fac-title">${__("分厂签收")}<small class="tw-fac-sub"></small></div>
			<div class="tw-fac-seg"><button type="button" data-t="pending"></button><button type="button" data-t="signed"></button><button type="button" data-t="sent"></button></div></div>
			<div class="tw-fac-actions"><button type="button" class="tw-fac-xfer" disabled>${__("转发到别的组别")}</button><button type="button" class="tw-fac-stats">${__("收货 / 交还 / 欠数统计")} →</button></div>
			<div class="tw-fac-body"><div class="tw-loading">${__("加载中…")}</div></div>`);
		this.$el.on("click", ".tw-fac-seg button", (e) => { this.tab = $(e.currentTarget).attr("data-t"); this.paint(); });
		this.$el.on("click", ".tw-fac-sign", (e) => this.sign($(e.currentTarget).attr("data-name")));
		this.$el.on("click", ".tw-fac-stats", () => frappe.set_route("transit-stats"));
		this.$el.on("click", ".tw-fac-xfer", () => {
			if (this.transferable) new TransitTransferDialog(this.transferable, () => { this.tab = "sent"; this.load(); }).show();
		});
	}

	async load() {
		try {
			this.data = await frappe.xcall(TW_API + "get_factory_shipments");
		} catch (e) {
			this.data = { factories: [], pending: [], signed: [], sent: [] };
		}
		try {
			this.transferable = await frappe.xcall(TW_API + "get_transferable");
		} catch (e) {
			this.transferable = null;
		}
		const n = this.transferable ? this.transferable.sources.reduce((a, s) => a + s.dispatches.length, 0) : 0;
		this.$el.find(".tw-fac-xfer").prop("disabled", !n).text(__("转发到别的组别") + (n ? " · " + n + __(" 单可转") : ""));
		this.paint();
	}

	paint() {
		const d = Object.assign({ factories: [], pending: [], signed: [], sent: [] }, this.data || {});
		this.$el.find(".tw-fac-sub").text(d.factories.length ? __("分厂") + "：" + d.factories.join("、") : __("还没有把你加到任何分厂，请联系中转仓主管"));
		this.$el.find('[data-t="pending"]').text(__("待签收") + " " + d.pending.length).toggleClass("active", this.tab === "pending");
		this.$el.find('[data-t="signed"]').text(__("已签收")).toggleClass("active", this.tab === "signed");
		this.$el.find('[data-t="sent"]').text(__("我转出的")).toggleClass("active", this.tab === "sent");
		const rows = this.tab === "pending" ? d.pending : this.tab === "sent" ? d.sent : d.signed;
		const empty = this.tab === "pending" ? __("没有待签收的发货单") : this.tab === "sent" ? __("还没有转发记录") : __("还没有签收记录");
		this.$el.find(".tw-fac-body").html(rows.length ? `<div class="tw-fac-list">${rows.map((r) => this.cardHtml(r)).join("")}</div>` : `<div class="tw-empty">${empty}</div>`);
	}

	cardHtml(r) {
		const pending = r.shipment_status === "在途";
		const outgoing = this.tab === "sent";
		const items = (r.items || []).map((it) => `<tr><td>${tw_esc(it.style_no)}</td><td>${tw_esc(it.work_process)}</td><td class="q">${tw_int(it.qty)}</td></tr>`).join("");
		const foot = outgoing
			? (pending ? `<div class="tw-fac-done" style="color:#92400e">${__("等组别 {0} 签收", [tw_esc(r.work_group)])}</div>`
				: `<div class="tw-fac-done">✓ ${tw_esc(r.receiver_name || "")} · ${tw_esc(r.received_at)}</div>`)
			: pending
			? `<button type="button" class="tw-fac-sign" data-name="${tw_esc(r.name)}">${__("签名签收")}</button>`
			: `<div class="tw-fac-done">✓ ${tw_esc(r.receiver_name || "")} · ${tw_esc(r.received_at)}${r.sign_method ? " · " + tw_esc(r.sign_method) : ""}</div>`;
		return `<div class="tw-fac-card">
			<div class="top"><span class="no">${tw_esc(r.name)}</span><span class="tw-card-tags">${r.is_transfer ? `<span class="tw-xfer-tag">${__("组别转发")}</span>` : ""}<span class="tw-sign-pill ${pending ? "go" : "ok"}">${tw_esc(r.shipment_status)}</span></span></div>
			<div class="meta">${tw_esc(r.stage)} · ${r.is_transfer ? __("组别") + " " + tw_esc(r.from_group) + " → " : ""}${__("组别")} ${tw_esc(r.work_group)} · ${__("发出")} ${tw_esc(tw_short_dt(r.dispatch_time))}${r.sender_name ? " · " + __("发货人") + " " + tw_esc(r.sender_name) : ""}</div>
			<table>${items}</table>
			<div class="tot"><span>${__("合计")}</span><span>${tw_int(r.total_qty)} ${__("件")}</span></div>
			${r.package_count || r.plate_no ? `<div class="meta">${r.package_count ? __("包数") + " " + tw_int(r.package_count) : ""}${r.package_count && r.plate_no ? " · " : ""}${r.plate_no ? __("车牌") + " " + tw_esc(r.plate_no) : ""}</div>` : ""}
			${tw_thumbs(r.photos)}
			${foot}</div>`;
	}

	async sign(name) {
		const r = ((this.data && this.data.pending) || []).find((x) => x.name === name);
		if (!r) return;
		const lines = (r.items || []).map((it) => `<div>${tw_esc(it.style_no)} · ${tw_esc(it.work_process)} · <b>${tw_int(it.qty)}</b></div>`).join("");
		const summary = `<div class="tw-sig-sum"><div><b>${tw_esc(r.name)}</b> · ${tw_esc(r.stage)} · ${__("组别")} ${tw_esc(r.work_group)} · ${__("合计")} <b>${tw_int(r.total_qty)}</b> ${__("件")}</div>
			<div style="margin-top:6px;color:#475569">${lines}</div>
			<div style="margin-top:6px;color:#b45309;font-size:12.5px">${__("请核对款号和数量后签名，签收后不能撤回。")}</div></div>`;
		const ok = await tw_signature_dialog({
			title: __("签收") + " " + r.name, okLabel: __("确认签收"), summary,
			onConfirm: (sig) => frappe.xcall(TW_API + "factory_sign_shipment", { name, signature: sig }),
		});
		if (ok) {
			frappe.show_alert({ message: __("已签收 {0}", [name]), indicator: "green" });
			this.load();
		}
	}
}

/* 组别转发：已签收的组别主管把货转给别的组别 → 那个组别的分厂签收 → 完工后中转仓按新外发单收回 */
class TransitTransferDialog {
	constructor(data, onDone) {
		this.data = data;
		this.onDone = onDone;
		this.src = data.sources.length === 1 ? data.sources[0] : null;
		this.qty = {};
		this.to = "";
		this.remarks = "";
		this.photos = [];
	}

	show() {
		const d = this.d = new frappe.ui.Dialog({ title: __("转发到别的组别"), size: "large", fields: [{ fieldtype: "HTML", fieldname: "body" }] });
		this.$w = d.fields_dict.body.$wrapper;
		d.set_primary_action(__("签名转发"), () => this.submit());
		d.$wrapper.one("hidden.bs.modal", () => d.$wrapper.remove());
		this.paint();
		d.show();
	}

	paint() {
		const $w = this.$w.off().empty();
		const srcBtns = this.data.sources.map((s, i) => `<button type="button" data-i="${i}" class="${s === this.src ? "active" : ""}">${tw_esc(s.stage)} · ${__("组别")} ${tw_esc(s.work_group)}</button>`).join("");
		$w.append(`<div class="tw-section-title"><span class="tw-step-no">1</span>${__("从哪个组别转出")}</div><div class="tw-xfer-src">${srcBtns}</div>`);
		$w.on("click", ".tw-xfer-src button", (e) => { this.src = this.data.sources[+$(e.currentTarget).attr("data-i")]; this.qty = {}; this.to = ""; this.paint(); });
		if (!this.src) { this.d.get_primary_btn().hide(); return; }
		this.d.get_primary_btn().show();
		const rows = this.src.dispatches.map((x) => `<div class="tw-xfer-row"><div><div class="s">${tw_esc(x.style_no || x.production_order)} · ${tw_esc(x.work_process)}</div>
			<div class="m">${tw_esc(x.name)} · ${__("发出")} ${tw_esc(tw_short_dt(x.dispatch_time))}${x.from_group ? " · " + __("转自") + " " + tw_esc(x.from_group) : ""} · ${__("还欠中转仓")} <b>${tw_int(x.owed_qty)}</b></div></div>
			<input type="number" inputmode="numeric" min="0" max="${tw_int(x.owed_qty)}" step="1" class="form-control tw-xfer-q" data-n="${tw_esc(x.name)}" placeholder="0" value="${tw_esc(this.qty[x.name] || "")}"></div>`).join("");
		$w.append(`<div class="tw-section-title" style="margin-top:12px"><span class="tw-step-no">2</span>${__("转出数量（不转的留空）")}</div>${rows}<div class="tw-total"></div>`);
		const targets = (this.data.targets[this.src.stage] || []).filter((g) => g !== this.src.work_group);
		$w.append(`<div class="tw-section-title" style="margin-top:12px"><span class="tw-step-no">3</span>${__("转给哪个组别")}</div>
			<input type="search" class="form-control tw-dlg-search tw-grp-input" autocomplete="off" autocapitalize="characters" placeholder="${__("输入组别，例如 C、12、SYM")}" value="${tw_esc(this.to)}">
			<div class="tw-grp-hits"></div>
			<div class="tw-meta-row" style="grid-template-columns:minmax(0,1fr)"><div><label>${__("备注")}</label><input type="text" class="form-control tw-remarks" placeholder="${__("可不填")}" value="${tw_esc(this.remarks)}"></div></div>
			<div class="tw-photo-host"></div>`);
		$w.find(".tw-photo-host").append(tw_photo_slots(this.photos, () => {}));
		const $in = $w.find(".tw-grp-input"), $hits = $w.find(".tw-grp-hits");
		const paintHits = () => {
			const q = $in.val().trim().toUpperCase();
			if (this.to && q === this.to.toUpperCase()) {
				$hits.html(`<button type="button" class="tw-grp-hit exact" data-g="${tw_esc(this.to)}">✓ ${tw_esc(this.to)}</button>`);
				return;
			}
			this.to = "";
			if (!q) { $hits.html(`<div class="tw-grp-tip">${__("只列出登记了分厂的{0}组别", [tw_esc(this.src.stage)])}</div>`); return; }
			const hits = targets.filter((g) => g.toUpperCase().startsWith(q)).concat(targets.filter((g) => !g.toUpperCase().startsWith(q) && g.toUpperCase().includes(q)));
			$hits.html(hits.length ? hits.map((g) => `<button type="button" class="tw-grp-hit" data-g="${tw_esc(g)}">${tw_esc(g)}</button>`).join("")
				: `<div class="tw-grp-tip">${__("没有「{0}」，或这个组别还没有登记分厂", [tw_esc(q)])}</div>`);
		};
		$in.on("input", paintHits);
		$hits.on("click", ".tw-grp-hit", (e) => { this.to = $(e.currentTarget).attr("data-g"); $in.val(this.to); paintHits(); });
		$w.on("input", ".tw-xfer-q", (e) => { this.qty[$(e.target).attr("data-n")] = e.target.value; this.paintTotal(); });
		$w.on("input", ".tw-remarks", (e) => { this.remarks = e.target.value; });
		paintHits();
		this.paintTotal();
	}

	paintTotal() {
		const total = Object.values(this.qty).reduce((a, v) => a + Math.max(0, tw_int(v)), 0);
		this.$w.find(".tw-total").html(`${__("转出合计")} <b>${total}</b> ${__("件")}`);
	}

	submit() {
		if (!this.src) return;
		const lines = [], summary = [];
		for (const x of this.src.dispatches) {
			const q = tw_int(this.qty[x.name]);
			if (!q) continue;
			if (q < 0 || q > tw_int(x.owed_qty)) { frappe.msgprint(__("{0} 只欠 {1} 件，不能转 {2} 件", [x.name, tw_int(x.owed_qty), q])); return; }
			lines.push({ dispatch: x.name, qty: q });
			summary.push(`<div>${tw_esc(x.style_no || x.production_order)} · ${tw_esc(x.work_process)} · <b>${q}</b></div>`);
		}
		if (!lines.length) { frappe.msgprint(__("请填写转出数量")); return; }
		if (!this.to) { frappe.msgprint(__("请选择转给哪个组别")); return; }
		const total = lines.reduce((a, l) => a + l.qty, 0);
		tw_signature_dialog({
			title: __("转出人签名"), okLabel: __("确认转发"),
			summary: `<div class="tw-sig-sum"><b>${tw_esc(this.src.stage)}</b> · ${__("组别")} ${tw_esc(this.src.work_group)} → <b>${tw_esc(this.to)}</b> · ${__("合计")} <b>${total}</b> ${__("件")}
				<div style="margin-top:6px;color:#475569">${summary.join("")}</div>
				<div style="margin-top:6px;color:#b45309;font-size:12.5px">${__("转发后由组别 {0} 签收，完工后送回中转仓。", [tw_esc(this.to)])}</div></div>`,
			onConfirm: async (sig) => {
				await tw_photos_ready(this.photos);
				const info = await frappe.xcall(TW_API + "factory_transfer", {
					to_group: this.to, lines, signature: sig, remarks: this.remarks, photos: this.photos,
				});
				frappe.show_alert({ message: __("已转发 {0} → 组别 {1}，等对方签收", [info.name, info.work_group]), indicator: "green" }, 6);
				this.d.hide();
				this.onDone();
			},
		});
	}
}

/* 发货单：① 选织机 / 缝盘 / 后整 → ② 搜索组别 → ③ 外发列表 → 保存 → 提交（签名）→ 确认发货 = 在途 → 分厂收货员 App 签收 */
class TransitDispatchDialog {
	constructor(board) {
		this.board = board;
		this.reset();
		this.saving = false;
	}

	reset() {
		this.name = "";
		this.dirty = false;
		this.stage = "";
		this.group = "";
		this.rows = [];
		this.when = "";
		this.remarks = "";
		this.packages = "";
		this.plate = "";
		this.photos = [];
	}

	show() {
		const d = this.d = new frappe.ui.Dialog({
			title: __("发货单（每车）"),
			size: "large",
			fields: [{ fieldtype: "HTML", fieldname: "body" }],
		});
		this.$w = d.fields_dict.body.$wrapper;
		d.set_primary_action(__("保存"), () => this.primary());
		d.$wrapper.one("hidden.bs.modal", () => { d.$wrapper.remove(); if (this.changedBoard) this.board.load(); });
		this.paint();
		d.show();
	}

	touch() {
		this.dirty = true;
		this.paintButton();
	}

	paintButton() {
		const btn = this.d.get_primary_btn();
		const ready = !!(this.stage && this.group) && !this.qr;
		btn.toggle(ready || !!this.qr);
		if (this.qr) btn.text(__("完成"));
		else btn.text(!this.name || this.dirty ? __("保存") : __("提交"));
		this.d.set_title(this.name ? __("发货单（每车）") + " " + this.name : __("新建发货单（每车）"));
		const $bar = this.$w.find(".tw-doc-bar");
		if ($bar.length) {
			$bar.html(!this.name ? `<span class="pill">${__("未保存")}</span>`
				: this.dirty ? `<span class="pill dirty">${__("有修改，未保存")}</span> ${tw_esc(this.name)}`
				: `<span class="pill saved">${__("草稿已保存")}</span> ${tw_esc(this.name)} · ${__("点「提交」签名确认发货")}`);
		}
	}

	primary() {
		if (this.qr) { this.d.hide(); return; }
		if (!this.name || this.dirty) this.save();
		else this.submit();
	}

	paint() {
		const $w = this.$w.off().empty();
		this.qr = null;
		if (!this.stage) {
			$w.html(`<div class="tw-section-title"><span class="tw-step-no">1</span>${__("选择外发类别")}</div>
				<div class="tw-step-big">${TW_STAGES.map((s) => `<button type="button" class="${TW_STAGE_CLASS[s]}" data-stage="${s}">${s}<small>${TW_STAGE_EN[s]}</small></button>`).join("")}</div>
				<div class="tw-ship-lists"></div>`);
			$w.on("click", "[data-stage]", (e) => { this.stage = $(e.currentTarget).attr("data-stage"); this.touch(); this.paint(); });
			$w.on("click", ".tw-ship-card[data-draft]", (e) => this.openDraft($(e.currentTarget).attr("data-draft")));
			$w.on("click", ".tw-ship-card[data-transit]", (e) => this.showStatus($(e.currentTarget).attr("data-transit")));
			if (!this.name) this.loadShipLists();
			this.paintButton();
			return;
		}
		const stageChip = `<button type="button" class="tw-picked-chip ${TW_STAGE_CLASS[this.stage]}" data-act="stage">${tw_esc(this.stage)} <small>${__("换")}</small></button>`;
		if (!this.group) {
			$w.html(`<div class="tw-doc-bar"></div><div class="tw-picked">${stageChip}</div>
				<div class="tw-section-title"><span class="tw-step-no">2</span>${__("搜索组别")}</div>
				<input type="search" class="form-control tw-dlg-search tw-grp-input" autocomplete="off" autocapitalize="characters"
					placeholder="${__("输入组别，例如 C、12、SYM")}"><div class="tw-grp-hits"></div>`);
			const groups = [].concat(...(this.board.groupRows[this.stage] || []));
			const pick = (g) => { this.group = g; if (!this.rows.length) this.rows.push(this.newRow()); this.touch(); this.paint(); };
			const $in = $w.find(".tw-grp-input"), $hits = $w.find(".tw-grp-hits");
			const hitsFor = (q) => {
				q = q.trim().toUpperCase();
				if (!q) return [];
				const starts = groups.filter((g) => g.toUpperCase().startsWith(q));
				return starts.concat(groups.filter((g) => !starts.includes(g) && g.toUpperCase().includes(q)));
			};
			$in.on("input", () => {
				const q = $in.val().trim();
				const hits = hitsFor(q);
				if (!q) { $hits.html(`<div class="tw-grp-tip">${__("输入组别代码后点选")}</div>`); return; }
				$hits.html(hits.length
					? hits.map((g) => `<button type="button" class="tw-grp-hit ${g.toUpperCase() === q.toUpperCase() ? "exact" : ""}" data-g="${tw_esc(g)}">${tw_esc(g)}</button>`).join("")
					: `<div class="tw-grp-tip">${__("{0}组别里没有「{1}」", [this.stage, tw_esc(q)])}</div>`);
			});
			$in.on("keydown", (e) => {
				if (e.key !== "Enter") return;
				e.preventDefault();
				const q = $in.val().trim().toUpperCase(), hits = hitsFor(q);
				const exact = hits.find((g) => g.toUpperCase() === q);
				if (exact) pick(exact); else if (hits.length === 1) pick(hits[0]);
			});
			$hits.on("click", ".tw-grp-hit", (e) => pick($(e.currentTarget).attr("data-g")));
			$in.trigger("input");
			setTimeout(() => $in.trigger("focus"), 200);
			$w.on("click", "[data-act=stage]", () => this.changeStage());
			this.paintButton();
			return;
		}
		$w.html(`<div class="tw-doc-bar"></div><div class="tw-picked">${stageChip}
				<button type="button" class="tw-picked-chip grp" data-act="group">${__("组别")} ${tw_esc(this.group)} <small>${__("换")}</small></button></div>
			<div class="tw-section-title"><span class="tw-step-no">3</span>${__("外发列表")}</div>
			<div class="tw-table"><div class="tw-row head"><div>${__("款号")}</div><div>${__("工序")}</div><div class="num">${__("订单数")}</div><div class="num">${__("外发数量")}</div><div></div></div>
			<div class="tw-rows"></div></div>
			<div class="tw-add-btns">
				<button type="button" class="tw-add-line" data-act="add-style">＋ ${__("添加款")}</button>
				<button type="button" class="tw-add-line sub" data-act="add-sub">＋ ${__("添加行")}</button>
			</div>
			<div class="tw-total"></div>
			<div class="tw-meta-row tw-meta-3">
				<div><label>${__("包数")}</label><input type="number" inputmode="numeric" min="0" step="1" class="form-control tw-packages" placeholder="${__("可不填")}" value="${tw_esc(this.packages || "")}"></div>
				<div><label>${__("车牌号")}</label><input type="text" maxlength="20" class="form-control tw-plate" placeholder="${__("可不填")}" value="${tw_esc(this.plate || "")}"></div>
			</div>
			<div class="tw-meta-row">
				<div><label>${__("发出时间")}</label><input type="datetime-local" class="form-control tw-when" value="${this.when || tw_now_local()}"></div>
				<div><label>${__("备注")}</label><input type="text" class="form-control tw-remarks" placeholder="${__("可不填")}" value="${tw_esc(this.remarks || "")}"></div>
			</div>
			<div class="tw-photo-host"></div>
			${this.name ? `<div style="margin-top:10px;text-align:right"><a class="text-muted small" data-act="del">${__("删除草稿")}</a></div>` : ""}`);
		$w.find(".tw-photo-host").append(tw_photo_slots(this.photos, () => this.touch()));
		this.$rows = $w.find(".tw-rows");
		this.rows.forEach((r) => { r.$el = null; this.paintRow(r); });
		this.paintTotal();
		$w.on("click", "[data-act=stage]", () => this.changeStage());
		$w.on("click", "[data-act=group]", () => { this.keepMeta(); this.group = ""; this.touch(); this.paint(); });
		$w.on("click", "[data-act=del]", () => this.deleteDraft());
		$w.on("click", "[data-act=add-style]", () => { const r = this.newRow(); this.rows.push(r); this.paintRow(r); this.touch(); tw_open_style_search((o) => this.setOrder(r, o)); });
		$w.on("click", "[data-act=add-sub]", () => {
			// 添加行：加在最后一款下面；最后一款还没选款号就先搜款号
			const r = this.rows[this.rows.length - 1];
			if (r.order) this.addSub(r);
			else tw_open_style_search((o) => { this.setOrder(r, o); this.addSub(r); });
		});
		$w.on("change", ".tw-when", (e) => { this.when = e.target.value; this.touch(); });
		$w.on("input", ".tw-remarks", (e) => { this.remarks = e.target.value; this.touch(); });
		$w.on("input", ".tw-packages", (e) => { this.packages = e.target.value; this.touch(); });
		$w.on("input", ".tw-plate", (e) => { this.plate = e.target.value; this.touch(); });
		this.paintButton();
	}

	async loadShipLists() {
		const [drafts, transit] = await Promise.all([
			frappe.xcall(TW_API + "list_shipments", { status: "草稿" }),
			frappe.xcall(TW_API + "list_shipments", { status: "在途" }),
		]);
		const card = (r, attr, right) => `<button type="button" class="tw-ship-card" ${attr}="${tw_esc(r.name)}"><span><b>${tw_esc(r.name)}</b>
			<small>${tw_esc(r.stage)} · ${r.is_transfer ? tw_esc(r.from_group) + " → " : ""}${__("组别")} ${tw_esc(r.work_group)} · ${r.total_qty || 0} ${__("件")} · ${tw_esc(tw_short_dt(r.shipped_at || r.dispatch_time))}</small></span>${right}</button>`;
		let html = "";
		if (drafts.length) html += `<div class="tw-ship-list"><div class="tw-ship-head">${__("未提交的发货单（点击继续）")}</div>${drafts.map((r) => card(r, "data-draft", `<span class="tw-sign-pill" style="background:#fee2e2;color:#b91c1c">${__("草稿")}</span>`)).join("")}</div>`;
		if (transit.length) html += `<div class="tw-ship-list"><div class="tw-ship-head">${__("在途，等分厂收货员签收（点击查看）")}</div>${transit.map((r) => card(r, "data-transit", `<span class="tw-sign-pill go">${__("在途")}</span>`)).join("")}</div>`;
		this.$w.find(".tw-ship-lists").html(html);
	}

	async openDraft(name) {
		const s = await frappe.xcall(TW_API + "get_shipment", { name });
		this.name = s.name;
		this.stage = s.stage;
		this.group = s.work_group;
		this.when = (s.dispatch_time || "").slice(0, 16).replace(" ", "T");
		this.remarks = s.remarks || "";
		this.packages = s.package_count ? String(s.package_count) : "";
		this.plate = s.plate_no || "";
		this.photos = (s.photos || []).slice();
		this.rows = s.items.map((it) => ({ order: { name: it.production_order, style_no: it.style_no, qty: it.order_qty }, process: it.work_process, qty: String(it.qty),
			colors: (it.colors || []).map((c) => ({ color: c.color_name, packages: c.package_count ? String(c.package_count) : "", qty: String(c.qty) })) }));
		this.dirty = false;
		this.paint();
	}

	keepMeta() {
		this.when = this.$w.find(".tw-when").val() || this.when;
		const $r = this.$w.find(".tw-remarks");
		if ($r.length) this.remarks = $r.val();
		const $p = this.$w.find(".tw-packages");
		if ($p.length) this.packages = $p.val();
		const $c = this.$w.find(".tw-plate");
		if ($c.length) this.plate = $c.val();
	}

	changeStage() {
		this.keepMeta();
		this.stage = "";
		this.group = "";
		this.rows.forEach((r) => { r.process = ""; });  // 工序跟类别走，换类别要重选
		this.touch();
		this.paint();
	}

	newRow() {
		return { order: null, process: "", qty: "", colors: [] };
	}

	addSub(r) {
		r.colors = r.colors || [];
		const c = { color: "", packages: "", qty: "" };
		r.colors.push(c);
		this.paintRow(r);
		this.touch();
		r.$el.find(".tw-sub-color").last().trigger("focus");
	}

	colorSum(r) {
		return (r.colors || []).reduce((s, c) => s + Math.max(0, tw_int(c.qty)), 0);
	}

	async loadColors(r) {
		// 颜色下拉提示：生产单里的颜色（可以手填别的）
		const name = r.order && r.order.name;
		if (!name) return;
		this.colorCache = this.colorCache || {};
		if (!(name in this.colorCache)) {
			this.colorCache[name] = [];
			try { this.colorCache[name] = await frappe.xcall(TW_API + "get_piece_colors", { production_order: name }); } catch (e) { /* 没有颜色就手填 */ }
		}
		if (r.$el) r.$el.find("datalist").html(this.colorCache[name].map((c) => `<option value="${tw_esc(c)}"></option>`).join(""));
	}

	paintRow(r) {
		const o = r.order;
		r.colors = r.colors || [];
		const split = r.colors.length > 0;
		if (split) r.qty = String(this.colorSum(r) || "");
		this.rowSeq = (this.rowSeq || 0) + 1;
		const listId = "tw-sub-colors-" + this.rowSeq;
		const subs = r.colors.map((c, i) => `<div class="tw-sub" data-i="${i}">
			<div class="c-color"><input type="text" class="form-control tw-sub-color" list="${listId}" maxlength="60" placeholder="${__("颜色")}" value="${tw_esc(c.color)}"></div>
			<div class="c-pk"><span class="lbl">${__("包数")}</span><input type="number" min="0" step="1" inputmode="numeric" class="form-control tw-sub-pk" placeholder="${__("包数")}" value="${tw_esc(c.packages)}"></div>
			<div class="c-qty"><span class="lbl">${__("件数")}</span><input type="number" min="1" step="1" inputmode="numeric" class="form-control tw-sub-qty" placeholder="${__("件数")}" value="${tw_esc(c.qty)}"></div>
			<div class="c-del"><button type="button" class="tw-sub-del" title="${__("删除这行")}">×</button></div></div>`).join("");
		const html = `<div class="tw-line"><div class="tw-row">
			<div class="c-style"><button type="button" class="tw-cell-btn ${o ? "" : "empty"}" data-act="style">${o ? tw_esc(o.style_no || o.name) : __("点击搜索款号")}</button>
				${o ? `<span class="tw-cell-sub">${tw_esc(o.name)}</span>` : ""}</div>
			<div class="c-proc"><button type="button" class="tw-cell-btn ${r.process ? "" : "empty"}" data-act="proc">${r.process ? tw_esc(r.process) : __("点击选择工序")}</button></div>
			<div class="c-oq num"><span class="lbl">${__("订单数")}</span><span class="tw-order-qty">${o ? (o.qty || 0) : "-"}</span></div>
			<div class="c-qty"><span class="lbl">${__("外发数量")}</span><input type="number" min="1" step="1" inputmode="numeric" class="form-control tw-qty" value="${tw_esc(r.qty)}" placeholder="0" ${split ? `readonly title="${__("分颜色合计，自动计算")}"` : ""}></div>
			<div class="c-del"><button type="button" class="tw-row-del" title="${__("删除")}">×</button></div></div>
			<div class="tw-subrows">${split ? `<div class="tw-sub tw-sub-head"><div class="c-color">${__("颜色")}</div><div class="num">${__("包数")}</div><div class="num">${__("件数")}</div><div></div></div>` : ""}${subs}</div><datalist id="${listId}"></datalist></div>`;
		const $el = $(html);
		if (r.$el) r.$el.replaceWith($el); else $el.appendTo(this.$rows);
		r.$el = $el;
		$el.on("click", "[data-act=style]", () => tw_open_style_search((ord) => this.setOrder(r, ord)));
		$el.on("click", "[data-act=proc]", () => tw_open_process_picker(this.stage, r.process, (p) => { r.process = p; this.paintRow(r); this.touch(); }));
		$el.on("input", ".tw-qty", (e) => { if (r.colors.length) return; r.qty = e.target.value; this.paintTotal(); this.touch(); });
		$el.on("input", ".tw-sub input", (e) => {
			const $i = $(e.currentTarget), c = r.colors[tw_int($i.closest(".tw-sub").attr("data-i"))];
			if (!c) return;
			if ($i.hasClass("tw-sub-color")) c.color = $i.val();
			else if ($i.hasClass("tw-sub-pk")) c.packages = $i.val();
			else {
				c.qty = $i.val();
				r.qty = String(this.colorSum(r) || "");
				$el.find(".tw-qty").val(r.qty);
				this.paintTotal();
			}
			this.touch();
		});
		$el.on("click", ".tw-sub-del", (e) => {
			r.colors.splice(tw_int($(e.currentTarget).closest(".tw-sub").attr("data-i")), 1);
			this.paintRow(r);
			this.paintTotal();
			this.touch();
		});
		if (split) this.loadColors(r);
		$el.on("click", ".tw-row-del", () => {
			$el.remove();
			this.rows = this.rows.filter((x) => x !== r);
			if (!this.rows.length) { const n = this.newRow(); this.rows.push(n); this.paintRow(n); }
			this.paintTotal();
			this.touch();
		});
	}

	setOrder(r, o) {
		r.order = o;
		this.paintRow(r);
		this.touch();
		r.$el.find(r.colors.length ? ".tw-sub-qty" : ".tw-qty").first().trigger("focus");
	}

	paintTotal() {
		const total = this.rows.reduce((s, r) => s + Math.max(0, tw_int(r.qty)), 0);
		this.$w.find(".tw-total").html(`${this.rows.length} ${__("款")} · ${__("外发合计")} <b>${total}</b> ${__("件")}`);
	}

	collectLines() {
		const lines = [];
		for (let i = 0; i < this.rows.length; i++) {
			const r = this.rows[i];
			const n = __("第 {0} 行：", [i + 1]);
			const colors = [];
			for (let j = 0; j < (r.colors || []).length; j++) {
				const c = r.colors[j], color = (c.color || "").trim();
				if (!color && !tw_int(c.qty) && !tw_int(c.packages)) continue;
				const m = n + __("颜色第 {0} 行：", [j + 1]);
				if (!color) { frappe.msgprint(m + __("请填颜色")); return null; }
				if (tw_int(c.qty) <= 0) { frappe.msgprint(m + __("请填件数")); return null; }
				colors.push({ color_name: color, package_count: Math.max(0, tw_int(c.packages)), qty: tw_int(c.qty) });
			}
			const qty = colors.length ? colors.reduce((s, c) => s + c.qty, 0) : tw_int(r.qty);
			const blank = !r.order && !r.process && !qty;
			if (blank && this.rows.length > 1) continue;
			if (!r.order) { frappe.msgprint(n + __("请搜索款号")); return null; }
			if (!r.process) { frappe.msgprint(n + __("请选择工序")); return null; }
			if (qty <= 0) { frappe.msgprint(n + __("请填写外发数量")); return null; }
			lines.push({ production_order: r.order.name, process: r.process, qty, colors });
		}
		if (!lines.length) { frappe.msgprint(__("请至少填写一行")); return null; }
		return lines;
	}

	async save() {
		if (!this.stage || !this.group) { frappe.msgprint(__("请先选择类别和组别")); return; }
		if (this.saving) return;
		const lines = this.collectLines();
		if (!lines) return;
		this.keepMeta();
		this.saving = true;
		this.d.get_primary_btn().prop("disabled", true);
		try {
			await tw_photos_ready(this.photos);
			const s = await frappe.xcall(TW_API + "save_shipment", {
				name: this.name || null, stage: this.stage, work_group: this.group, lines,
				dispatch_time: tw_local_to_server(this.when || ""), remarks: this.remarks || "",
				package_count: this.packages || "", plate_no: this.plate || "", photos: this.photos,
			});
			this.name = s.name;
			this.dirty = false;
			frappe.show_alert({ message: __("已保存发货单 {0}", [s.name]), indicator: "blue" });
			this.paint();
		} finally {
			this.saving = false;
			this.d.get_primary_btn().prop("disabled", false);
		}
	}

	submit() {
		const total = this.rows.reduce((s, r) => s + Math.max(0, tw_int(r.qty)), 0);
		const lines = this.rows.filter((r) => r.order).map((r) => `<div>${tw_esc(r.order.style_no || r.order.name)} · ${tw_esc(r.process)} · <b>${tw_int(r.qty)}</b>${
			(r.colors || []).filter((c) => (c.color || "").trim() && tw_int(c.qty) > 0).map((c) => `<div style="padding-left:14px;font-size:12.5px">└ ${tw_esc(c.color)}${tw_int(c.packages) ? " · " + tw_int(c.packages) + __("包") : ""} · ${tw_int(c.qty)}${__("件")}</div>`).join("")}</div>`).join("");
		tw_signature_dialog({
			title: __("发货人签名"),
			okLabel: __("确认发货"),
			summary: `<div class="tw-sig-sum"><b>${tw_esc(this.name)}</b> · ${tw_esc(this.stage)} · ${__("组别")} ${tw_esc(this.group)} · ${__("合计")} <b>${total}</b> ${__("件")}
				<div style="margin-top:6px;color:#475569">${lines}</div>
				<div style="margin-top:6px;color:#b45309;font-size:12.5px">${__("确认发货后不能修改，只有经理可以取消。")}</div></div>`,
			onConfirm: async (sig) => {
				const info = await frappe.xcall(TW_API + "confirm_shipment", { name: this.name, signature: sig });
				this.changedBoard = true;
				frappe.show_alert({ message: __("已确认发货，状态：在途"), indicator: "green" }, 6);
				this.board.activeStage = this.stage;
				this.paintStatus(info);
			},
		});
	}

	async showStatus(name) {
		const info = await frappe.xcall(TW_API + "get_shipment_status", { name });
		this.name = name;
		this.paintStatus(info);
	}

	paintStatus(info) {
		/* 确认发货后：显示在途 + 由哪个分厂的收货员在 App 签收（扫码签收已停用） */
		const $w = this.$w.off().empty();
		this.qr = info;
		const who = info.factory
			? __("等分厂「{0}」的收货员登录 App 签收", [tw_esc(info.factory)])
			: `<span style="color:#b91c1c;font-weight:700">${__("组别 {0} 还没有登记分厂，收货员看不到这张单。请主管在「分厂」里登记这个组别和收货员。", [tw_esc(info.work_group)])}</span>`;
		const signed = info.status === "已签收"
			? `<div class="tw-qr-meta">✓ ${tw_esc(info.receiver_name || "")} · ${tw_esc(info.received_at || "")}</div>` : "";
		$w.html(`<div class="tw-qr-panel">
			<div class="st"${info.status === "已签收" ? ' style="background:#dcfce7;color:#15803d"' : ""}>${tw_esc(info.status)}</div>
			<div style="font-size:16px;font-weight:800">${tw_esc(info.name)} · ${tw_esc(info.stage)} · ${__("组别")} ${tw_esc(info.work_group)} · ${info.total_qty} ${__("件")}</div>
			${info.package_count || info.plate_no ? `<div class="tw-qr-meta">${info.package_count ? __("包数") + " " + tw_int(info.package_count) : ""}${info.package_count && info.plate_no ? " · " : ""}${info.plate_no ? __("车牌") + " " + tw_esc(info.plate_no) : ""}</div>` : ""}
			${info.is_transfer ? `<div class="tw-card-xfer">${__("组别 {0} 转发过来", [tw_esc(info.from_group)])}</div>` : ""}
			${info.status === "在途" ? `<div style="margin:10px 0 4px;font-size:14.5px">${who}</div>` : ""}
			${signed}
			${tw_thumbs(info.photos)}
		</div>`);
		this.paintButton();
	}

	deleteDraft() {
		frappe.confirm(__("删除草稿 {0}？", [this.name]), async () => {
			await frappe.xcall(TW_API + "delete_draft", { name: this.name });
			frappe.show_alert({ message: __("已删除草稿"), indicator: "orange" });
			this.reset();
			this.paint();
		});
	}
}

/* 收货：搜索在外的外发单 → 填收回数量（可按细数） */
class TransitReceiveDialog {
	constructor(board, dispatchName) {
		this.board = board;
		this.preselect = dispatchName || "";
		this.current = null;
		this.values = {};
		this.saving = false;
		this.filters = { stages: [], work_groups: [], processes: [] };
	}

	paintFilters() {
		const f = this.filters, $w = this.$w;
		$w.find(".tw-rf-stage button").each(function () { $(this).toggleClass("active", f.stages.includes($(this).attr("data-v"))); });
		$w.find(".tw-rf-group").attr("aria-pressed", String(!!f.work_groups.length))
			.text(f.work_groups.length ? __("组别") + "：" + f.work_groups.join("、") : __("组别"));
		$w.find(".tw-rf-process").attr("aria-pressed", String(!!f.processes.length))
			.text(f.processes.length ? __("工序") + "：" + f.processes.join("、") : __("工序"));
		$w.find(".tw-rf-reset").toggle(!!(f.stages.length || f.work_groups.length || f.processes.length));
	}

	show() {
		const d = this.d = new frappe.ui.Dialog({
			title: __("收货 · 从组别收回"),
			size: "large",
			fields: [{ fieldtype: "HTML", fieldname: "body" }],
		});
		const $w = this.$w = d.fields_dict.body.$wrapper;
		$w.html(`<div class="tw-recv-find">
				<div class="tw-recv-filters">
					<div class="tw-seg tw-rf-stage">${TW_STAGES.map((s) => `<button type="button" data-v="${s}">${__(s)}</button>`).join("")}</div>
					<button type="button" class="tw-f-btn tw-rf-group" aria-pressed="false">${__("组别")}</button>
					<button type="button" class="tw-f-btn tw-rf-process" aria-pressed="false">${__("工序")}</button>
					<button type="button" class="tw-f-reset tw-rf-reset">${__("重置")}</button>
				</div>
				<input type="search" class="form-control tw-dlg-search" placeholder="${__("搜索款号 / 组别 / 工序 / 外发单号")}">
			</div>
			<div class="tw-results"></div><div class="tw-recv"></div>`);
		this.$results = $w.find(".tw-results");
		this.$recv = $w.find(".tw-recv");
		const research = () => { this.paintFilters(); this.search($w.find(".tw-dlg-search").val()); };
		let timer;
		$w.on("input", ".tw-dlg-search", (e) => { clearTimeout(timer); timer = setTimeout(() => this.search(e.target.value), 300); });
		// 织机 / 缝盘 / 后整 可多选，再点一次取消
		$w.on("click", ".tw-rf-stage button", (e) => {
			const v = $(e.currentTarget).attr("data-v");
			const f = this.filters;
			f.stages = f.stages.includes(v) ? f.stages.filter((x) => x !== v) : f.stages.concat(v);
			research();
		});
		$w.on("click", ".tw-rf-group", () => {
			const st = this.filters.stages;
			const tab = st.length && !st.includes("织机") ? "缝盘" : "织机";
			tw_pick_groups(this.board.groupRows, this.filters.work_groups, tab, (v) => { this.filters.work_groups = v; research(); });
		});
		$w.on("click", ".tw-rf-process", () => tw_pick_processes(this.filters.processes, this.filters.stages, (v) => { this.filters.processes = v; research(); }));
		$w.on("click", ".tw-rf-reset", () => { this.filters = { stages: [], work_groups: [], processes: [] }; research(); });
		this.paintFilters();
		this.$results.on("click", ".tw-result", (e) => this.select($(e.currentTarget).attr("data-name")));
		d.set_primary_action(__("签字收货"), () => this.submit());
		d.$wrapper.one("hidden.bs.modal", () => d.$wrapper.remove());
		d.show();
		if (this.preselect) this.select(this.preselect);
		else this.search("");
	}

	async search(q) {
		if (this.current) return;
		this.$w.find(".tw-recv-find").show();
		const req = (this.seq = (this.seq || 0) + 1);
		const f = this.filters;
		const rows = await frappe.xcall(TW_API + "get_open_dispatches", {
			query: (q || "").trim(), stages: f.stages, work_groups: f.work_groups, processes: f.processes,
		});
		if (req !== this.seq) return;
		const filtered = f.stages.length || f.work_groups.length || f.processes.length;
		if (!rows.length) {
			this.$results.html(`<div class="tw-empty">${filtered ? __("筛选条件下没有在外未收齐的外发单") : __("没有在外未收齐的外发单")}</div>`).show();
			return;
		}
		this.$results.html(rows.map((r) => `<button type="button" class="tw-result" data-name="${tw_esc(r.name)}">
			<div style="display:flex;justify-content:space-between;gap:8px"><strong>${tw_esc(r.style_no)}</strong>
			<span style="color:#dc2626;font-weight:700">${__("欠")} ${r.owed_qty}</span></div>
			${r.from_group ? `<div class="tw-card-xfer" style="margin-top:0">${__("转自")} ${tw_esc(r.from_group)}</div>` : ""}
			<div class="text-muted small">${tw_esc(r.stage)} · ${__("组别")} ${tw_esc(r.work_group)} · ${tw_esc(r.work_process)} · ${__("发")} ${r.qty} · ${tw_esc(tw_short_dt(r.dispatch_time))}</div>
			</button>`).join("")).show();
	}

	async select(name) {
		this.seq = (this.seq || 0) + 1; // 丢掉还没回来的搜索结果
		this.$results.hide();
		this.$w.find(".tw-recv-find").hide();
		this.$recv.html(`<div class="tw-loading">${__("加载中…")}</div>`);
		const r = await frappe.xcall(TW_API + "get_dispatch", { name });
		this.current = r;
		this.values = {};
		const x = r.dispatch;
		const owed = tw_int(x.owed_qty);
		const colors = r.colors || [];
		const byColor = colors.length > 0;  // 外发单分了颜色：按颜色一行一行收回
		const hist = (r.receipts || []).map((h) => `<div>${tw_esc(tw_short_dt(h.receipt_time))} · ${__("收")} <b>${h.qty}</b> · ${tw_esc(h.name)}</div>`).join("");
		this.$recv.html(`
			<div class="tw-order-head"><b>${tw_esc(x.style_no)}</b><span>${tw_esc(x.stage)} · ${__("组别")} ${tw_esc(x.work_group)} · ${tw_esc(x.work_process)}</span>
				<span>${tw_esc(x.name)} · ${__("发出")} ${tw_esc(tw_short_dt(x.dispatch_time))}</span>
				<a class="small" style="margin-left:auto" data-act="back">${__("换一张")}</a></div>
			<div class="tw-recv-stats">
				<div class="tw-stat"><label>${__("已外发")}</label><b>${x.qty}</b></div>
				<div class="tw-stat"><label>${__("已收回")}</label><b>${x.received_qty}</b></div>
				<div class="tw-stat ${owed > 0 ? "owed" : "done"}"><label>${__("欠数")}</label><b>${owed}</b></div>
			</div>
			${x.from_group ? `<div class="tw-card-xfer">${__("组别 {0} 转来", [tw_esc(x.from_group)])} · ${tw_esc(x.source_dispatch || "")}</div>` : ""}
			${tw_int(x.transferred_qty) ? `<div class="tw-card-xfer">${__("组别转给别的组别 {0} 件，那部分在接手组别的外发单里收回", [tw_int(x.transferred_qty)])}</div>` : ""}
			${owed > 0 ? `<div class="tw-recv-qty"><div><label class="small text-muted">${byColor ? __("本次收回合计（按颜色自动加）") : __("本次收回（件）")}</label>
				<input type="number" min="1" max="${owed}" step="1" inputmode="numeric" class="form-control tw-recv-input" ${byColor ? "readonly" : ""}></div>
				<button type="button" class="btn btn-default tw-recv-all" style="height:44px">${__("全部收回")} ${owed}</button></div>
				${byColor ? `<div class="tw-recv-colors"><div class="tw-rc-row head"><div>${__("颜色")}</div><div>${__("外发 / 已收 / 欠")}</div><div style="text-align:right">${__("本次收回")}</div></div>
					${colors.map((c, i) => `<div class="tw-rc-row ${c.owed_qty > 0 ? "" : "done"}"><div class="c-info"><b>${tw_esc(c.color_name)}</b>${c.package_count ? ` <small>${c.package_count}${__("包")}</small>` : ""}</div>
						<div class="c-info"><small>${__("发")} ${c.qty} · ${__("收")} ${c.received_qty} · </small><b style="color:${c.owed_qty > 0 ? "#b91c1c" : "#15803d"}">${__("欠")} ${c.owed_qty}</b></div>
						<div class="c-in"><input type="number" min="0" max="${c.owed_qty}" step="1" inputmode="numeric" class="form-control tw-rc-input" data-i="${i}" placeholder="0" ${c.owed_qty > 0 ? "" : "disabled"}></div></div>`).join("")}</div>` : ""}
				${!byColor && r.cells.length ? `<label style="margin-top:10px;display:flex;gap:6px;align-items:center;font-weight:600"><input type="checkbox" class="tw-recv-bd"> ${__("按细数收货")}</label><div class="tw-recv-matrix"></div>` : ""}
				<div class="tw-meta-row"><div><label>${__("收货时间")}</label><input type="datetime-local" class="form-control tw-when" value="${tw_now_local()}"></div>
				<div><label>${__("备注")}</label><input type="text" class="form-control tw-remarks" placeholder="${__("可不填")}"></div></div>`
			: `<div class="tw-empty">${__("这张外发单已收齐")}</div>`}
			<div class="tw-history">${hist ? `<div class="text-muted">${__("收货记录")}</div>` + hist : ""}</div>
			<div style="margin-top:10px"><a data-act="open">${__("打开外发单")} →</a></div>`);
		this.d.get_primary_btn().toggle(owed > 0);
		this.$recv.off("click").on("click", "[data-act=back]", () => { this.current = null; this.$recv.empty(); this.d.get_primary_btn().show(); this.search(this.$w.find(".tw-dlg-search").val()); });
		this.$recv.on("click", "[data-act=open]", () => { this.d.hide(); frappe.set_route("Form", "Transit Dispatch", x.name); });
		this.$recv.on("input", ".tw-rc-input", () => {
			let sum = 0;
			this.$recv.find(".tw-rc-input").each(function () { sum += Math.max(0, tw_int(this.value)); });
			this.$recv.find(".tw-recv-input").val(sum || "");
		});
		this.$recv.on("click", ".tw-recv-all", () => {
			if (byColor) {
				this.$recv.find(".tw-rc-input").each(function () { const c = colors[tw_int($(this).attr("data-i"))]; $(this).val(c.owed_qty || ""); });
				this.$recv.find(".tw-rc-input").first().trigger("input");
			} else if (this.$recv.find(".tw-recv-bd").prop("checked")) {
				this.$recv.find(".tw-recv-matrix input").each(function () { $(this).val($(this).attr("data-owed")).trigger("input"); });
			} else this.$recv.find(".tw-recv-input").val(owed);
		});
		this.$recv.on("change", ".tw-recv-bd", (e) => {
			const on = e.target.checked;
			this.$recv.find(".tw-recv-input").prop("readonly", on);
			if (!on) { this.values = {}; this.$recv.find(".tw-recv-matrix").empty(); return; }
			const owedBy = {}, rows = [], seen = {};
			r.cells.forEach((c) => {
				const k = tw_cell_key(c.po_no, c.color_name, c.size_code);
				owedBy[k] = c.owed_qty;
				const rk = c.po_no + "\x1f" + c.color_name;
				if (!seen[rk]) { seen[rk] = 1; rows.push({ po_no: c.po_no, color_name: c.color_name }); }
			});
			const $m = tw_input_matrix(rows, r.sizes, (k) => (k in owedBy ? __("欠") + " " + owedBy[k] : null), this.values,
				(sum) => this.$recv.find(".tw-recv-input").val(sum || ""));
			$m.find("input").each(function () { const k = $(this).attr("data-key"); $(this).attr("data-owed", owedBy[k] || 0).attr("max", owedBy[k] || 0); });
			this.$recv.find(".tw-recv-matrix").empty().append($m);
		});
	}

	async submit() {
		if (!this.current) { frappe.msgprint(__("请先选择外发单")); return; }
		if (this.saving) return;
		const qty = tw_int(this.$recv.find(".tw-recv-input").val());
		if (qty <= 0) { frappe.msgprint(__("请填写收回数量")); return; }
		const byCell = this.$recv.find(".tw-recv-bd").prop("checked");
		const disp = this.current.dispatch;
		const colorRows = [];
		const sent = this.current.colors || [];
		for (const el of this.$recv.find(".tw-rc-input").toArray()) {
			const c = sent[tw_int($(el).attr("data-i"))], v = tw_int(el.value);
			if (v <= 0) continue;
			if (v > c.owed_qty) { frappe.msgprint(__("{0} 只欠 {1} 件，不能收 {2} 件", [tw_esc(c.color_name), c.owed_qty, v])); return; }
			colorRows.push({ color_name: c.color_name, qty: v });
		}
		if (qty > tw_int(disp.owed_qty)) { frappe.msgprint(__("本次收回 {0} 件，超过欠数 {1} 件", [qty, tw_int(disp.owed_qty)])); return; }
		const args = {
			dispatch: disp.name,
			qty,
			items: byCell ? tw_values_to_items(this.values) : [],
			colors: colorRows,
			receipt_time: tw_local_to_server(this.$recv.find(".tw-when").val()),
			remarks: this.$recv.find(".tw-remarks").val() || "",
		};
		this.saving = true;
		this.d.get_primary_btn().prop("disabled", true);
		let name = "";
		try {
			// 签字收货：必须签名才能收货（后台也拦）
			const ok = await tw_signature_dialog({
				title: __("收货人签名"),
				okLabel: __("确认收货"),
				summary: `<div class="tw-sig-sum"><b>${tw_esc(disp.style_no || disp.production_order)}</b> · ${tw_esc(disp.stage)} · ${__("组别")} ${tw_esc(disp.work_group)} · ${tw_esc(disp.work_process)}
					<div style="margin-top:6px;color:#475569">${__("本次收回")} <b>${qty}</b> ${__("件")} · ${tw_esc(disp.name)}</div>
					${colorRows.map((c) => `<div style="padding-left:14px;font-size:12.5px;color:#475569">└ ${tw_esc(c.color_name)} · ${c.qty}${__("件")}</div>`).join("")}
					<div style="margin-top:6px;color:#b45309;font-size:12.5px">${__("请核对数量后签字，签字后即收货。")}</div></div>`,
				onConfirm: async (sig) => { name = await frappe.xcall(TW_API + "create_receipt", Object.assign({ signature: sig }, args)); },
			});
			if (!ok) return;
			this.d.hide();
			frappe.show_alert({ message: __("已收货：") + name + " · " + qty + __(" 件"), indicator: "green" }, 6);
			this.board.load();
		} finally {
			this.saving = false;
			this.d.get_primary_btn().prop("disabled", false);
		}
	}
}

/* 收片（国内来片）：选款号 → 多条 组别（JTL / CN）+ 类型（织片 / 成衣）+ 颜色（可不填）+ 件数 → 保存收片单 */
const TW_PIECE_GROUPS = [["JTL", "jtl"], ["CN", "cn"]];
const TW_PIECE_TYPES = [["织片", "k1"], ["成衣", "k2"]];

class TransitPieceDialog {
	constructor(board) {
		this.board = board;
		this.order = null;
		this.colors = [];
		this.rows = [];
		this.saving = false;
	}

	show() {
		const d = this.d = new frappe.ui.Dialog({
			title: __("收片 · 国内来片"),
			size: "large",
			fields: [{ fieldtype: "HTML", fieldname: "body" }],
		});
		const $w = this.$w = d.fields_dict.body.$wrapper;
		$w.html(`<div class="tw-pc-pick">
				<div class="tw-section-title"><span class="tw-step-no">1</span>${__("选择款号")}</div>
				<input type="search" class="form-control tw-dlg-search" placeholder="${__("搜索款号 / 生产单号")}">
				<div class="tw-results"></div>
				<div class="tw-pc-recent"></div>
			</div>
			<div class="tw-pc-form" style="display:none"></div>`);
		this.$pick = $w.find(".tw-pc-pick");
		this.$form = $w.find(".tw-pc-form");
		tw_bind_order_search(d, $w, (o) => this.selectOrder(o), () => {});
		d.set_primary_action(__("签字提交"), () => this.submit());
		d.get_primary_btn().hide();
		d.$wrapper.one("hidden.bs.modal", () => d.$wrapper.remove());
		d.show();
		this.loadRecent();
	}

	async loadRecent() {
		let rows = [];
		try { rows = await frappe.xcall(TW_API + "list_piece_arrivals", { limit: 8 }); } catch (e) { return; }
		if (!rows.length) return;
		const html = rows.map((r) => {
			const lines = (r.items || []).map((it) => `${tw_esc(it.work_group)} · ${tw_esc(it.piece_type)}${it.color_name ? " · " + tw_esc(it.color_name) : ""} <b>${tw_int(it.qty)}</b>`).join("　");
			return `<button type="button" class="tw-ship-card" data-name="${tw_esc(r.name)}"><span style="min-width:0">
				<b>${tw_esc(r.style_no || r.production_order)}</b>${r.docstatus ? "" : ` <span class="tw-pc-draft">${__("草稿·未签字")}</span>`}<small>${tw_esc(tw_short_dt(r.arrival_time))} · ${tw_esc(r.name)}${r.signed_by ? " · " + __("签字") + " " + tw_esc(r.signed_by) : ""}</small>
				<div class="lines">${lines}</div></span><span style="font-weight:800;white-space:nowrap">${tw_int(r.total_qty)} ${__("件")}</span></button>`;
		}).join("");
		this.$pick.find(".tw-pc-recent").html(`<div class="tw-ship-list"><div class="tw-ship-head">${__("最近收片（点击查看）")}</div>${html}</div>`)
			.off("click").on("click", ".tw-ship-card", (e) => { this.d.hide(); frappe.set_route("Form", "Transit Piece Arrival", $(e.currentTarget).attr("data-name")); });
	}

	newRow() {
		const last = this.rows[this.rows.length - 1];
		// 新的一条沿用上一条的组别 / 类型，一般只换颜色和件数
		return { work_group: last ? last.work_group : "", piece_type: last ? last.piece_type : "", color_name: "", qty: "" };
	}

	async selectOrder(o) {
		this.order = o;
		this.colors = [];
		if (!this.rows.length) this.rows = [this.newRow()];
		this.$pick.hide();
		this.$form.show();
		this.d.get_primary_btn().show();
		this.paint();
		try {
			this.colors = await frappe.xcall(TW_API + "get_piece_colors", { production_order: o.name });
		} catch (e) {
			this.colors = [];
		}
		if (this.order === o) this.paintColors();
	}

	paint() {
		const o = this.order;
		this.$form.html(`
			<div class="tw-order-head"><b>${tw_esc(o.style_no || o.name)}</b><span>${tw_esc(o.name)}${o.qty ? " · " + __("订单数") + " " + tw_int(o.qty) : ""}</span>
				<a class="small" style="margin-left:auto" data-act="change">${__("换款号")}</a></div>
			<div class="tw-section-title" style="margin-top:12px"><span class="tw-step-no">2</span>${__("收片明细")}</div>
			<div class="tw-pc-note">${__("国内来片：每条选组别、类型，颜色可不填，填件数。不同颜色点「再加一条」。")}</div>
			<div class="tw-pc-head"><span>${__("组别")}</span><span>${__("类型")}</span><span>${__("颜色（可不填）")}</span><span style="text-align:right">${__("件数")}</span><span></span></div>
			<div class="tw-pc-rows"></div>
			<datalist id="tw-pc-colors"></datalist>
			<button type="button" class="tw-add-line" data-act="add">＋ ${__("再加一条（另一个颜色）")}</button>
			<div class="tw-total"></div>
			<div class="tw-meta-row"><div><label>${__("收片时间")}</label><input type="datetime-local" class="form-control tw-when" value="${tw_now_local()}"></div>
				<div><label>${__("备注")}</label><input type="text" class="form-control tw-remarks" placeholder="${__("可不填")}"></div></div>`);
		this.paintRows();
		this.paintColors();
		const $f = this.$form;
		$f.off();
		$f.on("click", "[data-act=change]", () => {
			this.order = null;
			this.$form.hide().empty();
			this.$pick.show();
			this.d.get_primary_btn().hide();
			this.$pick.find(".tw-dlg-search").trigger("focus");
		});
		$f.on("click", "[data-act=add]", () => {
			this.rows.push(this.newRow());
			this.paintRows();
			this.$form.find(".tw-pc-row").last().find(this.rows[this.rows.length - 1].work_group ? ".tw-pc-color" : ".c-grp button").first().trigger("focus");
		});
		$f.on("click", ".tw-pc-del", (e) => {
			this.rows.splice(tw_int($(e.currentTarget).closest(".tw-pc-row").attr("data-i")), 1);
			if (!this.rows.length) this.rows.push(this.newRow());
			this.paintRows();
		});
		$f.on("click", ".tw-seg button", (e) => {
			const $b = $(e.currentTarget);
			const i = tw_int($b.closest(".tw-pc-row").attr("data-i"));
			this.rows[i][$b.parent().attr("data-f")] = $b.attr("data-v");
			$b.addClass("active").siblings().removeClass("active");
			$b.closest(".tw-pc-row").css("border-color", "");
		});
		$f.on("input", ".tw-pc-color, .tw-pc-qty", (e) => {
			const $i = $(e.currentTarget);
			const i = tw_int($i.closest(".tw-pc-row").attr("data-i"));
			this.rows[i][$i.hasClass("tw-pc-qty") ? "qty" : "color_name"] = $i.val();
			this.paintTotal();
		});
	}

	paintColors() {
		this.$form.find("#tw-pc-colors").html(this.colors.map((c) => `<option value="${tw_esc(c)}"></option>`).join(""));
	}

	paintRows() {
		const seg = (field, opts, cur) => `<div class="tw-seg" data-f="${field}">${opts.map(([v, cls]) =>
			`<button type="button" class="${cls} ${cur === v ? "active" : ""}" data-v="${tw_esc(v)}">${tw_esc(v)}</button>`).join("")}</div>`;
		this.$form.find(".tw-pc-rows").html(this.rows.map((r, i) => `<div class="tw-pc-row" data-i="${i}">
			<div class="c-grp">${seg("work_group", TW_PIECE_GROUPS, r.work_group)}</div>
			<div class="c-kind">${seg("piece_type", TW_PIECE_TYPES, r.piece_type)}</div>
			<div class="c-color"><input type="text" class="form-control tw-pc-color" list="tw-pc-colors" placeholder="${__("颜色（可不填）")}" value="${tw_esc(r.color_name)}"></div>
			<div class="c-qty"><input type="number" min="1" step="1" inputmode="numeric" class="form-control tw-pc-qty" placeholder="${__("件数")}" value="${tw_esc(r.qty)}"></div>
			<div class="c-del"><button type="button" class="tw-pc-del" title="${__("删除这条")}" ${this.rows.length < 2 ? "disabled" : ""}>×</button></div>
		</div>`).join(""));
		this.paintTotal();
	}

	paintTotal() {
		const filled = this.rows.filter((r) => tw_int(r.qty) > 0);
		const total = filled.reduce((a, r) => a + tw_int(r.qty), 0);
		this.$form.find(".tw-total").html(`${filled.length} ${__("条")} · ${__("合计")} <b>${total}</b> ${__("件")}`);
	}

	async submit() {
		if (this.saving || !this.order) return;
		const lines = [];
		let bad = -1;
		this.rows.forEach((r, i) => {
			const blank = !String(r.color_name || "").trim() && String(r.qty || "").trim() === "";
			if (blank) return;
			if (bad < 0 && (!r.work_group || !r.piece_type || tw_int(r.qty) <= 0)) bad = i;
			lines.push({ work_group: r.work_group, piece_type: r.piece_type, color_name: String(r.color_name || "").trim(), qty: tw_int(r.qty) });
		});
		if (bad >= 0) {
			const r = this.rows[bad];
			const what = !r.work_group ? __("组别") : !r.piece_type ? __("类型") : __("件数");
			this.$form.find(`.tw-pc-row[data-i=${bad}]`).css("border-color", "#dc2626");
			frappe.msgprint(__("第 {0} 条还没填{1}", [bad + 1, what]));
			return;
		}
		if (!lines.length) { frappe.msgprint(__("请至少填写一条收片记录")); return; }
		const args = {
			production_order: this.order.name,
			lines,
			arrival_time: tw_local_to_server(this.$form.find(".tw-when").val()),
			remarks: this.$form.find(".tw-remarks").val() || "",
		};
		const total = lines.reduce((a, l) => a + l.qty, 0);
		this.saving = true;
		this.d.get_primary_btn().prop("disabled", true);
		let r = null;
		try {
			// 签字提交：收片人签名后保存并提交（提交后锁定，后台也拦没签名的）
			const ok = await tw_signature_dialog({
				title: __("收片人签名"),
				okLabel: __("确认提交"),
				summary: `<div class="tw-sig-sum"><b>${tw_esc(this.order.style_no || this.order.name)}</b> · ${lines.length} ${__("条")}
					<div style="margin-top:6px;color:#475569">${__("合计")} <b>${total}</b> ${__("件")}</div>
					<div style="margin-top:6px;color:#b45309;font-size:12.5px">${__("请核对件数后签字，签字后即提交，不能再改。")}</div></div>`,
				onConfirm: async (sig) => { r = await frappe.xcall(TW_API + "create_piece_arrival", Object.assign({ signature: sig }, args)); },
			});
			if (!ok) return;
			this.d.hide();
			frappe.show_alert({ message: __("已签字提交收片：") + tw_esc(r.style_no) + " · " + r.total_qty + __(" 件") + " · " + r.name, indicator: "green" }, 6);
		} finally {
			this.saving = false;
			this.d.get_primary_btn().prop("disabled", false);
		}
	}
}
