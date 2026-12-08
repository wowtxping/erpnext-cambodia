"""Pure Python constants and seed definitions for Accessories Management."""

from __future__ import annotations

ROLE_SUPERVISOR = "Accessories Warehouse Supervisor"
ROLE_QC = "Accessories QC"
ROLE_QA = "Accessories QA"
ROLE_WORKSHOP = "Accessories Workshop User"
ROLE_VIEWER = "Accessories Viewer"

ALL_ACCESSORY_ROLES = (
	ROLE_SUPERVISOR,
	ROLE_QC,
	ROLE_QA,
	ROLE_WORKSHOP,
	ROLE_VIEWER,
)

ROLE_PROFILE_MAP = {
	ROLE_SUPERVISOR: "辅料管理-仓库主管",
	ROLE_QC: "辅料管理-仓库QC",
	ROLE_QA: "辅料管理-QA审核",
	ROLE_WORKSHOP: "辅料管理-车间领退料",
	ROLE_VIEWER: "辅料管理-只读查看",
}

WORK_GROUP_ROWS = (
	("A", "S", "C", "2", "3"),
	("1", "4", "6", "9", "11"),
	("12", "13", "16", "18", "19", "21"),
	("8", "10", "15", "20"),
	("YX", "SX", "JY", "XT", "SF"),
	("SYM", "FX", "YDJ", "YDC", "JN"),
	("JH", "LF", "GL", "GT", "YF"),
	("XY", "DFHD", "FQ", "JYF", "HX"),
	("HT", "HS", "XR", "BL", "ZCZ"),
)
VALID_WORK_GROUPS = frozenset(g for row in WORK_GROUP_ROWS for g in row)
DEFAULT_WORK_GROUP = "A"

RECEIPT_DRAFT = "草稿"
RECEIPT_CONFIRMED = "已确认"

QC_NOT_ARRIVED = "未到货"
QC_PENDING = "待检验"
QC_DRAFT = "草稿"
QC_WAIT_QA = "待QA审核"
QC_PASS = "合格"
QC_FAIL = "不合格"
QC_CONCESSION = "特采放行"
QC_APPROVED_STATUSES = frozenset((QC_PASS, QC_CONCESSION))

TRIM_NOT_CREATED = "未制卡"
TRIM_DRAFT = "草稿"
TRIM_WAIT_QA = "待QA确认"
TRIM_CONFIRMED = "已确认"
TRIM_RETURNED = "已退回"

ISSUE_DRAFT = "草稿"
# 仓库主管签字出库即扣减库存，货在路上等收货人签收
ISSUE_IN_TRANSIT = "在途"
# 旧代码沿用的名字，等同于在途
ISSUE_WAIT_SIGN = ISSUE_IN_TRANSIT
# v1.3.28 之前的「待签收」，迁移补丁改为在途
ISSUE_LEGACY_WAIT_SIGN = "待签收"
ISSUE_SIGNED = "已签收"
ISSUE_CANCELLED = "已取消"

RETURN_DRAFT = "草稿"
RETURN_WAIT_SIGN = "待仓库签收"
RETURN_DONE = "已完成"
RETURN_CANCELLED = "已取消"

LIFE_NOT_ARRIVED = "未到货"
LIFE_WAIT_QC = "待质检"
LIFE_IN_QC = "质检中"
LIFE_WAIT_CARD = "待制卡"
LIFE_WAIT_PUTAWAY = "待入库"
LIFE_IN_STOCK = "在库"
LIFE_PARTIAL_ISSUED = "部分出库"
LIFE_ISSUED_OUT = "已出库"
LIFE_CLOSED = "已退回结案"

DEFECTIVE_CABINET_LOCATION = "不合格辅料柜"
DEFECTIVE_ZONE = "不合格隔离区"
DEFECTIVE_DISPOSITIONS = ("待处理", "退供应商", "已销毁", "让步使用")

DEFAULT_DEFECTIVE_CABINET = {
	"location_code": DEFECTIVE_CABINET_LOCATION,
	"zone": DEFECTIVE_ZONE,
	"rack": DEFECTIVE_CABINET_LOCATION,
	"shelf_level": "隔离柜",
	"row_index": 1,
	"col_index": 1,
	"display_label": "不合格辅料柜 / Defective Cabinet",
	"capacity_note": "统一存放AQL整批不合格及零星不合格辅料",
}

