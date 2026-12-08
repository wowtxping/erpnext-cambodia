"""Pure Python constants, roles, fiber standards, defects, racks, and trilingual home cards."""

from __future__ import annotations

ROLE_YARN_SUPERVISOR = "Yarn Warehouse Supervisor"
ROLE_YARN_QC = "Yarn QC"
ROLE_YARN_QA = "Yarn QA"
ROLE_YARN_WORKSHOP = "Yarn Workshop User"
ROLE_YARN_VIEWER = "Yarn Viewer"
ROLE_YARN_MERCHANDISER = "Yarn Merchandiser"
# ERPNext standard role used as 生产经理 for 补纱申请 approval.
ROLE_PRODUCTION_MANAGER = "Manufacturing Manager"

ALL_YARN_ROLES = (
	ROLE_YARN_SUPERVISOR,
	ROLE_YARN_QC,
	ROLE_YARN_QA,
	ROLE_YARN_WORKSHOP,
	ROLE_YARN_VIEWER,
	ROLE_YARN_MERCHANDISER,
)

ROLE_PROFILE_MAP = {
	ROLE_YARN_SUPERVISOR: "纱线管理-仓库主管",
	ROLE_YARN_QC: "纱线管理-仓库QC",
	ROLE_YARN_QA: "纱线管理-QA审核",
	ROLE_YARN_WORKSHOP: "纱线管理-车间领退纱",
	ROLE_YARN_VIEWER: "纱线管理-只读查看",
	ROLE_YARN_MERCHANDISER: "纱线管理-业务跟单",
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

SHADE_NOT_REQUIRED = "无需制卡"
SHADE_PENDING = "待制卡"
SHADE_DRAFT = "草稿"
SHADE_WAIT_QA = "待QA确认"
SHADE_CONFIRMED = "已确认"
SHADE_RETURNED = "已退回"

ISSUE_DRAFT = "草稿"
ISSUE_WAIT_SIGN = "待签收"
ISSUE_SIGNED = "已签收"
ISSUE_CANCELLED = "已取消"

RETURN_DRAFT = "草稿"
RETURN_WAIT_SIGN = "待仓库签收"
RETURN_DONE = "已完成"
RETURN_CANCELLED = "已取消"

TOPUP_DRAFT = "草稿"
TOPUP_WAIT_MANAGER = "待生产经理签字"
TOPUP_WAIT_RECEIVE = "在途"  # 生产经理签字 = 补纱发出，库存已扣减
TOPUP_DONE = "已签收"
TOPUP_CANCELLED = "已取消"
TOPUP_OPEN_STATUSES = (TOPUP_DRAFT, TOPUP_WAIT_MANAGER, TOPUP_WAIT_RECEIVE)
# 补纱申请只能基于已提交的出库单（待签收 / 已签收）。
TOPUP_SOURCE_ISSUE_STATUSES = (ISSUE_WAIT_SIGN, ISSUE_SIGNED)

LIFE_NOT_ARRIVED = "未到货"
LIFE_WAIT_QC = "待质检"
LIFE_IN_QC = "质检中"
LIFE_WAIT_PUTAWAY = "待入库"
LIFE_IN_STOCK = "在库"
LIFE_PARTIAL_ISSUED = "部分出库"
LIFE_ISSUED_OUT = "已出库"
LIFE_CLOSED = "已退回结案"

DEFECTIVE_YARN_ZONE = "不合格纱线区"
DEFECTIVE_YARN_LOCATION = "不合格纱线区"

GRAY_SCALE_GRADES = ("5", "4-5", "4", "3-4", "3", "2-3", "2", "1-2", "1")
GRAY_SCALE_NUMERIC = {
	"5": 5.0,
	"4-5": 4.5,
	"4": 4.0,
	"3-4": 3.5,
	"3": 3.0,
	"2-3": 2.5,
	"2": 2.0,
	"1-2": 1.5,
	"1": 1.0,
}

# Based on GB/T 9994-2018 Official Moisture Regain & knitwear industry wash shrinkage defaults.
# Every row is seeded into `Yarn Fiber Standard` and editable by the user at any time.
DEFAULT_FIBER_STANDARDS = (
	{
		"fiber_name": "羊绒",
		"fiber_name_en": "Cashmere",
		"fiber_code": "CS",
		"official_regain_pct": 15.0,
		"regain_tolerance_pct": 1.5,
		"shrinkage_len_min": -5.0,
		"shrinkage_len_max": 3.0,
		"shrinkage_wid_min": -5.0,
		"shrinkage_wid_max": 3.0,
		"count_tolerance_pct": 3.5,
		"standard_source": "GB/T 9994-2018",
		"sort_order": 10,
	},
	{
		"fiber_name": "羊毛",
		"fiber_name_en": "Wool",
		"fiber_code": "WO",
		"official_regain_pct": 15.0,
		"regain_tolerance_pct": 1.5,
		"shrinkage_len_min": -5.0,
		"shrinkage_len_max": 3.0,
		"shrinkage_wid_min": -5.0,
		"shrinkage_wid_max": 3.0,
		"count_tolerance_pct": 3.5,
		"standard_source": "GB/T 9994-2018",
		"sort_order": 20,
	},
	{
		"fiber_name": "精梳羊毛",
		"fiber_name_en": "Worsted Wool",
		"fiber_code": "WW",
		"official_regain_pct": 18.25,
		"regain_tolerance_pct": 1.5,
		"shrinkage_len_min": -5.0,
		"shrinkage_len_max": 3.0,
		"shrinkage_wid_min": -5.0,
		"shrinkage_wid_max": 3.0,
		"count_tolerance_pct": 3.5,
		"standard_source": "IWTO / GB/T 9994",
		"sort_order": 30,
	},
	{
		"fiber_name": "粗梳羊毛",
		"fiber_name_en": "Woollen Wool",
		"fiber_code": "WL",
		"official_regain_pct": 17.0,
		"regain_tolerance_pct": 1.5,
		"shrinkage_len_min": -5.0,
		"shrinkage_len_max": 3.0,
		"shrinkage_wid_min": -5.0,
		"shrinkage_wid_max": 3.0,
		"count_tolerance_pct": 3.5,
		"standard_source": "IWTO / GB/T 9994",
		"sort_order": 40,
	},
	{
		"fiber_name": "美丽奴羊毛",
		"fiber_name_en": "Merino Wool",
		"fiber_code": "MW",
		"official_regain_pct": 16.0,
		"regain_tolerance_pct": 1.5,
		"shrinkage_len_min": -5.0,
		"shrinkage_len_max": 3.0,
		"shrinkage_wid_min": -5.0,
		"shrinkage_wid_max": 3.0,
		"count_tolerance_pct": 3.5,
		"standard_source": "IWTO / Knitwear",
		"sort_order": 50,
	},
	{
		"fiber_name": "棉",
		"fiber_name_en": "Cotton",
		"fiber_code": "CO",
		"official_regain_pct": 8.5,
		"regain_tolerance_pct": 1.0,
		"shrinkage_len_min": -4.0,
		"shrinkage_len_max": 2.0,
		"shrinkage_wid_min": -4.0,
		"shrinkage_wid_max": 2.0,
		"count_tolerance_pct": 3.0,
		"standard_source": "GB/T 9994-2018",
		"sort_order": 60,
	},
	{
		"fiber_name": "粘胶",
		"fiber_name_en": "Viscose",
		"fiber_code": "VI",
		"official_regain_pct": 13.0,
		"regain_tolerance_pct": 1.5,
		"shrinkage_len_min": -5.0,
		"shrinkage_len_max": 3.0,
		"shrinkage_wid_min": -5.0,
		"shrinkage_wid_max": 3.0,
		"count_tolerance_pct": 3.5,
		"standard_source": "GB/T 9994-2018",
		"sort_order": 70,
	},
	{
		"fiber_name": "莫代尔",
		"fiber_name_en": "Modal",
		"fiber_code": "MD",
		"official_regain_pct": 13.0,
		"regain_tolerance_pct": 1.5,
		"shrinkage_len_min": -4.0,
		"shrinkage_len_max": 2.0,
		"shrinkage_wid_min": -4.0,
		"shrinkage_wid_max": 2.0,
		"count_tolerance_pct": 3.0,
		"standard_source": "GB/T 9994-2018",
		"sort_order": 80,
	},
	{
		"fiber_name": "莱赛尔",
		"fiber_name_en": "Lyocell",
		"fiber_code": "CLY",
		"official_regain_pct": 13.0,
		"regain_tolerance_pct": 1.5,
		"shrinkage_len_min": -4.0,
		"shrinkage_len_max": 2.0,
		"shrinkage_wid_min": -4.0,
		"shrinkage_wid_max": 2.0,
		"count_tolerance_pct": 3.0,
		"standard_source": "GB/T 9994-2018",
		"sort_order": 90,
	},
	{
		"fiber_name": "桑蚕丝",
		"fiber_name_en": "Silk",
		"fiber_code": "SE",
		"official_regain_pct": 11.0,
		"regain_tolerance_pct": 1.2,
		"shrinkage_len_min": -4.0,
		"shrinkage_len_max": 2.0,
		"shrinkage_wid_min": -4.0,
		"shrinkage_wid_max": 2.0,
		"count_tolerance_pct": 3.0,
		"standard_source": "GB/T 9994-2018",
		"sort_order": 100,
	},
	{
		"fiber_name": "亚麻",
		"fiber_name_en": "Linen",
		"fiber_code": "LI",
		"official_regain_pct": 12.0,
		"regain_tolerance_pct": 1.2,
		"shrinkage_len_min": -4.0,
		"shrinkage_len_max": 2.0,
		"shrinkage_wid_min": -4.0,
		"shrinkage_wid_max": 2.0,
		"count_tolerance_pct": 3.5,
		"standard_source": "GB/T 9994-2018",
		"sort_order": 110,
	},
	{
		"fiber_name": "腈纶",
		"fiber_name_en": "Acrylic",
		"fiber_code": "PAN",
		"official_regain_pct": 2.0,
		"regain_tolerance_pct": 0.8,
		"shrinkage_len_min": -3.0,
		"shrinkage_len_max": 2.0,
		"shrinkage_wid_min": -3.0,
		"shrinkage_wid_max": 2.0,
		"count_tolerance_pct": 3.0,
		"standard_source": "GB/T 9994-2018",
		"sort_order": 120,
	},
	{
		"fiber_name": "锦纶",
		"fiber_name_en": "Nylon",
		"fiber_code": "PA",
		"official_regain_pct": 4.5,
		"regain_tolerance_pct": 1.0,
		"shrinkage_len_min": -3.0,
		"shrinkage_len_max": 2.0,
		"shrinkage_wid_min": -3.0,
		"shrinkage_wid_max": 2.0,
		"count_tolerance_pct": 3.0,
		"standard_source": "GB/T 9994-2018",
		"sort_order": 130,
	},
	{
		"fiber_name": "涤纶",
		"fiber_name_en": "Polyester",
		"fiber_code": "PES",
		"official_regain_pct": 0.4,
		"regain_tolerance_pct": 0.5,
		"shrinkage_len_min": -2.5,
		"shrinkage_len_max": 2.0,
		"shrinkage_wid_min": -2.5,
		"shrinkage_wid_max": 2.0,
		"count_tolerance_pct": 2.5,
		"standard_source": "GB/T 9994-2018",
		"sort_order": 140,
	},
	{
		"fiber_name": "氨纶",
		"fiber_name_en": "Spandex",
		"fiber_code": "EL",
		"official_regain_pct": 1.5,
		"regain_tolerance_pct": 0.5,
		"shrinkage_len_min": -3.0,
		"shrinkage_len_max": 2.0,
		"shrinkage_wid_min": -3.0,
		"shrinkage_wid_max": 2.0,
		"count_tolerance_pct": 3.0,
		"standard_source": "GB/T 9994-2018",
		"sort_order": 150,
	},
	{
		"fiber_name": "羊驼毛",
		"fiber_name_en": "Alpaca",
		"fiber_code": "WP",
		"official_regain_pct": 15.0,
		"regain_tolerance_pct": 1.5,
		"shrinkage_len_min": -5.0,
		"shrinkage_len_max": 3.0,
		"shrinkage_wid_min": -5.0,
		"shrinkage_wid_max": 3.0,
		"count_tolerance_pct": 3.5,
		"standard_source": "IWTO / Knitwear",
		"sort_order": 160,
	},
)

DEFAULT_YARN_DEFECTS = (
	{"defect_code": "YRN-CRIT-01", "defect_name_zh": "错色 / 错缸号混装", "defect_name_en": "Wrong Color or Mixed Dye Lot", "category": "Critical", "sort_order": 10},
	{"defect_code": "YRN-CRIT-02", "defect_name_zh": "纱线成分不符", "defect_name_en": "Wrong Fiber Composition", "category": "Critical", "sort_order": 20},
	{"defect_code": "YRN-CRIT-03", "defect_name_zh": "严重色差 / 色花 / 段彩", "defect_name_en": "Severe Shade Off or Uneven Dyeing", "category": "Critical", "sort_order": 30},
	{"defect_code": "YRN-MAJ-01", "defect_name_zh": "纱支偏差超标", "defect_name_en": "Yarn Count Out of Tolerance", "category": "Major", "sort_order": 40},
	{"defect_code": "YRN-MAJ-02", "defect_name_zh": "含水率 / 回潮率超标", "defect_name_en": "Moisture Regain Exceeds Standard", "category": "Major", "sort_order": 50},
	{"defect_code": "YRN-MAJ-03", "defect_name_zh": "洗水前后缩率超标", "defect_name_en": "Wash Shrinkage Out of Spec", "category": "Major", "sort_order": 60},
	{"defect_code": "YRN-MAJ-04", "defect_name_zh": "强力不足 / 易断头", "defect_name_en": "Low Tensile Strength or Easy Break", "category": "Major", "sort_order": 70},
	{"defect_code": "YRN-MAJ-05", "defect_name_zh": "粗细节 / 竹节 / 断纱", "defect_name_en": "Thick/Thin Places or Slubs", "category": "Major", "sort_order": 80},
	{"defect_code": "YRN-MAJ-06", "defect_name_zh": "严重油污 / 水渍 / 霉变", "defect_name_en": "Oil Stain, Water Damage or Mold", "category": "Major", "sort_order": 90},
	{"defect_code": "YRN-MAJ-07", "defect_name_zh": "异纤 / 杂毛 / 飞花污染", "defect_name_en": "Foreign Fiber Contamination", "category": "Major", "sort_order": 100},
	{"defect_code": "YRN-MAJ-08", "defect_name_zh": "捻度不匀 / 扭结起辫", "defect_name_en": "Uneven Twist or Snarling", "category": "Major", "sort_order": 110},
	{"defect_code": "YRN-MIN-01", "defect_name_zh": "筒子成型不良 / 塌边 / 蛛网", "defect_name_en": "Poor Cone Winding or Cobweb", "category": "Minor", "sort_order": 120},
	{"defect_code": "YRN-MIN-02", "defect_name_zh": "接头过多 / 大结头", "defect_name_en": "Excessive Knots or Large Splice", "category": "Minor", "sort_order": 130},
	{"defect_code": "YRN-MIN-03", "defect_name_zh": "轻微色差(允收边缘)", "defect_name_en": "Slight Shade Variation", "category": "Minor", "sort_order": 140},
	{"defect_code": "YRN-MIN-04", "defect_name_zh": "轻微毛羽 / 起毛", "defect_name_en": "Slight Hairiness", "category": "Minor", "sort_order": 150},
	{"defect_code": "YRN-MIN-05", "defect_name_zh": "外包破损 / 缸号标签模糊", "defect_name_en": "Damaged Bag or Unclear Tag", "category": "Minor", "sort_order": 160},
)


def _build_default_yarn_shelf_locations() -> tuple[dict, ...]:
	rows: list[dict] = []
	for zone in ("A", "B", "C", "D"):
		for row_idx in (1, 2):
			for col_idx in (1, 2, 3, 4):
				code = f"Y-{zone}-{row_idx:02d}-{col_idx:02d}"
				rows.append(
					{
						"location_code": code,
						"zone": f"纱线{zone}区",
						"rack": f"Y{zone}{row_idx}",
						"shelf_level": f"第{col_idx}格",
						"row_index": row_idx,
						"col_index": col_idx,
						"display_label": code,
						"capacity_note": "标准纱线货架位（示例）",
					}
				)
	return tuple(rows)


DEFAULT_YARN_SHELF_LOCATIONS = _build_default_yarn_shelf_locations()

DEFAULT_DEFECTIVE_YARN_LOCATION = {
	"location_code": DEFECTIVE_YARN_LOCATION,
	"zone": DEFECTIVE_YARN_ZONE,
	"rack": DEFECTIVE_YARN_LOCATION,
	"shelf_level": "隔离区",
	"row_index": 1,
	"col_index": 1,
	"display_label": "不合格纱线区 / Defective Yarn Zone",
	"capacity_note": "统一隔离存放未通过质检的纱线",
}

HOME_CARDS = (
	{
		"id": "dashboard",
		"zh": "纱线看板",
		"en": "Yarn Dashboard",
		"km": "ផ្ទាំងគ្រប់គ្រងអំបោះ",
		"route": ["yarn-dashboard"],
		"icon": "grid",
		"color": "#1d4ed8",
		"bg": "#eff6ff",
		"badge_key": "in_stock_count",
		"badge_prefix": "在库",
	},
	{
		"id": "receipt",
		"zh": "纱线接收",
		"en": "Yarn Receiving",
		"km": "ទទួលអំបោះ",
		"route": ["List", "Yarn Receipt"],
		"icon": "inbox",
		"color": "#15803d",
		"bg": "#f0fdf4",
		"badge_key": "",
		"badge_prefix": "",
	},
	{
		"id": "records",
		"zh": "纱线记录",
		"en": "Yarn Records",
		"km": "កំណត់ត្រាអំបោះ",
		"route": ["List", "Yarn Record"],
		"icon": "list",
		"color": "#0e7490",
		"bg": "#ecfeff",
		"badge_key": "",
		"badge_prefix": "",
	},
	{
		"id": "qc",
		"zh": "纱线质检",
		"en": "AQL 2.5 QC",
		"km": "ត្រួតពិនិត្យគុណភាព",
		"route": ["List", "Yarn Quality Inspection"],
		"icon": "search",
		"color": "#22c55e",
		"bg": "#ecfdf5",
		"badge_key": "pending_qc_count",
		"badge_prefix": "待检",
	},
	{
		"id": "shade_card",
		"zh": "缸差对色表",
		"en": "Dye Lot Shade Card",
		"km": "តារាងប្រៀបធៀបពណ៌",
		"route": ["List", "Yarn Shade Lot Card"],
		"icon": "image",
		"color": "#7e22ce",
		"bg": "#faf5ff",
		"badge_key": "pending_shade_count",
		"badge_prefix": "待制卡",
	},
	{
		"id": "issue",
		"zh": "纱线出库",
		"en": "Issue Yarn",
		"km": "បញ្ចេញអំបោះ",
		"route": ["List", "Yarn Issue"],
		"icon": "upload",
		"color": "#2563eb",
		"bg": "#eff6ff",
		"badge_key": "pending_issue_count",
		"badge_prefix": "待签",
	},
	{
		"id": "return",
		"zh": "纱线退仓",
		"en": "Return Yarn",
		"km": "ប្រគល់អំបោះត្រឡប់",
		"route": ["List", "Yarn Return"],
		"icon": "rotate-ccw",
		"color": "#c2410c",
		"bg": "#fff7ed",
		"badge_key": "pending_return_count",
		"badge_prefix": "待收",
	},
	{
		"id": "topup",
		"zh": "补纱申请",
		"en": "Yarn Top-up Request",
		"km": "ស្នើសុំអំបោះបន្ថែម",
		"route": ["List", "Yarn Top-up Request"],
		"icon": "plus-circle",
		"color": "#b45309",
		"bg": "#fffbeb",
		"badge_key": "pending_topup_count",
		"badge_prefix": "待办",
	},
	{
		"id": "standards",
		"zh": "成分标准设置",
		"en": "Fiber Standards",
		"km": "ស្តង់ដារសរសៃអំបោះ",
		"route": ["List", "Yarn Fiber Standard"],
		"icon": "sliders",
		"color": "#0f766e",
		"bg": "#f0fdfa",
		"badge_key": "",
		"badge_prefix": "",
	},
	{
		"id": "shelves",
		"zh": "货架位置",
		"en": "Shelf Locations",
		"km": "ទីតាំងធ្នើរស្តុក",
		"route": ["List", "Yarn Shelf Location"],
		"icon": "map-pin",
		"color": "#475569",
		"bg": "#f8fafc",
		"badge_key": "",
		"badge_prefix": "",
	},
)

# 纱线接收单「3. 添加尼龙」: nylon rows always carry this fixed composition.
NYLON_FIBER_NAME = "锦纶"
NYLON_COMPOSITION_JSON = '[{"fiber": "锦纶", "percentage": 100}]'
NYLON_COMPOSITION_SUMMARY = "100% 锦纶"
