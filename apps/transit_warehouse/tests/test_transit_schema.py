import json
import pathlib
import re
import sys
import unittest

APP_ROOT = pathlib.Path(__file__).resolve().parents[1]
if str(APP_ROOT) not in sys.path:
	sys.path.insert(0, str(APP_ROOT))

from transit_warehouse.domain import rules  # noqa: E402

PKG = APP_ROOT / "transit_warehouse"
DOCTYPE_ROOT = PKG / "transit_warehouse" / "doctype"
PAGE_JS = PKG / "transit_warehouse" / "page" / "transit_home" / "transit_home.js"
FORBIDDEN_META_FIELDNAMES = {"process", "fields", "permissions", "status"}


class TestFactory(unittest.TestCase):
	def test_factory_receiver_is_read_only_and_scoped(self):
		for name in ("transit_shipment", "transit_factory"):
			data = json.loads((DOCTYPE_ROOT / name / (name + ".json")).read_text(encoding="utf-8"))
			perm = [p for p in data["permissions"] if p["role"] == rules.ROLE_FACTORY]
			self.assertEqual(len(perm), 1, name)
			for right in ("write", "create", "delete", "submit", "cancel", "amend"):
				self.assertFalse(perm[0].get(right), (name, right))
		for name in ("transit_dispatch", "transit_receipt", "transit_process"):
			data = json.loads((DOCTYPE_ROOT / name / (name + ".json")).read_text(encoding="utf-8"))
			self.assertNotIn(rules.ROLE_FACTORY, {p["role"] for p in data["permissions"]}, name)
		hooks = (PKG / "hooks.py").read_text(encoding="utf-8")
		for dt in ("Transit Shipment", "Transit Factory"):
			self.assertIn('"{}": "transit_warehouse.factory.'.format(dt), hooks)
		page = json.loads((PAGE_JS.parent / "transit_home.json").read_text(encoding="utf-8"))
		self.assertIn(rules.ROLE_FACTORY, {r["role"] for r in page["roles"]})

	def test_signatures_are_compacted(self):
		page = PAGE_JS.read_text(encoding="utf-8")
		# 公用签名弹窗（signature_compact.js）先在手机上裁白边压缩，后台再压成 2 位 PNG
		self.assertIn("window.ErpSignature.open(", page)
		self.assertIn("onConfirm: (res) => opts.onConfirm(res.signature)", page)
		self.assertNotIn("function tw_compact_signature", page)
		# 拍照使用公用 ErpCamera（photo_camera.js），私有上传且严格压缩到 100 KB 内
		self.assertIn("window.ErpCamera.open(", page)
		self.assertIn("isPrivate: true", page)
		self.assertNotIn("catch (e) { blob = file; }", page)
		ship = (PKG / "shipment.py").read_text(encoding="utf-8")
		self.assertIn("doc.sender_signature = compact_signature(", ship)
		self.assertIn("compact_signature(signature)", (PKG / "factory.py").read_text(encoding="utf-8"))
		self.assertIn("transit_warehouse.patches.v1_3.compact_shipment_signatures", (PKG / "patches.txt").read_text(encoding="utf-8"))
		form_js = (DOCTYPE_ROOT / "transit_shipment" / "transit_shipment.js").read_text(encoding="utf-8")
		self.assertIn("max-height: 160px", form_js)

	def test_receipt_needs_signature(self):
		rec = json.loads((DOCTYPE_ROOT / "transit_receipt" / "transit_receipt.json").read_text(encoding="utf-8"))
		fields = {f["fieldname"]: f for f in rec["fields"]}
		self.assertEqual(fields["receiver_signature"]["fieldtype"], "Signature")
		self.assertEqual(fields["signed_by"].get("read_only"), 1)
		ship = json.loads((DOCTYPE_ROOT / "transit_shipment" / "transit_shipment.json").read_text(encoding="utf-8"))
		sf = {f["fieldname"]: f for f in ship["fields"]}
		self.assertEqual(sf["package_count"]["fieldtype"], "Int")
		self.assertEqual(sf["plate_no"]["fieldtype"], "Data")
		service = (PKG / "service.py").read_text(encoding="utf-8")
		self.assertIn("_require_receipt_signature(doc)", service)
		self.assertIn("请先签字再收货", service)
		page = PAGE_JS.read_text(encoding="utf-8")
		self.assertIn('__("签字收货")', page)
		self.assertIn("tw-packages", page)
		self.assertIn("tw-plate", page)
		self.assertIn("transit_warehouse.patches.v1_3.compact_signatures_v2", (PKG / "patches.txt").read_text(encoding="utf-8"))

	def test_factory_sign_endpoint_needs_login(self):
		api = (PKG / "api.py").read_text(encoding="utf-8")
		block = api.split("def factory_sign_shipment")[0].rsplit("@frappe.whitelist", 1)[1]
		self.assertNotIn("allow_guest", block)
		factory = (PKG / "factory.py").read_text(encoding="utf-8")
		self.assertIn("FOR UPDATE", factory)
		self.assertIn("can_factory_sign", factory)


