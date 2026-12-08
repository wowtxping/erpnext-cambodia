# 核心数据模型与字段约束（DATA_MODEL）

> 更新频率：**字段、表结构或状态流转变更时**同步更新，防止字段重名、语义误用或元数据冲突。
> 最后更新：2026-11-30（基于本地站点已验证元数据与代码，版本 `1.3.0`）。

---

## 1. 核心业务关系图

```mermaid
erDiagram
    PRODUCTION_ORDER["Production Order (custom=1, field:order_no)"] ||--o{ QUALITY_INSPECTION : "production_order"
    PRODUCTION_ORDER ||--o{ QC_INSPECTION_TASK : "production_order"
    PRODUCTION_ORDER ||--o{ QC_PATROL_REPORT : "production_order (13类报告)"
    PRODUCTION_ORDER ||--o{ PIECE_RATE_APPROVAL : "production_order"
    PRODUCTION_ORDER ||--o{ PIECE_COST : "production_order"
    PRODUCTION_ORDER ||--o| COMPLETION_ORDER : "production_order (unique=1)"

    QUALITY_INSPECTION ||--o{ QC_DEFECT_LOG : "defect_log"
    QC_DEFECT ||--o{ QC_DEFECT_LOG : "defect"
    PIECE_RATE_APPROVAL ||--o{ PIECE_RATE_ITEM : "linking_items / tiaozhuang_items"
    PIECE_RATE_APPROVAL ||--o{ PIECE_COST : "rate_approval"
    COMPLETION_ORDER ||--|{ COMPLETION_STAGE : "stages (8行固定工序)"
    PRODUCTION_ORDER ||--o{ ACCESSORY_RECORD : "production_order"
    PRODUCTION_ORDER ||--o| ACCESSORY_TRIM_CARD : "production_order (unique=1)"
```

---

## 2. 生产与完工单核心表

### 2.1 `Production Order`（Custom DocType，`autoname: field:order_no`）
作为质检、计件、完工单的共同源单据：
- 核心字段：`factory`（Data -> Company）、`order_no`（Data，主键）、`style_no`（客款号）、`item_code`（Link -> Item）、`bom_no`（Link -> BOM）、`work_order`（Link -> Work Order）、`job_card`（Link -> Job Card）、`process`（**Data，工序**：`织到落`/`缝到落`/`洗到落`/`车到包` 等）、`qc_status`（Select：`未检`/`待检`/`检验中`/`合格`/`不合格`）、`styling`、`gauge`、`ratio`、`size_breakdown`、`size_detail`（Table -> `Color Size Detail`）、`qty`（Int，生产/款号数量）、`customer`（Link -> Customer）、`order_date`、`issue_date`、`delivery_date`、`is_completed`、`po_no`、`merchandiser`。

### 2.2 度尺

- `Production Size Run`（分码规则，`garment_measurement` 应用的 `Garment Production` 模块，`autoname: field:run_name`）：子表 `Production Size Run Item` 按 idx 保存尺码列顺序，`size_summary` 只读汇总，可选 `customer`。
- `Production Size Breakdown` 按 `production_order` 唯一关联生产单，是生产单「客人分PO颜色尺码细数」的唯一来源。`size_run` 关联 `Production Size Run`，尺码须在规则内。`Production Color Size Quantity` 每个非零格一行：`po_no`（PO号，可空）、`color_name`、`size_code`、`quantity`（客人订单数）、`production_quantity`（实际生产数＝客人数＋补次品加数，默认等于客人数），同一 PO+颜色+尺码仅允许一行。主表 `allocated_quantity`＝客人合计、`production_total`＝实际生产合计；客人合计与生产单 `qty` 不一致只提醒。接口在 `garment_measurement/breakdown.py`，`Production Order` 另有应用在 migrate 时加的 `manual_qty`（手动填写数量，默认 1）和 `spare_qty`（备用件数，只读）：勾选时 `qty` 手填、`spare_qty = qty − 客人合计`；不勾时 `qty` 自动等于客人合计（有细数时）。下游（辅料接收按码、度尺按码、中转仓分色分码外发、计件分色单价）用 `order_breakdown_rows(production_order)` 读取（返回行、尺码列、分码规则）。
- `Garment Size Chart` 的现行记录按客户和款号唯一，以 `GSM-` 开头。`size_matrix` 保存各尺码的分码规则、单位、尺寸名称、标准值、重点标记和可选的上下公差。表单按尺寸项目为行、尺码为列展示。迁移把旧逐码记录的数据汇入矩阵，列表只显示款号记录。旧逐码记录保留原名称供历史度尺报告引用，迁移重跑只补缺失尺码。新报告引用款号矩阵并按选定尺码取得快照。
- `Garment Measurement Report` 记录生产单、尺码、抽查件数及开测时的标准尺寸快照。子表 `Garment Measurement Reading` 每行保存样件序号、尺寸名称、标准值和实测值。每次写入一整件，重复请求同一已保存样件且数据相同时返回现状。查完才能提交。修改尺寸表仅影响之后开始的报告。报告按照公差快照判定。标准值、公差、实测值和偏差支持四位小数。刚好达到边界算合格，每个超差点计一个大疵点，并记录带符号的偏差与超出公差量。同一件有多个大疵点仍只计一件疵品。疵品率以已查件数为分母。未配置公差的点不参加判定，全部未配置时不显示疵品率。旧报告保留原有快照。 `sample_draft` 保存当前未完成样件的草稿值及修订号。草稿写入会校验当前样件序号与修订号，整件保存后清空草稿。草稿不计入已查件数、疵品率或大疵点。旧报告的草稿默认为空。 齐码度尺使用 `measurement_batch` 标识请求，同一批在一份报告中固定记录 12 件。`size_plan_snapshot` 保存各码件数、单位及标准和主要尺寸，读数行保存所属尺码和单位。分配两件或更多的尺码，第 2 件只校验主要尺寸；完成件数按全局样件序号计算。不同尺码的同名尺寸各自使用对应标准。旧版分码报告保留原快照和录入方式。
- 安装新增 6 个 DocType 和 1 个 Desk Page。已有 `Production Order.qty`、`size_detail` 和业务记录无需回填。恢复旧开发镜像前须先用应用仍可导入的环境备份并卸载 `garment_measurement`，卸载会删除度尺表及其数据。

