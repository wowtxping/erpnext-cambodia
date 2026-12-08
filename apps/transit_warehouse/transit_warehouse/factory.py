"""分厂（Transit Factory）和分厂收货员。

一个分厂登记若干「类别 + 组别」和若干收货员（User）。发到这些组别的发货单，
本分厂收货员可以登录 App 签收；别的分厂的发货单看不到、也签不了。
外发收货人仍可用一次性链接签收（shipment.sign），两种方式签一次即可。
"""

import frappe
from frappe import _

from transit_warehouse import service
from transit_warehouse.domain import rules

FACTORY = "Transit Factory"
STAFF_ROLES = (rules.ROLE_MANAGER, rules.ROLE_USER, "System Manager", "Manufacturing Manager")


def _taken_groups(exclude):
	rows = frappe.get_all(
		"Transit Factory Group", filters={"parenttype": FACTORY, "parent": ["!=", exclude or ""]},
		fields=["parent", "stage", "work_group"], ignore_permissions=True,
	)
	return {rules.factory_group_key(r.stage, r.work_group): r.parent for r in rows}


def validate_factory(doc):
	doc.factory_name = (doc.factory_name or "").strip()
	errors, clean = rules.check_factory_groups([r.as_dict() for r in doc.groups or []], _taken_groups(doc.name))
	if errors:
		frappe.throw("<br>".join(frappe.utils.escape_html(e) for e in errors), title=_("组别有问题"))
	doc.set("groups", clean)
	seen, members = set(), []
	for row in doc.members or []:
		if row.user and row.user not in seen:
			seen.add(row.user)
			members.append({"user": row.user, "full_name": frappe.utils.get_fullname(row.user)})
	doc.set("members", members)


def on_factory_update(doc):
	"""收货员自动加角色（只加不删：同一个人可能还在别的分厂）；在途发货单按新组别重新归属分厂。"""
	sync_in_transit_factories()
	for row in doc.members or []:
		if row.user in ("Administrator", "Guest"):
			continue
		if not frappe.db.exists("Has Role", {"parent": row.user, "parenttype": "User", "role": rules.ROLE_FACTORY}):
			user = frappe.get_doc("User", row.user)
			user.add_roles(rules.ROLE_FACTORY)


def sync_in_transit_factories():
	for row in frappe.get_all("Transit Shipment", filters={"docstatus": 1, "shipment_status": rules.SHIP_IN_TRANSIT},
			fields=["name", "stage", "work_group", "factory"], ignore_permissions=True):
		owner = factory_for(row.stage, row.work_group)
		if (owner or None) != (row.factory or None):
			frappe.db.set_value("Transit Shipment", row.name, "factory", owner, update_modified=False)


def is_staff(user=None):
	roles = frappe.get_roles(user or frappe.session.user)
	return any(r in roles for r in STAFF_ROLES)


def user_factories(user=None):
	user = user or frappe.session.user
	names = frappe.get_all("Transit Factory Member", filters={"parenttype": FACTORY, "user": user},
		pluck="parent", ignore_permissions=True)
	if not names:
		return []
	return frappe.get_all(FACTORY, filters={"name": ["in", names], "enabled": 1}, pluck="name", ignore_permissions=True)


def user_group_keys(user=None):
	names = user_factories(user)
	if not names:
		return []
	rows = frappe.get_all("Transit Factory Group", filters={"parenttype": FACTORY, "parent": ["in", names]},
		fields=["stage", "work_group"], ignore_permissions=True)
	return [rules.factory_group_key(r.stage, r.work_group) for r in rows]


def factory_for(stage, group):
	"""The enabled 分厂 that owns this 类别+组别, or None."""
	rows = frappe.get_all("Transit Factory Group",
		filters={"parenttype": FACTORY, "stage": stage, "work_group": (group or "").strip()},
		pluck="parent", ignore_permissions=True)
	for name in rows:
		if frappe.db.get_value(FACTORY, name, "enabled"):
			return name
	return None


def _restricted(user):
	user = user or frappe.session.user
	return user != "Administrator" and not is_staff(user)


# ---- permission hooks (receiver-only users see only their factory) ----

def shipment_query_conditions(user=None, doctype=None):
	if not _restricted(user):
		return ""
	names = user_factories(user)
	if not names:
		return "1=0"
	quoted = ", ".join(frappe.db.escape(n) for n in names)
	# 发给本分厂的，或本分厂组别转发出去的
	return ("(`tabTransit Shipment`.docstatus = 1 and (`tabTransit Shipment`.factory in ({0})"
		" or `tabTransit Shipment`.from_factory in ({0})))").format(quoted)


def shipment_has_permission(doc, ptype=None, user=None, debug=False):
	if not _restricted(user):
		return True
	if ptype not in ("read", "print"):
		return False
	mine = user_factories(user)
	return doc.docstatus == 1 and any(f and f in mine for f in (doc.factory, doc.get("from_factory")))