class TestSchema(unittest.TestCase):
	def test_doctypes(self):
		files = sorted(DOCTYPE_ROOT.glob("*/*.json"))
		names = {json.loads(f.read_text(encoding="utf-8"))["name"] for f in files}
		self.assertEqual(names, {
			"Transit Dispatch", "Transit Dispatch Item", "Transit Receipt", "Transit Receipt Item", "Transit Process",
			"Transit Shipment", "Transit Shipment Item", "Transit Factory", "Transit Factory Group", "Transit Factory Member",
			"Transit Piece Arrival", "Transit Piece Arrival Item", "Transit Color Line",
		})
		for f in files:
			data = json.loads(f.read_text(encoding="utf-8"))
			self.assertEqual(data["module"], "Transit Warehouse")
			fieldnames = [x["fieldname"] for x in data["fields"]]
			self.assertEqual(fieldnames, data["field_order"])
			self.assertFalse(set(fieldnames) & FORBIDDEN_META_FIELDNAMES, f)
			for x in data["fields"]:
				if x["fieldtype"] in ("Link", "Table"):
					self.assertTrue(x.get("options"), x)
			if not data.get("istable"):
				roles = {p["role"] for p in data["permissions"]}
				self.assertTrue(set(rules.ALL_TRANSIT_ROLES) <= roles)

	def test_dispatch_fields(self):
		data = json.loads((DOCTYPE_ROOT / "transit_dispatch" / "transit_dispatch.json").read_text(encoding="utf-8"))
		fields = {f["fieldname"]: f for f in data["fields"]}
		self.assertEqual(fields["stage"]["options"].split("\n"), list(rules.STAGES))
		self.assertEqual(fields["receive_status"]["options"].split("\n"), list(rules.RECEIVE_STATUSES))
		self.assertEqual(fields["production_order"]["options"], "Production Order")
		self.assertEqual(fields["work_process"]["options"], "Transit Process")
		for ro in ("received_qty", "owed_qty", "receive_status"):
			self.assertEqual(fields[ro].get("read_only"), 1)

	def test_shipment_is_locked_after_submit(self):
		data = json.loads((DOCTYPE_ROOT / "transit_shipment" / "transit_shipment.json").read_text(encoding="utf-8"))
		self.assertEqual(data["is_submittable"], 1)
		fields = {f["fieldname"]: f for f in data["fields"]}
		self.assertEqual(fields["shipment_status"]["options"].split("\n"), list(rules.SHIP_STATUSES))
		self.assertEqual(fields["amended_from"]["options"], "Transit Shipment")
		self.assertEqual(fields["sender_signature"]["fieldtype"], "Signature")
		self.assertEqual(fields["sign_token_hash"].get("hidden"), 1)
		perms = {p["role"]: p for p in data["permissions"]}
		self.assertEqual(perms["Transit Warehouse User"].get("submit"), 1)
		self.assertFalse(perms["Transit Warehouse User"].get("cancel"))
		self.assertEqual(perms["Transit Warehouse Manager"].get("cancel"), 1)
		dispatch = json.loads((DOCTYPE_ROOT / "transit_dispatch" / "transit_dispatch.json").read_text(encoding="utf-8"))
		user = {p["role"]: p for p in dispatch["permissions"]}["Transit Warehouse User"]
		self.assertFalse(user.get("create"))
		self.assertFalse(user.get("write"))

	def test_link_signing_disabled(self):
		"""一次性链接 / 二维码签收已停用：没有免登录接口，旧链接页面不查任何单据。"""
		for path in PKG.rglob("*.py"):
			self.assertNotIn("allow_guest", path.read_text(encoding="utf-8"), path)
		html = (PKG / "www" / "transit_sign.html").read_text(encoding="utf-8")
		self.assertIn('name="robots" content="noindex', html)
		self.assertNotIn("<script", html)
		page_py = (PKG / "www" / "transit_sign.py").read_text(encoding="utf-8")
		self.assertNotIn("import", page_py)
		ship = (PKG / "shipment.py").read_text(encoding="utf-8")
		for gone in ("issue_token", "set_encrypted_password", "pyqrcode", "public_view"):
			self.assertNotIn(gone, ship)
		js = PAGE_JS.read_text(encoding="utf-8")
		for gone in ("get_sign_link", "<img alt=\"QR\"", "复制链接"):
			self.assertNotIn(gone, js)
		self.assertIn("transit_warehouse.patches.v1_3.revoke_sign_links", (PKG / "patches.txt").read_text(encoding="utf-8"))

	def test_page_js_uses_existing_api(self):
		js = PAGE_JS.read_text(encoding="utf-8")
		api = (PKG / "api.py").read_text(encoding="utf-8")
		for method in set(re.findall(r'TW_API \+ "(\w+)"', js)):
			self.assertIn("def " + method + "(", api, method)
		for stage in rules.STAGES:
			self.assertIn(stage, js)

	def test_no_brand_name_leak(self):
		banned = ("chun" + "xue", "春" + "雪")
		for path in APP_ROOT.rglob("*"):
			if path.is_file() and path.suffix in (".py", ".js", ".json", ".toml", ".md", ".txt", ".html"):
				text = path.read_text(encoding="utf-8").lower()
				for word in banned:
					self.assertNotIn(word, text, path)