### 2.2.1 中转仓（`transit_warehouse`）

- `Transit Process`（工序，`autoname: field:process_name`）：`stage` 可空（空 = 三个区域通用），`enabled`、`sort_order`。和计件单价的工序无关。收发员可在发货弹窗里直接新增。
- `Transit Shipment`（发货单，`FH-.YY.MM.DD.-.###`，可提交）：`stage`、`work_group`、`dispatch_time`、`remarks`，子表 `Transit Shipment Item`（`production_order`、`style_no`、`work_process`、`order_qty`、`qty`、`dispatch`）。`shipment_status` 草稿 / 在途 / 已签收 / 已取消。提交前必须有 `sender_signature`（Signature），提交时每行生成一张 `Transit Dispatch` 并回写 `dispatch`。外发签收：`receiver_name`、`receiver_signature`、`received_at`；`sign_token_hash` / `sign_expires`（隐藏，v1.3.41 起停用链接签收，补丁已清空，不再写入）。收发员有 submit 无 cancel，主管可 cancel（已有收货不可取消，取消时删掉生成的外发单）。`factory`（Link `Transit Factory`，按 类别+组别 自动带出，分厂组别变更时同步在途单）、`sign_method`（扫码链接 / 分厂收货员）、`received_by`（Link User）。
- `Transit Factory`（分厂，`field:factory_name`）：子表 `Transit Factory Group`（`stage`、`work_group`，一个 类别+组别 全局只能属于一个分厂）和 `Transit Factory Member`（`user`、`full_name`）。角色 `Transit Factory Receiver` 对 `Transit Shipment`、`Transit Factory` 只有 read/print，`has_permission` + `permission_query_conditions` 钩子把非中转仓人员限制到自己分厂、已提交的发货单；签收走 `api.factory_sign_shipment`（登录、行锁、校验组别归属和在途状态）。
- `Transit Dispatch`（外发单，`WF-.YY.MM.DD.-.###`）：一张单 = 一个生产单 + 一个区域 `stage`（织机 / 缝盘 / 后整）+ 一个组别 `work_group` + 一个工序 `work_process`（Link `Transit Process`；字段不叫 `process`，避免遮蔽 Meta 方法）。`qty` 外发数量；子表 `Transit Dispatch Item`（`po_no`、`color_name`、`size_code`、`qty`）可选，填了则 `qty` = 细数合计。`received_qty`、`owed_qty`、`receive_status`（未收回 / 部分收回 / 已收齐）、`last_receipt_time` 只读，由收货单汇总。组别必须在该区域的质检单组别里；工序有区域时必须和单据区域一致。`shipment`、`sign_status` 指向来源发货单；来自发货单的外发单不能修改（只有发货单取消时会删除），收发员不能直接新建。已有收货的外发单不能删除，外发数量（及每格细数）不能改到少于已收。
- `Transit Receipt`（收货单，`SH-.YY.MM.DD.-.###`）：关联一张外发单，表头字段从外发单复制。`qty` 收货数量，子表 `Transit Receipt Item` 可选（只有外发单填了细数才能按细数收）。累计收货不能超过外发数量，每格不能超过该格欠数；保存时对外发单加行锁。保存 / 删除后刷新外发单的已收和欠数。
- `Transit Piece Arrival`（收片单·国内来片，`SP-.YY.MM.DD.-.###`，v1.3.73 起可提交）：`production_order`（带出 `style_no`、`customer`）、`arrival_time`、`total_qty`（明细合计），子表 `Transit Piece Arrival Item`（`work_group` JTL/CN、`piece_type` 织片/成衣、`color_name` 可空、`qty`）。只做记录，不影响欠数。提交前必须有 `receiver_signature`（Signature），`before_submit` 压缩签名并写 `signed_by` / `signed_at`；首页弹窗走 `api.create_piece_arrival(signature=…)` 一步保存+提交，旧草稿走表单「提交」或 `api.sign_piece_arrival`。收发员 write/submit 无 cancel，主管可 cancel。
- 细数模板读 `garment_measurement.breakdown.order_breakdown_rows(生产单)`，参考实际生产数。