def factory_query_conditions(user=None, doctype=None):
	if not _restricted(user):
		return ""
	names = user_factories(user)
	if not names:
		return "1=0"
	return "`tabTransit Factory`.name in ({})".format(", ".join(frappe.db.escape(n) for n in names))


def factory_has_permission(doc, ptype=None, user=None, debug=False):
	if not _restricted(user):
		return True
	return ptype in ("read", "print") and doc.name in user_factories(user)


# ---- what the receiver sees and signs in the app ----

def my_shipments(limit_signed=20):
	keys = set(user_group_keys())
	if not keys:
		return {"factories": [], "pending": [], "signed": []}
	pairs = [k.split("|", 1) for k in keys]
	stages = sorted({p[0] for p in pairs})
	groups = sorted({p[1] for p in pairs})
	fields = ["name", "stage", "work_group", "factory", "total_qty", "dispatch_time", "shipped_at", "sender_name",
		"shipment_status", "receiver_name", "received_at", "sign_method", "package_count", "plate_no",
		"is_transfer", "from_group", "photo_1", "photo_2"]

	def fetch(status, limit=None, order="shipped_at desc"):
		rows = frappe.get_all("Transit Shipment", filters={
			"docstatus": 1, "shipment_status": status, "stage": ["in", stages], "work_group": ["in", groups],
		}, fields=fields, order_by=order, limit_page_length=limit or 0, ignore_permissions=True)
		return [r for r in rows if rules.factory_group_key(r.stage, r.work_group) in keys]

	pending = fetch(rules.SHIP_IN_TRANSIT, order="shipped_at asc")
	signed = fetch(rules.SHIP_SIGNED, limit=limit_signed, order="received_at desc")[:limit_signed]
	# 本分厂组别转发给别的组别的发货单（看对方签收了没有）
	sent = frappe.get_all("Transit Shipment", filters={
		"docstatus": 1, "is_transfer": 1, "from_factory": ["in", user_factories()],
	}, fields=fields, order_by="shipped_at desc", limit_page_length=limit_signed, ignore_permissions=True)
	names = [r.name for r in pending + signed + sent]
	items = {}
	if names:
		for it in frappe.get_all("Transit Shipment Item", filters={"parenttype": "Transit Shipment", "parent": ["in", names]},
				fields=["parent", "style_no", "work_process", "qty"], order_by="idx asc", ignore_permissions=True):
			items.setdefault(it.parent, []).append({"style_no": it.style_no, "work_process": it.work_process, "qty": it.qty})
	for r in pending + signed + sent:
		r["items"] = items.get(r.name, [])
		r["photos"] = [u for u in (r.pop("photo_1", None), r.pop("photo_2", None)) if u]
		r["dispatch_time"] = str(r.dispatch_time or "")[:16]
		r["shipped_at"] = str(r.shipped_at or "")[:16]
		r["received_at"] = str(r.received_at or "")[:16]
	return {"factories": user_factories(), "pending": pending, "signed": signed, "sent": sent}


def sign_as_factory(name, signature):
	from transit_warehouse import shipment

	if rules.ROLE_FACTORY not in frappe.get_roles():
		frappe.throw(_("只有分厂收货员可以在 App 里签收"), frappe.PermissionError)
	frappe.db.sql("SELECT name FROM `tabTransit Shipment` WHERE name=%s FOR UPDATE", name)
	doc = frappe.get_doc("Transit Shipment", name)
	if doc.docstatus != 1:
		frappe.throw(_("这张发货单还没有确认发货"))
	reason = rules.can_factory_sign(
		doc.shipment_status, rules.factory_group_key(doc.stage, doc.work_group), user_group_keys(),
	)
	if reason:
		frappe.throw(_(reason), frappe.PermissionError if "不是发给" in reason else frappe.ValidationError)
	try:
		rules.check_signature(signature)
	except ValueError as exc:
		frappe.throw(str(exc))
	who = frappe.utils.get_fullname(frappe.session.user)
	return shipment.finish_sign(doc, who, shipment.compact_signature(signature), rules.SIGN_BY_APP, frappe.session.user,
		factory_name=factory_for(doc.stage, doc.work_group))


# ---- 组别转发：已签收的组别把货转给别的组别，那个组别签收，完工后送回中转仓

TRANSFER_FIELDS = ["name", "production_order", "style_no", "stage", "work_group", "work_process", "qty",
	"transferred_qty", "received_qty", "owed_qty", "dispatch_time", "shipment", "sign_status", "from_group"]


def _has_cells(names):
	if not names:
		return set()
	return set(frappe.get_all("Transit Dispatch Item", filters={"parenttype": "Transit Dispatch", "parent": ["in", names]},
		pluck="parent", ignore_permissions=True))