class TestPieceArrivalSchema(unittest.TestCase):
	def test_doctypes_and_page(self):
		head = json.loads((DOCTYPE_ROOT / "transit_piece_arrival" / "transit_piece_arrival.json").read_text(encoding="utf-8"))
		item = json.loads((DOCTYPE_ROOT / "transit_piece_arrival_item" / "transit_piece_arrival_item.json").read_text(encoding="utf-8"))
		hf = {f["fieldname"]: f for f in head["fields"]}
		self.assertEqual(hf["production_order"]["options"], "Production Order")
		self.assertEqual(hf["items"]["options"], item["name"])
		itf = {f["fieldname"]: f for f in item["fields"]}
		self.assertEqual(tuple(itf["work_group"]["options"].split("\n")), rules.PIECE_GROUPS)
		self.assertEqual(tuple(itf["piece_type"]["options"].split("\n")), rules.PIECE_TYPES)
		self.assertFalse(itf["color_name"].get("reqd"))
		self.assertEqual(itf["qty"]["fieldtype"], "Int")
		self.assertNotIn(rules.ROLE_FACTORY, {p["role"] for p in head["permissions"]})
		for d in (head, item):
			self.assertFalse(FORBIDDEN_META_FIELDNAMES & {f["fieldname"] for f in d["fields"]})
		page = PAGE_JS.read_text(encoding="utf-8")
		self.assertIn("tw-act piece", page)
		self.assertIn("国内来片", page)
		self.assertIn("grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 12px; }", page)
		api = (PKG / "api.py").read_text(encoding="utf-8")
		for fn in ("def create_piece_arrival", "def list_piece_arrivals", "def get_piece_colors", '"can_arrive"'):
			self.assertIn(fn, api)

	def test_sign_and_submit(self):
		"""收片单要能签字提交：可提交 + 签名字段 + 收片员有 提交 权限；提交前后台校验签名。"""
		head = json.loads((DOCTYPE_ROOT / "transit_piece_arrival" / "transit_piece_arrival.json").read_text(encoding="utf-8"))
		self.assertEqual(head.get("is_submittable"), 1)
		hf = {f["fieldname"]: f for f in head["fields"]}
		self.assertEqual(hf["receiver_signature"]["fieldtype"], "Signature")
		self.assertTrue(hf["signed_by"]["read_only"] and hf["signed_at"]["read_only"])
		self.assertEqual(hf["amended_from"]["options"], head["name"])
		self.assertEqual(set(head["field_order"]), set(hf))
		perms = {p["role"]: p for p in head["permissions"]}
		self.assertEqual(perms["Transit Warehouse User"].get("submit"), 1)
		self.assertEqual(perms["Transit Warehouse User"].get("write"), 1)
		self.assertFalse(perms["Transit Warehouse User"].get("cancel"))
		self.assertEqual(perms["Transit Warehouse Manager"].get("cancel"), 1)
		ctrl = (DOCTYPE_ROOT / "transit_piece_arrival" / "transit_piece_arrival.py").read_text(encoding="utf-8")
		self.assertIn("def before_submit", ctrl)
		svc = (PKG / "service.py").read_text(encoding="utf-8")
		self.assertIn("def sign_piece_arrival", svc)
		api = (PKG / "api.py").read_text(encoding="utf-8")
		self.assertIn("def sign_piece_arrival(name, signature)", api)
		page = PAGE_JS.read_text(encoding="utf-8")
		self.assertIn('set_primary_action(__("签字提交")', page)
		self.assertIn('"create_piece_arrival", Object.assign({ signature: sig }', page)


if __name__ == "__main__":
	unittest.main()