### 2.3 `Completion Order`（`CO-.YYYY.-.#####`）& `Completion Order Stage`
- **主表关键字段**（[completion_order.json](apps/completion/completion/completion/doctype/completion_order/completion_order.json)）：
  - `production_order`（Link -> Production Order，**`unique=1`**，每张生产单仅允许一张完工单）
  - 自动带出只读基础字段：`factory`、`customer`、`style_no`、`styling`、`gauge`、**`route_process`**（`fetch_from: production_order.process` —— 禁止命名为 `process`）、`order_qty`（Int）、`delivery_date`、`start_department`
  - 列表/进度汇总字段：`overall_status`（`进行中`/`待经理审批`/`已退回`/`已完成`）、`current_department`（8 部门之一）、`current_stage_status`、`progress_label`（如 `缝挑-草稿`、`洗水-未完工`、`待经理审批`、`已完成`）、`current_work_group`、`completed_stages_count`、`applicable_stages_count`、`last_completed_department`、`last_completed_qty`、`last_order_variance`、`last_completion_date`
  - 审批与退回：`manager_signature`（Attach Image）、`approved_by`、`approved_by_name`、`approved_on`、`return_reason`、`returned_department`、`returned_by`、`returned_on`、`remarks`
- **子表 `Completion Order Stage`（固定 8 行，按 `department_order` 1..8 排序）**：
  - `department`（`织机`/`查片`/`缝挑`/`洗水`/`车唛`/`烫衣`/`查补`/`包装`）、`department_order`
  - `stage_status`（`不适用`/`待前序`/`未完工`/`草稿`/`已退回`/`已完工`/`已跳过`）
  - 跳过信息：`is_skipped`（Check）、`skip_reason`（Small Text，跳过时必填）
  - 完工录入：`work_group`（Data，单选组别，默认 `A`）、`completion_date`（Date）、`completed_qty`（Int，非负整数）
  - 双维差额：`order_variance`（`completed_qty - order_qty`）、`variance_status`（`少产`/`平产`/`超产`）、`prev_department`、`prev_completed_qty`、`has_prev_dept`（Check）、`prev_variance`（对比最近一个非 `不适用`/`已跳过` 的前置已完工部门）、`variance_reason`（首道工序按款号数少产必填，后续工序仅低于前道完工数时必填）
  - 签名留痕：`supervisor_signature`（Attach Image）、`signed_by`、`signed_by_name`、`signed_on`
  - 经理退回仅将指定部门改为 `已退回` 并清除该部门的签名。后续部门保留原状态、签名及录入数量。被退回部门重新提交后，系统重算各部门的双维差额，比较基准跳过 `已跳过` 的工序。

---

## 3. 质检体系表（`fixtures/customisations.json`）

### 3.1 `Quality Inspection`（定制扩展 61 个字段）
- **数量字段语义（严禁混用）**：
  - `lot_qty`（Int）：**检验数**（默认取 `ship_qty` 走货数或源单据数量）
  - `aql_sample_size`（Int，只读）：**AQL 样本数**（ISO 2859-1 自动计算）
  - `sample_size`（Int）：**抽查样本数**（`中期`/`预尾期`/`尾期` 默认 `32`，其余阶段默认 `24`）
  - `sample_override`（Check）：已废弃且隐藏，**禁止新功能复用**
- **组别与流程字段**：
  - `workshop`（Data，标签 `组别 Group`）：内部字段名仍为 `workshop`，存储 20 组别编号，**禁止随意改名**
  - 关联与判定：`production_order`、`inspection_stage`、`inspection_level`、`qc_verdict`、`qc_inspector`、`qc_signature`、`supervisor_signature`、`supervisor_signed_by`、`supervisor_signed_on`
  - 产前会扩展：`record_type`、`meeting_datetime`、`meeting_host`、`meeting_place`、`meeting_attendees`、`meeting_minutes`、`host_signature`、`sample_photos`、`checklist`

### 3.2 `QC Defect` & `QC Defect Log`
- `QC Defect`（`field:code`，数据存 DB 非硬编码）：`code`、`defect_name_zh`、`defect_name_en`、`defect_name_kh`、`category`（`Critical`/`Major`/`Minor`）、`process`、`priority`、`stage`
- `QC Defect Log`（子表，双数量口径）：
  - `garment_no`（Int）：件号分组标识（同件多个疵点共享件号徽标）
  - `is_child`（Check）：`1` 表示同件追加疵点子行
  - **`qty`（Int）**：**疵品数量（defective pieces，件数）**
  - **`defect_qty`（Int）**：**疵点数量（defect points，点数）** —— 严禁再把 `qty` 当成疵点总数
  - 其他：`defect`（Link -> QC Defect）、`category`、`category_override`、`location`、`photo`、`remark`