HOME_CARDS = (
	{
		"id": "dashboard",
		"zh": "辅料看板",
		"en": "Accessories Dashboard",
		"km": "ផ្ទាំងគ្រប់គ្រងសម្ភារៈ",
		"route": ["accessories-dashboard"],
		"icon": "grid",
		"color": "#1d4ed8",
		"bg": "#eff6ff",
		"badge_key": "in_stock_style_count",
		"badge_prefix": "在库款号",
	},
	{
		"id": "receipt",
		"zh": "辅料接收",
		"en": "Receiving",
		"km": "ទទួលសម្ភារៈបន្ទាប់បន្សំ",
		"route": ["List", "Accessory Receipt"],
		"icon": "inbox",
		"color": "#15803d",
		"bg": "#f0fdf4",
		"badge_key": "",
		"badge_prefix": "",
	},
	{
		"id": "records",
		"zh": "辅料记录",
		"en": "Accessory Records",
		"km": "កំណត់ត្រាសម្ភារៈ",
		"route": ["accessories-records"],
		"icon": "list",
		"color": "#0e7490",
		"bg": "#ecfeff",
		"badge_key": "",
		"badge_prefix": "",
	},
	{
		"id": "qc",
		"zh": "辅料质检",
		"en": "AQL 2.5 QC",
		"km": "ត្រួតពិនិត្យគុណភាព",
		"route": ["accessories-qc"],
		"icon": "search",
		"color": "#22c55e",
		"bg": "#ecfdf5",
		"badge_key": "pending_qc_count",
		"badge_prefix": "待检",
	},
	{
		"id": "trim_card",
		"zh": "辅料确认卡",
		"en": "Trim Card",
		"km": "កាតបញ្ជាក់សម្ភារៈ",
		"route": ["List", "Accessory Trim Card"],
		"icon": "image",
		"color": "#7e22ce",
		"bg": "#faf5ff",
		"badge_key": "pending_card_count",
		"badge_prefix": "待制卡",
	},
	{
		"id": "issue",
		"zh": "辅料出库",
		"en": "Issue Stock",
		"km": "បញ្ចេញសម្ភារៈ",
		"route": ["List", "Accessory Issue"],
		"icon": "upload",
		"color": "#2563eb",
		"bg": "#eff6ff",
		"badge_key": "pending_issue_count",
		"badge_prefix": "待签",
	},
	{
		"id": "return",
		"zh": "辅料退仓",
		"en": "Return Stock",
		"km": "ប្រគល់សម្ភារៈត្រឡប់",
		"route": ["List", "Accessory Return"],
		"icon": "rotate-ccw",
		"color": "#c2410c",
		"bg": "#fff7ed",
		"badge_key": "pending_return_count",
		"badge_prefix": "待收",
	},
	{
		"id": "defective",
		"zh": "不合格辅料记录",
		"en": "Defective Trims",
		"km": "កំណត់ត្រាសម្ភារៈខូច",
		"route": ["accessories-defective"],
		"icon": "x-circle",
		"color": "#dc2626",
		"bg": "#fef2f2",
		"badge_key": "defective_total_count",
		"badge_prefix": "不合格",
	},
	{
		"id": "shelves",
		"zh": "货架位置",
		"en": "Shelf Locations",
		"km": "ទីតាំងធ្នើរស្តុក",
		"route": ["List", "Accessory Shelf Location"],
		"icon": "map-pin",
		"color": "#475569",
		"bg": "#f8fafc",
		"badge_key": "",
		"badge_prefix": "",
	},
	{
		"id": "size_rules",
		"zh": "分码规则",
		"en": "Size Rules",
		"km": "ក្បួនបែងចែកទំហំ",
		"route": ["List", "Accessory Size Run"],
		"icon": "sliders",
		"color": "#0f766e",
		"bg": "#f0fdfa",
		"badge_key": "",
		"badge_prefix": "",
	},
)

DEFAULT_SIZE_RUNS = (
	{
		"run_name": "US 女装字母码 XS-XXL",
		"size_system": "US Women",
		"applies_to": "上装",
		"sizes": ("XS", "S", "M", "L", "XL", "XXL"),
	},
	{
		"run_name": "US 女装数字码 0-16",
		"size_system": "US Women",
		"applies_to": "上装",
		"sizes": ("0", "2", "4", "6", "8", "10", "12", "14", "16"),
	},
	{
		"run_name": "US 裤装腰围 24-34",
		"size_system": "US Women",
		"applies_to": "下装",
		"sizes": ("24", "26", "28", "30", "32", "34"),
	},
	{
		"run_name": "US 男装字母码 S-3XL",
		"size_system": "US Men",
		"applies_to": "上装",
		"sizes": ("S", "M", "L", "XL", "XXL", "3XL"),
	},
	{
		"run_name": "EU 女装 32-48",
		"size_system": "EU",
		"applies_to": "上装",
		"sizes": ("32", "34", "36", "38", "40", "42", "44", "46", "48"),
	},
	{
		"run_name": "UK 女装 6-24",
		"size_system": "UK",
		"applies_to": "上装",
		"sizes": ("6", "8", "10", "12", "14", "16", "18", "20", "22", "24"),
	},
	{
		"run_name": "童装 2Y-16Y",
		"size_system": "Kids",
		"applies_to": "童装",
		"sizes": ("2Y", "4Y", "6Y", "8Y", "10Y", "12Y", "14Y", "16Y"),
	},
	{
		"run_name": "亚洲码 S-3XL",
		"size_system": "Asia",
		"applies_to": "通用",
		"sizes": ("S", "M", "L", "XL", "XXL", "3XL"),
	},
)

