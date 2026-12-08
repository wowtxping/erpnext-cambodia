# Knitwear Shipping

## 出货派车

Desk 的「出货派车」工作区包含派车单和 `/desk/export-dispatch` 看板。船务总览、进出口单据和许可证页面也提供入口。

1. 船务使用 `Shipping User` 或 `Shipping Manager` 新建卡车派车单。在明细中用款号、生产单号或出口 PO 搜索生产单。系统带出客户、款号、PO 和订单件数。可填写预计箱数并覆盖预计件数。同一天可用一张单约多辆车并登记多个客户的明细，也可为每个客户分别建单。
2. 船务签发凭据后下载 PDF。填写卡车公司邮箱时，可从表单起草邮件，把下载的 PDF 附上后自行发送。签发后通过「修改卡车数量」重新签名。后续凭据沿用主编号并追加 `-1`、`-2`。可下载历史签名凭据。已确认出货的凭据保留历史。
3. 使用 `Export Warehouse` 从看板的待出货队列打开派车单。按明细登记实际箱数和件数，并一次确认该单实际出货。
4. 使用 `Export Finance` 在已出货单登记货代发票号、收票日期和付款日期。船务可以在看板跟进。已收发票或已付款的单据从对应待办统计移除。
5. 看板支持按日、周、月统计，周一为每周起始。卡车数按约车日和当前签发版本计算。出口 PO、箱件数与货代费待办按实际出货日计算。PO 在所选区间内按客户和 PO 去重，仅计入有实际出货的明细。点击指标看对应明细。

新建或编辑派车草稿时，用「装箱尺寸与车型」按款号录入箱型。每组可填写长、宽、高（cm）与箱数，也可填写箱数和该组总体积（m³）。「应用装箱明细」更新预计箱数与体积。全部款号都录入后显示车型建议。按 2.5 吨 13 m³、5 吨 26.5 m³、10 吨 53 m³，先减少总车数，再减少剩余容积。建议只按体积计算，派车人另行确认所约车数和其他装载条件。

后台每日 08:00 按站点时区扫描。出货满 7 天未收票、满 14 天未付款分别生成 Desk 通知。每个单据、提醒类型和有权收件人最多一次。启用站点调度器后任务才会自动运行。站点停用调度器期间，看板仍可查询当前超期状态。

本功能沿用现有 App 的可选本地安装入口。已安装 App 的本地站点在核对 `localhost` 后迁移。首次启动专用空站点可用 `./local/up.sh --with-shipping`。已存在且未安装 App 的本地站点可执行 `./local/dc.sh exec -T backend bench --site localhost install-app knitwear_shipping`。迁移后通过站点正常权限管理分配成品仓和财务角色。安装钩子为船务角色补充缺失的生产单读取权限，保留既有角色权限配置。

## 批文与进出口单据原型


Independent Frappe app with draft-oriented shipping document, permit and allocation schemas. No real records are included in the app itself. The nine controllers currently accept a blank company or the hard-coded value `EXAMPLE KNITWEAR CO., LTD.` and reject other nonblank values; this is not a validated company mapping or operational authorization policy. The permitted company scope requires independent confirmation.

Server-side hooks block submission of all nine submittable DocTypes: CDC Permit, OPA Permit, Shipping Import Document, Shipping Export Document, Shipping Allocation, Shipping Weight Confirmation, Shipping Permit Usage, Shipping Permit Baseline, and Shipping Import Invoice. This includes all export destinations, including USA and Canada. Drafts permit data entry subject to validation: review identity, review time and review status markers must be empty; a permit baseline status must be blank or Unknown, not Confirmed. Evidence and baseline quantities can be entered without certifying a review. No authenticated review workflow exists. Do not bypass hooks with direct database writes.

Documents are data capture only; they do not calculate operational balances, certify approvals or enforce regulatory compliance. OCR fields are untrusted drafts, not approved values. CIF subtotals and export FOB values are separate and never automatically combined. No integrated quota ledger, conversion, cross-document consistency or role isolation is implemented or verified. Role fixtures and DocType permissions require installation and effective-permission testing in an isolated Frappe site before use.

Local mechanical checks only; no site installation or deployment was performed.

## Offline reporting preview

`knitwear_shipping.domain.reporting.preview(import_permits, import_ledger,
weight_ledger, opa_export_permits, opa_export_ledger)` is a standalone,
read-only calculation over caller-supplied synthetic domain objects. Each ledger
must be an immutable tuple in event order; permit collections are materialized
once. It validates each stream using the existing domain reconciliation rules,
including reversals and intermediate balances. It does not connect to Frappe,
read or write a database, authorize users, or enable submissions.

The `imports` result has one row per shared permit, with approved quantity,
active historical baseline, known-stream consumption and remaining in that
permit's unit; nested brand consumption has no separate quota balance. Monetary
amounts are separated by currency and net weight is in kg. `opa_exports` reports
finished pieces independently of OPA import panel quantities. `weights` reports
manual opening, inflow, use and balance in kg for each supplied brand/category;
it does not infer inflows or usage from other streams. A `None` baseline or
remaining means unknown, not zero. Baselines represent opening positions excluding
all events in the corresponding stream. Reversals remove prior events from totals.
Each stream has its own event identity namespace. These numbers describe only the
inputs provided: they do not establish complete or authentic history, regulatory
approval, lot-level provenance, or operational availability. This preview is not
an operational report and is not a substitute for the unimplemented adapter,
transactional validation, or an isolated-site permission and integration review.