### 3.3 `QC Inspection Task` 与 17 类车间报告
- `QC Inspection Task`：质检派单周历任务，关联 `production_order`、`inspection_stage`、`assigned_to`、`planned_date`、`week_end`、`status`、`quality_inspection`、`qi_signed`。
- **13 类 `QC * Report/Inspection/Audit` 主表 + 13 张 `* Check` 子表**：共享统一骨架（`report_date`、`shift`、`machine_no`、`supervisor_name`、`production_order`、`lot_no`、`customer`、`customer_style`、`colour`、`inspected_qty`、`defect_qty`、`checklist`、`verdict`、`remarks`、`supervisor_signature`、`signed_on`、`amended_from`），覆盖织机巡检、查片、缝盘巡检、缝盘照灯、洗水巡检、车唛巡检、九点测试、烫衣度尺、检针、预尾查灯、预尾检验、尾期检验、服装湿度与包装挂牌抽查。所有报告（含下面新增 4 类）另有只读 `qc_signature`、`qc_signed_by`、`qc_signed_on`：提交前必须 QC 触屏签名，前端 `knitwear_qc/public/js/qc_report_signature.js` 弹签名框，后台 `knitwear_qc.qc_report_signature.require_qc_signature`（`before_submit`）拦截并记录签名人/时间。所有报告另有疵点记录 `defect_log`（子表 `QC Panel Defect`，添加疵品/添加疵点选择器不拍照，前端 `qc_report_defects.js`）和最多 2 张疵点照片 `defect_photo_1`/`defect_photo_2`（`defect_photos` HTML 区显示左右缩略图）。
- **新增 4 类报告**沿用同一身份字段、判定与签名区，按业务补齐专属字段：`QC Wash Process Sheet`（`QC-GY`，洗水类型、温度、时长、pH、工艺步骤子表）、`QC Button Pull Test Record`（`QC-LL`，纽扣类型、供应商、样品数、要求拉力、测试样品子表）、`QC Recheck Report`（`QC-FC`，检验阶段、原单号、复查/合格/不合格数、复查项目子表）、`QC Seam Inspection Report`（`QC-CF`，沿用巡检报告骨架与 `QC Seam Inspection Check` 子表）。
- **上一版 `QC Panel Inspection Report`（遗留草稿）**：在 `checklist` 之外增加 `defect_log` 子表 `QC Panel Defect`（`defect` Link `QC Defect`、`category`、`garment_no` 疵品号、`qty`、`defect_qty` 疵点数、`location`、`is_child` 疵点子行、`remark`），不含照片字段；JS 按 `process=Knitting` 只提供三语织机疵点。
- **查片报告现行实现**：改用 `Quality Inspection` 的 `inspection_stage = "查片报告 Panel Checking"`，走质检单原有字段/疵点表/签名与判定；该阶段下 AQL 相关字段仅前端隐藏，`quality_inspection_template` 留空，`sample_size` 取 `lot_qty`（全查），疵点表照片列与相机入口隐藏。上一版 `QC Panel Inspection Report` / `QC Panel Defect` 保留作历史草稿，不再从主页进入。

---

### 3.4 `Quality Meeting` 与 `Quality Meeting Attendee`

- 新会议单独存入 `Quality Meeting`（`QMT-.YYYY.-.#####`）。会议类型目前为产前会议，开会时间和生产单快照在首次保存后固定。颜色、码数来自 `Production Order.size_detail`，原料有可读的 `Yarn Record.composition_summary` 时带出，表单允许补充。
- 产前会议保存织片、缝盘/挑撞、后整、包装及备注。参会名单每个职位一行，签名端点按职位原子写入 480×360 JPEG 和签名时间。旧签名已存的姓名继续显示。草稿中的已保存签名保留至手动提交，后端校验所有已选职位签齐。
- 历史质检单中的会议从旧报表读取。新记录和预览、PDF 接口遵循质量会议与生产单权限。

### 3.5 特殊工序报告（`QC Special Process Spot Check` / `QC Special Process Full Inspection`）

- knitwear_qc 应用内的两个可提交 DocType（模块 QC Dashboards）：QA「特殊工序抽查报告」（`QC-TSC-.YYYY.-.#####`）和生产部「特殊工序全检报告」（`QC-TSQ-.YYYY.-.#####`）。字段相同：`production_order`（必填）、`customer` / `customer_style`（从生产单带出，只读）、`colour`、`workshop`、`inspected_qty`、`defective_qty` / `defect_qty`（保存时按疵点表算）、`verdict`、QC 签名三字段、`supervisor_signature`。
- `process_items`（子表 `QC Special Process Item`：`process_name`、`requirement`、`result` 合格/不合格/不适用、`defect_count`、`source`）。添加报告时由 `knitwear_qc.special_process.style_special_processes` 带出：最新一张未退回的缝盘 `Style Piece Rate Approval`（先按生产单，再按款号）里 `is_special=1` 且有单价或说明的细项，加上该生产单最新 `Quality Meeting.special_requirements` 按行/分号拆分的条目。可手动加行。
- `defect_log`（子表 `QC Special Process Defect` = `QC Panel Defect` 字段 + `special_process` + `photo`）。选疵点时先选特殊工序；保存时每个工序的 `defect_count` 按 `special_process` 汇总，有疵点且未判定的工序记为不合格。提交前每个工序必须有结果，必须 QC 签名；判定为空时按是否有不合格自动填。
- QA 抽查每条疵点一张照片（行 `photo`，复用质检单 Client Script「QC Defect Log: camera」的拍照框，通过 `get_camera_script` 读取）；生产全检用 `defect_photo_1/2`（最多 2 张，和巡检报告一样）。