OPTIONAL_SIZE_SPLIT_TYPE_CODES = (
	"LBL-CARE",
	"LBL-PO",
	"TAG-HANG",
	"TAG-BAR",
	"TAG-HSTK",
	"TAG-PSTK",
)

# Accessory type code -> (size_split_policy, is_shared).
DEFAULT_TYPE_POLICIES = {
	"LBL-SIZE": ("必须分码", 0),
	"LBL-CARE": ("可选分码", 0),
	"LBL-PO": ("可选分码", 0),
	"TAG-HANG": ("可选分码", 1),
	"TAG-BAR": ("可选分码", 0),
	"TAG-HSTK": ("可选分码", 0),
	"TAG-PSTK": ("可选分码", 0),
	"TRM-CORD": ("不分码", 1),
}

# 收辅料「其它」: operator-named accessory types are created under this category/code.
CUSTOM_ACCESSORY_CATEGORY = "五金与辅料"
CUSTOM_ACCESSORY_TYPE_CODE = "TRM-CUSTOM"
CUSTOM_ACCESSORY_SORT_ORDER = 125

# Label types that can be received once and shared across several styles
# (多款共用), same as 吊牌. Includes 纽扣 (TRM-BTN) since 2026-12-04.
SHARED_LABEL_TYPE_CODES = (
	"LBL-MAIN",
	"LBL-ORIG",
	"LBL-SIZE",
	"LBL-SPEC",
	"TRM-BTN",
)

DEFAULT_ACCESSORY_TYPES = (
	{"type_name": "主唛", "type_code": "LBL-MAIN", "category": "唛类", "default_uom": "PCS", "sort_order": 10},
	{"type_name": "尺码唛", "type_code": "LBL-SIZE", "category": "唛类", "default_uom": "PCS", "sort_order": 20},
	{"type_name": "洗水唛", "type_code": "LBL-CARE", "category": "唛类", "default_uom": "PCS", "sort_order": 30},
	{"type_name": "成分唛", "type_code": "LBL-COMP", "category": "唛类", "default_uom": "PCS", "sort_order": 40},
	{"type_name": "产地唛", "type_code": "LBL-ORIG", "category": "唛类", "default_uom": "PCS", "sort_order": 42},
	{"type_name": "旗仔唛", "type_code": "LBL-FLAG", "category": "唛类", "default_uom": "PCS", "sort_order": 44},
	{"type_name": "特殊唛", "type_code": "LBL-SPEC", "category": "唛类", "default_uom": "PCS", "sort_order": 46},
	{"type_name": "PO唛", "type_code": "LBL-PO", "category": "唛类", "default_uom": "PCS", "sort_order": 48},
	{"type_name": "吊牌", "type_code": "TAG-HANG", "category": "吊牌与标贴", "default_uom": "PCS", "sort_order": 50},
	{"type_name": "条码贴纸", "type_code": "TAG-BAR", "category": "吊牌与标贴", "default_uom": "PCS", "sort_order": 60},
	{"type_name": "合格证", "type_code": "TAG-QUAL", "category": "吊牌与标贴", "default_uom": "PCS", "sort_order": 70},
	{"type_name": "挂牌贴纸", "type_code": "TAG-HSTK", "category": "吊牌与标贴", "default_uom": "PCS", "sort_order": 72},
	{"type_name": "胶袋贴纸", "type_code": "TAG-PSTK", "category": "吊牌与标贴", "default_uom": "PCS", "sort_order": 74},
	{"type_name": "挂绳", "type_code": "TAG-STR", "category": "吊牌与标贴", "default_uom": "PCS", "sort_order": 76},
	{"type_name": "枪针", "type_code": "TAG-PIN", "category": "吊牌与标贴", "default_uom": "PCS", "sort_order": 78},
	{"type_name": "纽扣", "type_code": "TRM-BTN", "category": "五金与辅料", "default_uom": "PCS", "sort_order": 80},
	{"type_name": "拉链", "type_code": "TRM-ZIP", "category": "五金与辅料", "default_uom": "PCS", "sort_order": 90},
	{"type_name": "织带", "type_code": "TRM-TAPE", "category": "五金与辅料", "default_uom": "YDS", "sort_order": 100},
	{"type_name": "绳带", "type_code": "TRM-CORD", "category": "五金与辅料", "default_uom": "PCS", "sort_order": 110},
	{"type_name": "铁牌", "type_code": "TRM-PLATE", "category": "五金与辅料", "default_uom": "PCS", "sort_order": 115},
	{"type_name": "垫肩/衬布", "type_code": "TRM-PAD", "category": "五金与辅料", "default_uom": "PCS", "sort_order": 120},
	{"type_name": "胶袋", "type_code": "PKG-POLY", "category": "包装辅料", "default_uom": "PCS", "sort_order": 130},
	{"type_name": "拷贝纸", "type_code": "PKG-TISS", "category": "包装辅料", "default_uom": "PCS", "sort_order": 140},
	{"type_name": "衣架", "type_code": "PKG-HNG", "category": "包装辅料", "default_uom": "PCS", "sort_order": 150},
	{"type_name": "纸箱", "type_code": "PKG-CTN", "category": "包装辅料", "default_uom": "PCS", "sort_order": 160},
	{"type_name": "干燥剂", "type_code": "PKG-DES", "category": "包装辅料", "default_uom": "PCS", "sort_order": 165},
)