def transferable_dispatches():
	"""My factory groups' signed 外发单 that still owe the transit warehouse, grouped by 类别+组别."""
	keys = set(user_group_keys())
	if not keys:
		return {"sources": [], "targets": {}}
	pairs = [k.split("|", 1) for k in keys]
	rows = frappe.get_all("Transit Dispatch", filters={
		"sign_status": rules.SHIP_SIGNED, "owed_qty": [">", 0],
		"stage": ["in", sorted({p[0] for p in pairs})], "work_group": ["in", sorted({p[1] for p in pairs})],
	}, fields=TRANSFER_FIELDS, order_by="dispatch_time desc", limit_page_length=500, ignore_permissions=True)
	celled = _has_cells([r.name for r in rows])
	sources = {}
	for r in rows:
		key = rules.factory_group_key(r.stage, r.work_group)
		if key not in keys or r.name in celled:
			continue
		r["dispatch_time"] = str(r.dispatch_time or "")[:16]
		src = sources.setdefault(key, {"stage": r.stage, "work_group": r.work_group, "dispatches": []})
		src["dispatches"].append(r)
	order = {s: i for i, s in enumerate(rules.STAGES)}
	out = sorted(sources.values(), key=lambda s: (order.get(s["stage"], 9), rules.group_order(s["stage"]).index(s["work_group"])
		if s["work_group"] in rules.group_order(s["stage"]) else 999))
	# 接手组别：同类别、登记了分厂的组别（没有分厂就没人能签收）
	owned = {rules.factory_group_key(g.stage, g.work_group) for g in frappe.get_all("Transit Factory Group",
		filters={"parenttype": FACTORY}, fields=["stage", "work_group"], ignore_permissions=True)}
	targets = {stage: [g for g in rules.group_order(stage) if rules.factory_group_key(stage, g) in owned]
		for stage in {s["stage"] for s in out}}
	return {"sources": out, "targets": targets}


def transfer_to_group(to_group, lines, signature, remarks="", photos=None, package_count=0, plate_no=""):
	from transit_warehouse import shipment

	if rules.ROLE_FACTORY not in frappe.get_roles():
		frappe.throw(_("只有分厂收货员可以转发"), frappe.PermissionError)
	errors, wanted = rules.transfer_lines(lines)
	if errors:
		frappe.throw("<br>".join(frappe.utils.escape_html(e) for e in errors), title=_("不能转发"))
	if len(wanted) > 50:
		frappe.throw(_("一次最多转发 50 张外发单"))
	try:
		rules.check_signature(signature)
	except ValueError as exc:
		frappe.throw(str(exc))
	to_group = (to_group or "").strip()
	keys = user_group_keys()
	sources = []
	for name in sorted(wanted):
		# 锁住源外发单：两个人同时转发 / 中转仓同时收货都不会超过欠数
		frappe.db.sql("SELECT name FROM `tabTransit Dispatch` WHERE name=%s FOR UPDATE", name)
		if not frappe.db.exists("Transit Dispatch", name):
			frappe.throw(_("外发单 {0} 不存在").format(name))
		src = frappe.db.get_value("Transit Dispatch", name, TRANSFER_FIELDS, as_dict=True)
		service.refresh_dispatch(name)  # 用最新的收货 / 转出重新算欠数
		src.owed_qty = frappe.db.get_value("Transit Dispatch", name, "owed_qty")
		src["has_cells"] = name in _has_cells([name])
		errors += rules.check_transfer(src, wanted[name], keys, to_group)
		sources.append(src)
	stages = {s.stage for s in sources}
	groups = {s.work_group for s in sources}
	if len(stages) > 1 or len(groups) > 1:
		errors.append(_("一次只能从一个组别转出"))
	if errors:
		frappe.throw("<br>".join(frappe.utils.escape_html(e) for e in errors), title=_("不能转发"))
	stage, from_group = sources[0].stage, sources[0].work_group
	if not rules.is_valid_group(stage, to_group):
		frappe.throw(_("组别 {0} 不在{1}组别里").format(to_group, stage))
	if not factory_for(stage, to_group):
		frappe.throw(_("组别 {0} 还没有登记分厂，没有人能签收。请先让中转仓主管登记。").format(to_group))
	photos = list(photos or [])[:rules.MAX_PHOTOS] + ["", ""]
	doc = frappe.get_doc({
		"doctype": shipment.SHIPMENT,
		"stage": stage,
		"work_group": to_group,
		"is_transfer": 1,
		"from_group": from_group,
		"from_factory": factory_for(stage, from_group),
		"remarks": remarks,
		"package_count": package_count or 0,
		"plate_no": plate_no or "",
		"photo_1": photos[0],
		"photo_2": photos[1],
		"sender_signature": signature,
		"items": [{"production_order": s.production_order, "work_process": s.work_process, "qty": wanted[s.name],
			"source_dispatch": s.name} for s in sources],
	})
	doc.flags.ignore_permissions = True
	doc.insert()
	doc.submit()
	return shipment.status_info(doc.name)