### 3.6 质检分组 `qc_group`（QA组 / 生产组）

- 所有质检单 / QC 报告都有只读 Select `qc_group`（标签「质检分组 QC Group」，选项 `QA组 QA Group` / `生产组 Production Group`，默认生产组）：`Quality Inspection`（自定义字段，`record_type` 后）、18 类巡检报告（fixtures 自定义 DocType，`report_date` 后）、特殊工序抽查 / 全检（app JSON）。
- 规则在 `knitwear_qc/qc_group.py`，`validate` 钩子每次保存按规则重算：质检单检验阶段 首件 / 中期 / 预尾期 / 尾期，织机 / 缝盘 / 车缝巡检QC报告，特殊工序抽查报告 → QA组；其余（含查片报告 `QC Panel Inspection Report`）→ 生产组。必须和 `qc_form_list.QA_TYPES` 一致（`test_qc_group`）。
- 补丁 `knitwear_qc.patches.backfill_qc_group`：没有字段的站点自动加字段，再把历史单据按规则补上（不改 `modified`）。`qc-forms` 列表 QA 只取 `qc_group = QA组`，生产取其余（含空值）；字段未迁移时退回按单据类型分。

## 4. 计件单价与进出口台账表

- **计件管理（`knitwear_piece_rate`）**：
  - `Style Piece Rate Approval`（`PRA-.YYYY.-.#####`，可提交）：核心键为 `(style_no, stage_process, work_mode, supplier, effective_date)`；其中 **`work_mode`**（Data，标签 `组别`）按固定顺序存一个或多个逗号分隔的工组号，兼容历史单组值，`supplier` 已隐藏；含 `linking_items` / `tiaozhuang_items`（`Style Piece Rate Linking Item`）、缝盘可选 `linking_premium`（溢价，计入 `unit_price` 合计单价）、`front_photo` / `back_photo`、`supervisor_signature`、`manager_signature`、`workflow_state`、`version_no`。
  - 新建织机（织片）审批的 `rate_uom` 固定为只读的 `打（12件）`。缝盘固定按打，后整默认按件。既有审批和批次锁价保留原口径。
  - 缝盘明细 `linking_items` 在上袖前提供「`B/C`-上袖/埋夹」合并行（特殊选填，空白时不出现在经理审批单），并保留 `B` 上袖、`C` 埋夹分别录价；合并价与拆分价不可同时计入同一张单，历史 `B/C` 按代码保留原价与备注。挑撞明细 `tiaozhuang_items` 按代码归位为 `D4`、`E2`、`F`、`F1`、`G`、`G1`、`G2`、`H`、`H2`、`I`。
  - 送审按款号、工序、单个组别检查冲突。待审、已批准和已退回的单据占用其组别，草稿和已作废单据不占用。同款同工序的不同组可各自送审并使用不同单价。退回后可在原单重提。
  - 多组审批为每个选中组提供同一单价，版本号继承有组别交叠的审批记录。批次成本按单个组别精确匹配审批范围，生效日及历史锁价规则不变。
  - `Production Piece Cost`（`PPC-.YYYY.-.#####`，可提交）：按生产单与 `batch_no` 锁定已审批 `rate_approval`、`locked_unit_price` 与 `estimated_processing_fee`。
- **进出口合规台账（`knitwear_shipping`，15 个 DocType）**：
  - 批文主表：`CDC Permit`（含 `CDC Permit Line`）、`OPA Permit`（含 `OPA Import Panel`、`OPA Export Garment Line`）、`Shipping Brand`
  - 单证主表：`Shipping Import Invoice`、`Shipping Import Document`（含 `Shipping Import Line`）、`Shipping Export Document`（含 `Shipping Export Line`）
  - 核算台账：`Shipping Allocation`、`Shipping Permit Baseline`、`Shipping Permit Usage`、`Shipping Weight Confirmation`（通过 `company` 隔离与 `reversal_of` 冲销，禁止直接修改历史已确认记录）。

## 4.1 辅料仓库管理表（`accessories_management`）

- **基础配置主表**：
  - `Accessory Type`（`field:type_name`）：`type_name`、`type_code`、`category`（`唛类`/`吊牌与标贴`/`五金与辅料`/`包装辅料`/`其他`）、`default_uom`、`size_split_policy`（`不分码`/`可选分码`/`必须分码`）、`is_shared`、`sort_order`、`is_active`（预置 25 类，含 `PO唛`）
  - `Accessory Size Run`（`field:run_name`）+ 子表 `Accessory Size Run Item`：`run_name`、`size_system`、`applies_to`、`is_active`、`sizes`（`Accessories QC`/`QA`/`Warehouse Supervisor` 均支持新增与编辑）
  - `Accessory Defect`（`field:defect_code`）：`defect_code`、`defect_name_zh`、`defect_name_en`、`defect_name_km`、`category`（`Critical`/`Major`/`Minor`）、`applicable_category`、`is_active`
  - `Accessory Shelf Location`（`field:location_code`）：`location_code`、`zone`、`rack`、`shelf_level`、`row_index`、`col_index`、`display_label`、`is_active`