DEFAULT_ACCESSORY_DEFECTS = (
	{"defect_code": "ACC-CRIT-01", "defect_name_zh": "品牌/款号内容印错", "defect_name_en": "Wrong Brand or Style Text", "defect_name_km": "បោះពុម្ពម៉ាក ឬលេខម៉ូដខុស", "category": "Critical", "applicable_category": "全部", "sort_order": 10},
	{"defect_code": "ACC-CRIT-02", "defect_name_zh": "洗水成分/产地标错误", "defect_name_en": "Wrong Fiber Content or Origin", "defect_name_km": "ស្លាកសមាសធាតុ ឬប្រភពផលិតខុស", "category": "Critical", "applicable_category": "唛类", "sort_order": 20},
	{"defect_code": "ACC-CRIT-03", "defect_name_zh": "条码无法扫描或编码错", "defect_name_en": "Unscannable or Wrong Barcode", "defect_name_km": "បាកូដស្កេនមិនចេញ ឬខុសលេខកូដ", "category": "Critical", "applicable_category": "吊牌与标贴", "sort_order": 30},
	{"defect_code": "ACC-CRIT-04", "defect_name_zh": "锐利毛刺/安全隐患(断针/金属)", "defect_name_en": "Sharp Edge or Safety Hazard", "defect_name_km": "គែមមុត ឬគ្រោះថ្នាក់សុវត្ថិភាព", "category": "Critical", "applicable_category": "五金与辅料", "sort_order": 40},
	{"defect_code": "ACC-MAJ-01", "defect_name_zh": "严重色差/底色不符", "defect_name_en": "Major Color Shade Off", "defect_name_km": "ខុសពណ៌ខ្លាំង ឬពណ៌ផ្ទៃមិនត្រូវ", "category": "Major", "applicable_category": "全部", "sort_order": 50},
	{"defect_code": "ACC-MAJ-02", "defect_name_zh": "文字模糊/断字/漏印", "defect_name_en": "Blurry or Missing Print", "defect_name_km": "អក្សរព្រាល ដាច់ ឬបាត់ការបោះពុម្ព", "category": "Major", "applicable_category": "唛类", "sort_order": 60},
	{"defect_code": "ACC-MAJ-03", "defect_name_zh": "尺寸规格超差", "defect_name_en": "Dimension Out of Tolerance", "defect_name_km": "ខ្នាតទំហំខុសពីស្តង់ដារ", "category": "Major", "applicable_category": "全部", "sort_order": 70},
	{"defect_code": "ACC-MAJ-04", "defect_name_zh": "纽扣/拉链开裂或拉合卡顿", "defect_name_en": "Cracked Button or Jammed Zipper", "defect_name_km": "ឡេវបែក ឬរ៉ូតជាប់គាំង", "category": "Major", "applicable_category": "五金与辅料", "sort_order": 80},
	{"defect_code": "ACC-MAJ-05", "defect_name_zh": "胶袋破损/无警示语/透气孔缺失", "defect_name_en": "Torn Polybag or Missing Warning", "defect_name_km": "ថង់ប្លាស្ទិករហែក ឬខ្វះសញ្ញាព្រមាន", "category": "Major", "applicable_category": "包装辅料", "sort_order": 90},
	{"defect_code": "ACC-MAJ-06", "defect_name_zh": "严重污渍/油渍/霉变", "defect_name_en": "Heavy Stain Oil or Mold", "defect_name_km": "ប្រឡាក់ខ្លាំង ប្រេង ឬដុះផ្សិត", "category": "Major", "applicable_category": "全部", "sort_order": 100},
	{"defect_code": "ACC-MAJ-07", "defect_name_zh": "掉色/水洗牢度不合格", "defect_name_en": "Poor Colorfastness After Wash", "defect_name_km": "ហើរពណ៌ក្រោយបោកគក់", "category": "Major", "applicable_category": "唛类", "sort_order": 110},
	{"defect_code": "ACC-MAJ-08", "defect_name_zh": "混批/混码/混款", "defect_name_en": "Mixed Size or Mixed Style", "defect_name_km": "លាយឡូ លាយទំហំ ឬលាយម៉ូដ", "category": "Major", "applicable_category": "全部", "sort_order": 120},
	{"defect_code": "ACC-MIN-01", "defect_name_zh": "轻微毛边/切口不齐", "defect_name_en": "Minor Frayed Edge or Uneven Cut", "defect_name_km": "ព្រុយតិចតួច ឬកាត់មិនស្មើ", "category": "Minor", "applicable_category": "唛类", "sort_order": 130},
	{"defect_code": "ACC-MIN-02", "defect_name_zh": "轻微色差(可接受边缘)", "defect_name_en": "Slight Shade Variation", "defect_name_km": "ខុសពណ៌តិចតួច", "category": "Minor", "applicable_category": "全部", "sort_order": 140},
	{"defect_code": "ACC-MIN-03", "defect_name_zh": "表面轻微划痕/压痕", "defect_name_en": "Minor Surface Scratch or Dent", "defect_name_km": "ឆ្កូត ឬស្នាមសង្កត់តិចតួច", "category": "Minor", "applicable_category": "五金与辅料", "sort_order": 150},
	{"defect_code": "ACC-MIN-04", "defect_name_zh": "轻微脏污(可擦除)", "defect_name_en": "Light Removable Dirt", "defect_name_km": "ប្រឡាក់ស្រាលអាចជូតបាន", "category": "Minor", "applicable_category": "全部", "sort_order": 160},
	{"defect_code": "ACC-MIN-05", "defect_name_zh": "外包装计数偏差/散包", "defect_name_en": "Minor Inner Pack Loose or Count Off", "defect_name_km": "វេចខ្ចប់រលុង ឬខុសចំនួនតិចតួច", "category": "Minor", "applicable_category": "包装辅料", "sort_order": 170},
	{"defect_code": "ACC-MIN-06", "defect_name_zh": "轻微折痕/印刷偏位", "defect_name_en": "Slight Crease or Off-Center Print", "defect_name_km": "ស្នាមបត់តិច ឬបោះពុម្ពវៀចបន្តិច", "category": "Minor", "applicable_category": "吊牌与标贴", "sort_order": 180},
)


DEFAULT_SHELF_COLUMNS = (
	("A", 1, 30),
	("B", 31, 60),
	("C", 61, 96),
	("D", 97, 132),
	("E", 133, 168),
	("F", 169, 204),
)

LEGACY_SAMPLE_SHELF_CODES = tuple(
	f"{zone}-{row_idx:02d}-{col_idx:02d}"
	for zone in ("A", "B", "C", "D")
	for row_idx in (1, 2)
	for col_idx in (1, 2, 3, 4)
)


def _build_default_shelf_locations() -> tuple[dict, ...]:
	rows: list[dict] = []
	for col_idx, (letter, start, end) in enumerate(DEFAULT_SHELF_COLUMNS, start=1):
		for num in range(start, end + 1):
			code = f"{letter}-{num}"
			rows.append(
				{
					"location_code": code,
					"zone": letter,
					"rack": letter,
					"shelf_level": f"{num}号",
					"row_index": num,
					"col_index": col_idx,
					"display_label": code,
					"capacity_note": f"{letter}列 {start}-{end}",
				}
			)
	return tuple(rows)


DEFAULT_SHELF_LOCATIONS = _build_default_shelf_locations()