- **业务单据与台账表**：
  - `Accessory Style Status`（`field:production_order`）：记录款号层面的 `manual_arrived_complete`（人工确认辅料已来齐）、`confirmed_by`、`confirmed_by_name`、`confirmed_on`、`remarks`；与各辅料汇总 `received_qty > order_qty` 共同决定款号来齐状态（`已来齐` / `未齐`）。
  - `Accessory Receipt`（`AR-.YYYY.-.#####`）+ 子表 `Accessory Receipt Item`：选择 `production_order`，勾选辅料类型并填写 `doc_qty` / `received_qty`（支持未到货填 `0`、尺码分码 `size_qtys_json`、多款共用 `shared_styles_json` 及全类目「分类明细」`use_category_breakdown` / `category_breakdown_json` 自动汇总实收数量），自动计算 `variance_qty` 与 `variance_status`（`未到货`/`齐数`/`短缺`/`超收`），确认后生成或补全 `Accessory Record`。
  - `Accessory Record`（`ACC-.YYYY.-.#####`）：按 `(production_order, accessory_type, batch_no)` 记录 `doc_qty`、`received_qty`、`issued_qty`、`returned_qty`、`current_stock_qty`、`size_qtys_json`、`category_breakdown_json`、`qc_status`（`未到货`/`待检验`/`草稿`/`待QA审核`/`合格`/`不合格`/`特采放行`）、`trim_card`、`trim_card_status`（`未制卡`/`待QA确认`/`已确认`）、`is_stocked`、`shelf_location`、`lifecycle_status`（`未到货`/`待质检`/`质检中`/`待制卡`/`待入库`/`在库`/`部分出库`/`已出库`/`已退回结案`）、`is_closed`。
  - `Accessory Quality Inspection`（`AQI-.YYYY.-.#####`）+ 子表 `Accessory Defect Log`：按 ISO 2859-1 AQL 2.5 自动计算 `aql_sample_size`、`ac_major`、`re_major`、`ac_minor`、`re_minor`，双数量口径（`qty` 疵品数 / `defect_qty` 疵点数），支持 QC 签名提交 -> QA 审核签名（`通过`/`不合格`/`特采放行`/`退回重检`）。
  - `Accessory Trim Card`（`ATC-.YYYY.-.#####`，`production_order` **`unique=1`**）+ 子表 `Accessory Trim Card Item` + Print Format `Accessory Trim Card A4`：汇总该款号所有已到货辅料照片与实收数量，主管签名 + QA 确认签名后支持单页 A4 Base64 PDF 导出及一键选货位入库；含 `manual_kit_complete` 开关。
  - `Accessory Issue`（`AIS-.YYYY.-.#####`）+ 子表 `Accessory Issue Item`：仅允许已入库且质检通过的辅料出库，选择 20 格 `work_group`，仓库主管签字出库即扣减库存 -> `在途` -> 收货人签字 -> `已签收`（`stock_deducted` 标记是否已扣库存，旧「待签收」单由补丁 `issue_deduct_at_dispatch` 迁移）。
  - `Accessory Return`（`ART-.YYYY.-.#####`）+ 子表 `Accessory Return Item`：完工余料退仓（允许 `return_qty = 0` 做品牌保护清零核销），退料人签字 -> `待仓库签收` -> 仓库主管签字更新库存并置 `is_closed = 1`（`已退回结案`）。
  - `Accessory Defective Record`（`ADR-.YYYY.-.#####`）：零星发现的不合格辅料登记（生产单/款号、辅料类型、`defective_qty > 0`、`disposition_status`：`待处理`/`退供应商`/`已销毁`/`让步使用`），`storage_location` 强制锁定为 **`不合格辅料柜`**；与 `Accessory Record.qc_status == "不合格"` 的 AQL 整批不合格品一同在 `accessories-defective` 页面集中隔离管理（禁止普通入库上架选中 `不合格辅料柜`）。

## 4.2 纱线仓库管理表（`yarn_management`）

- **基础配置主表**：
  - `Yarn Fiber Standard`（`field:fiber_name`）：预置 16 种 GB/T 9994-2018 纤维公定回潮率、自动换算含水率 `standard_moisture_pct`、回潮容差、洗水长/宽缩率上下限及纱支偏差容差，支持在弹窗窗口实时编辑保存。
  - `Yarn Defect`（`field:defect_code`）：16 个纱线疵点（`defect_code`、`defect_name_zh`、`defect_name_en`、`category`：`Critical`/`Major`/`Minor`）。
  - `Yarn Shelf Location`（`field:location_code`）：32 个 A–D 区货位（`Y-A-01-01`..`Y-D-02-04`）+ `不合格纱线区`（隔离不合格纱线，禁止普通入库上架选中）。
- **业务单据与台账表**：
  - `Yarn Receipt`（`YR-.YYYY.-.#####`）+ 子表 `Yarn Receipt Item`：选择 `production_order`，支持单成分与多成分混纺配比（`composition_json`），按色号/缸号分别填写资料包数重量（`doc_bags`/`doc_weight_kg`）与实收包数重量（`received_bags`/`received_weight_kg`），自动计算差额与状态并生成 `Yarn Record`，同时自动扫描同款同色多缸号标记 `requires_shade_card`。
  - `Yarn Record`（`YRN-.YYYY.-.#####`）：按 `(production_order, composition_summary, color_name, dye_lot, yarn_count)` 记录在库包数/重量、加权标准回潮率与含水率、`qc_status`、`requires_shade_card` / `shade_card_status`、`is_stocked`、`shelf_location`、`lifecycle_status`（`未到货`/`待质检`/`质检中`/`待入库`/`在库`/`部分出库`/`已出库`/`已退回结案`）、`is_closed`。
  - `Yarn Quality Inspection`（`YQI-.YYYY.-.#####`）+ 子表 `Yarn Defect Log`：按 ISO 2859-1 AQL 2.5 自动计算抽检包数与折算抽检重量（KG），集成 4 项理化试验（纱支偏差、灯箱灰度色卡、洗水前后长宽缩率、单/混纺自动加权含水率/回潮率检验），双数量口径疵点记录。各独立疵品组的包号区间不得重叠。QC 签名前须完成四项理化试验。实测含水率或回潮率确为 0% 时，勾选 `zero_moisture_confirmed`。QC 签名后冻结检验数据，QA 可以通过、不合格、特采放行或退回重检。
  - `Yarn Shade Lot Card`（`YSC-.YYYY.-.#####`）+ 子表 `Yarn Shade Lot Card Item` + Print Format `Yarn Shade Lot Card A4`：仅同款同色 >= 2 个缸号时制作，合织灯箱拍照（`lightbox_photo`）、灰度评级、`swatch_retained` 实物留存勾选及 QC/QA 双签名与单页 A4 Base64 PDF 导出。同色晚到缸号未被当前缸差表覆盖时，标准入口创建覆盖现有批次的新草稿并保留原签核记录。
  - `Yarn Issue`（`YIS-.YYYY.-.#####`）+ 子表 `Yarn Issue Item`：仅允许已入库且质检通过的纱线出库，支持本厂车间/外发加工与 20 格 `work_group`，仓库主管签名提交 -> `待签收` -> 收货人签字实时扣减 `Yarn Record` 库存包数与重量。
  - `Yarn Top-up Request`（补纱申请，`YBS-.YYYY.-.#####`）+ 子表 `Yarn Top-up Request Item`：业务跟单选一张已提交（待签收/已签收）的 `Yarn Issue`，加载其纱线行，每行选 `topup_yarn_record` 分缸（同生产单或多款共用、同成分颜色、在库质检合格的 `Yarn Record`，带出 `topup_dye_lot`/货架/库存）+ `topup_weight_kg`；`topup_status` 草稿 → 待生产经理签字（`Yarn Merchandiser` 签）→ 在途（生产经理 = ERPNext `Manufacturing Manager` 签 = 补纱发出，按分缸把重量加到 `Yarn Record.issued_weight_kg` 扣库存）→ 已签收（`Yarn Workshop User` / 仓库主管签，不再动库存）；发出前可取消。
  - `Yarn Return`（`YRT-.YYYY.-.#####`）+ 子表 `Yarn Return Item`：车间或外机完工退回余纱（允许 `return_bags = 0` / `return_weight_kg = 0` 但必须完成退回动作），退纱人签名 -> `待仓库签收` -> 仓库主管签名更新库存并置 `is_closed = 1`（`已退回结案`）。

---

## 4.3 匿名举报（`worker_grievance`）

- **`Worker Grievance`**（`WG-.YYYY.-.#####`，`track_changes=1`）
  - 公开内容：`category`（Select，可空：工资与福利 / 工作时间与加班 / 骚扰、歧视与不公平待遇 / 职业健康与安全 / 贪污与舞弊 / 其他）、`content`（Long Text，必填）、`received_on`（Datetime，默认 now）、`evidence_count`（Int，只读）。
  - 处理状态：`status`（Select：待处理 / 调查中 / 已解决 / 已关闭），由原生 Workflow `Worker Grievance Flow` 驱动；直接改 `status` 会被 `validate_workflow` 拒绝。
  - 内部字段（仅合规可见，公开接口不返回）：`handler`（Link User）、`internal_findings`、`corrective_action`、`first_response_on`、`closed_on`、`message_count`、`last_message_on`。
  - **`query_code_hash`**（Data，`hidden=1`、`permlevel=1`、`unique=1`、`no_copy=1`）：HMAC-SHA256(site `encryption_key`, `"worker-grievance:v1:" + code`)；`permlevel=1` 确保列表/报表/普通 Desk 表单不展示，服务端以 `ignore_permissions` 写入。
  - 权限：`Compliance Officer`（read/write/export/report/print，无 delete/share）、`System Manager`（全权）；**无 Guest 权限**。`owner` / `modified_by` 强制为 `grievance-system@example.invalid`。
  - 证据：私有 `File` 记录通过 `attached_to_doctype/name` 关联，不使用公共 URL；附件不设公开字段。
- **`Worker Grievance Message`**（`WGM-.YYYY.-.#####`，顶层 DocType，非子表）
  - `grievance`（Link，`search_index=1`）、`direction`（Select：举报人 / 合规部门，默认合规部门、只读）、`content`（Long Text）、`sent_on`（Datetime）、`evidence_count`、`author_user`（Link User，内部审计，公开接口不返回）。
  - 控制器按会话身份强制方向：匿名归属会话写入 `举报人`，合规用户写入 `合规部门` 并记录 `author_user`；`after_insert` 回写主表 `message_count` / `last_message_on` / 首次 `first_response_on`。
- **`Worker Grievance Settings`**（Single）
  - `enabled`、`max_attachment_mb`（默认 8）、`max_attachments`（默认 3）、`lookup_limit_per_minute`（30）、`lookup_limit_per_hour`（300）、`submit_limit_per_hour`（10）、`message_limit_per_hour`（60）。
  - 仅 `System Manager` 可读写；Guest 访问 `/api/resource/Worker Grievance Settings` 由 `before_request` 直接 403。
- **报表/看板**：`Worker Grievance Register`（Script Report，仅编号/类别/状态/时间/处理人/消息数，无内容/附件/查询码）；Page `worker-grievance-dashboard`（KPI + 分类 + 近 6 月趋势）。
- **越权边界**：所有 Guest 请求必须同时通过查询码解析；`grievance_id` 只用于二次比对，附件下载再校验 `File.attached_to_doctype/name` 属于该举报或其消息。修改请求参数、REST `/api/resource`、直连 `/private/files` 均无法读取其他举报。

## 5. 字段命名与数据防冲突清单

1. **禁止遮蔽 Frappe `Meta` 属性**：不得新建名为 `process`、`fields`、`permissions`、`status` 等会与框架内部方法冲突的 DocType 字段名。
2. **MariaDB `Int` 默认 `0` 陷阱**：数据库 `Int` 列为 `NOT NULL DEFAULT 0`。渲染未填写部门的 `completed_qty` / `order_variance` / `prev_variance` 时，**必须结合 `stage_status`（如 `未完工`/`待前序`/`草稿`/`已跳过`）判空显示 `-`**，防止未填工序误显示 `0`。
3. **跨模块角色命名空间隔离**：
   - 完工单专属：`Completion *`（10 角色 + 10 同名中文 `Role Profile`）
   - 辅料管理专属：`Accessories *`（5 角色：`Accessories Warehouse Supervisor`、`Accessories QC`、`Accessories QA`、`Accessories Workshop User`、`Accessories Viewer` + 5 中文 `Role Profile`）
   - 纱线管理专属：`Yarn *`（5 角色：`Yarn Warehouse Supervisor`、`Yarn QC`、`Yarn QA`、`Yarn Workshop User`、`Yarn Viewer` + 5 中文 `Role Profile`）
   - 计件专属：`Piece Rate *`、`部门主管`（Role Profile）
   - 质检专属：`QC Inspector`、`Quality Manager`、`QC*`
   - 进出口专属：`Shipping User`、`Shipping Manager`
   新增功能时先对照以上角色，勿混用不同业务线的权限角色。
4. **保留历史字段内部名**：`Quality Inspection.workshop`（组别）与 `Style Piece Rate Approval.work_mode`（组别）已有生产数据依赖，保留物理列名。审批组别多选仍使用 `work_mode`。

## 出货派车与货代费

- `Export Truck Dispatch` 通过 `ETD-.YYYY.-.#####` 生成主编号。业务状态为 `Draft`、`Dispatched`、`Shipped`。约车日期 `dispatch_date` 与成品仓确认的实际出货日期 `shipped_on` 分别记录。签发后的车数修改和出货确认串行锁定同一单据。
- `Export Truck Dispatch Line` 关联 `Production Order`，记录客户、款号和出口 PO。`planned_pieces` 默认取订单 `qty`。`planned_cartons` 和预计件数可编辑。成品仓确认时保存 `actual_cartons` 与 `actual_pieces`。一张派车单可以有多个客户或同一客户的多个出口 PO。
- `Export Truck Dispatch Line.packing_groups_json` 保存每组纸箱的备注、箱数及长宽高（cm）或该组总体积（m³）。`packing_cbm` 汇总该款体积。有装箱组时 `planned_cartons` 取各组箱数和。主表 `estimated_cbm` 汇总已录体积。全部款号有体积时计算 `suggested_truck_count` 和 `truck_suggestion`。实际派车数仍存入 `truck_count`。
- `Export Truck Dispatch Revision` 保存签名图像、签名人、时间、车数和凭据快照。初版使用主编号，修订号递增，显示编号为主编号加 `-1`、`-2` 等。下载 PDF 使用指定修订的快照。
- `invoice_number`、`invoice_received_on` 和 `freight_paid_on` 记录该单货代费用进度。站点以出货日为起点，分别在第 7 天和第 14 天检查未收票、未付款。内部 `Export Freight Reminder` 用派车单、类型和收件人去重。
