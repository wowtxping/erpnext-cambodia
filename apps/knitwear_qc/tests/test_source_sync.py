"""Cross-file consistency contracts for duplicated front-end definitions.

Several QC/piece-rate behaviours are implemented in more than one place (Desk page JS,
Client Scripts stored in fixtures, Python constants). These tests fail when one copy
drifts from the others, so the duplication cannot silently regress again.

They run offline (no Frappe / DB import) and are picked up by
``python3 -m unittest discover -s apps/knitwear_qc/tests``.
"""

import ast
import json
import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[3]
QC_APP = ROOT / "apps" / "knitwear_qc" / "knitwear_qc"
PR_APP = ROOT / "apps" / "knitwear_piece_rate" / "knitwear_piece_rate"
FIXTURES = ROOT / "fixtures" / "customisations.json"
PAGE_DIR = QC_APP / "qc_dashboards" / "page" / "worker_quality_dashboard"

# Canonical 9-row work group layout (base 20 + 15 linking/finishing YX..YF + 10 knitting-only codes = 45 unique).
# Changing this layout requires updating every copy below.
EXPECTED_WORK_GROUP_ROWS = [
    ["A", "S", "C", "2", "3"],
    ["1", "4", "6", "9", "11"],
    ["12", "13", "16", "18", "19", "21"],
    ["8", "10", "15", "20"],
    ["YX", "SX", "JY", "XT", "SF"],
    ["SYM", "FX", "YDJ", "YDC", "JN"],
    ["JH", "LF", "GL", "GT", "YF"],
    ["XY", "DFHD", "FQ", "JYF", "HX"],
    ["HT", "HS", "XR", "BL", "ZCZ"],
]

EXPECTED_KNITTING_WORK_GROUP_ROWS = [
    ["A", "S", "XY", "FX", "DFHD"],
    ["FQ", "SYM", "JYF", "XT", "HX"],
    ["HT", "HS", "YX", "JH"],
    ["GL", "XR", "BL", "ZCZ"],
]

# Canonical QC inspection stage order (also used as Quality Inspection Template names).
EXPECTED_STAGES = [
    "织机 Knitting",
    "缝盘 Linking",
    "后整 Finishing",
    "首件 Initial",
    "中期 In-line",
    "预尾期 Prefinal",
    "尾期 Final",
]

QC_START_JS = ROOT / "site" / "qc_start.js"
START_QC_FORM_SCRIPT = "Production Order: start QC"
START_QC_LIST_SCRIPT = "Production Order: start QC from list"
AUTOFILL_SCRIPT = "Quality Inspection: autofill from PO"


def read_text(path):
    return pathlib.Path(path).read_text(encoding="utf-8")


def module_literals(path):
    """Module-level literal assignments, used to resolve constant names in ASTs."""
    env = {}
    for node in ast.parse(read_text(path)).body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            try:
                env[node.targets[0].id] = ast.literal_eval(node.value)
            except (ValueError, SyntaxError):
                pass
    return env


def resolve_literal(node, env):
    """Like ast.literal_eval, but also resolves module-level constant names."""
    if isinstance(node, ast.Constant):
        return node.value
    if isinstance(node, ast.Name):
        return env[node.id]
    if isinstance(node, (ast.List, ast.Tuple)):
        return [resolve_literal(item, env) for item in node.elts]
    if isinstance(node, ast.Dict):
        return {resolve_literal(k, env): resolve_literal(v, env) for k, v in zip(node.keys, node.values)}
    raise ValueError(ast.dump(node))


def js_array(source, var_name):
    """Return the array assigned to ``var_name`` as a Python list (JS-literal subset)."""
    match = re.search(r"(?:var|const|let)\s+" + re.escape(var_name) + r"\s*=\s*", source)
    if not match:
        raise AssertionError(f"{var_name} assignment not found")
    start = source.index("[", match.end())
    # Blank out string contents (keeping length) so bracket counting ignores them.
    scrubbed = re.sub(r'"[^"]*"', lambda m: "x" * len(m.group(0)), source[start:])
    depth = 0
    for offset, char in enumerate(scrubbed):
        if char == "[":
            depth += 1
        elif char == "]":
            depth -= 1
            if depth == 0:
                end = start + offset + 1
                break
    else:  # pragma: no cover - defensive
        raise AssertionError(f"unbalanced array for {var_name}")
    literal = re.sub(r",(\s*[\]])", r"\1", source[start:end])  # trailing commas are not valid JSON
    return json.loads(literal)


def python_assigned(path, name):
    tree = ast.parse(read_text(path))
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign) and any(
            isinstance(t, ast.Name) and t.id == name for t in node.targets
        ):
            return ast.literal_eval(node.value)
        if isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name) and node.target.id == name:
            return ast.literal_eval(node.value)
    raise AssertionError(f"{name} not found in {path}")


def fixture_rows(doctype):
    return json.loads(read_text(FIXTURES))[doctype]


def client_script(name):
    for row in fixture_rows("Client Script"):
        if row.get("name") == name:
            if not row.get("enabled"):
                raise AssertionError(f"Client Script {name!r} is disabled")
            return row.get("script") or ""
    raise AssertionError(f"Client Script {name!r} missing from fixtures")


def server_script(name):
    for row in fixture_rows("Server Script"):
        if row.get("name") == name:
            if row.get("disabled"):
                raise AssertionError(f"Server Script {name!r} is disabled")
            return row.get("script") or ""
    raise AssertionError(f"Server Script {name!r} missing from fixtures")


def flatten(rows):
    return [group for row in rows for group in row]


class WorkGroupLayoutTests(unittest.TestCase):
    """The 9-row (45-code) work group layout and 4-row (18-code) knitting layout must agree everywhere."""

    def test_qc_dashboard_page_js_rows(self):
        source = read_text(PAGE_DIR / "worker_quality_dashboard.js")
        self.assertEqual(js_array(source, "WORK_GROUP_ROWS"), EXPECTED_WORK_GROUP_ROWS)

    def test_qc_api_rows(self):
        self.assertEqual(
            [list(row) for row in python_assigned(QC_APP / "api.py", "WORK_GROUP_ROWS")],
            EXPECTED_WORK_GROUP_ROWS,
        )

    def test_qc_install_valid_groups(self):
        self.assertEqual(
            list(python_assigned(QC_APP / "install.py", "VALID_WORK_GROUPS")),
            flatten(EXPECTED_WORK_GROUP_ROWS),
        )

    def test_piece_rate_backend_rows(self):
        self.assertEqual(
            [list(row) for row in python_assigned(PR_APP / "domain" / "pricing.py", "WORK_GROUP_ROWS")],
            EXPECTED_WORK_GROUP_ROWS,
        )

    def test_piece_rate_style_approval_js_rows(self):
        source = read_text(
            PR_APP / "knitwear_piece_rate" / "doctype" / "style_piece_rate_approval"
            / "style_piece_rate_approval.js"
        )
        self.assertEqual(js_array(source, "WORK_GROUP_ROWS"), EXPECTED_WORK_GROUP_ROWS)

    def test_piece_rate_production_cost_js_rows(self):
        source = read_text(
            PR_APP / "knitwear_piece_rate" / "doctype" / "production_piece_cost"
            / "production_piece_cost.js"
        )
        self.assertEqual(js_array(source, "PPC_WORK_GROUP_ROWS"), EXPECTED_WORK_GROUP_ROWS)

    def test_quality_inspection_autofill_js_rows(self):
        script = client_script(AUTOFILL_SCRIPT)
        self.assertEqual(js_array(script, "QC_WORK_GROUP_ROWS"), EXPECTED_WORK_GROUP_ROWS)
        self.assertEqual(js_array(script, "QC_KNITTING_WORK_GROUP_ROWS"), EXPECTED_KNITTING_WORK_GROUP_ROWS)
        self.assertIn("缝盘后整组别", script)
        self.assertIn("织机组别", script)
        approval_src = read_text(
            PR_APP / "knitwear_piece_rate" / "doctype" / "style_piece_rate_approval"
            / "style_piece_rate_approval.js"
        )
        self.assertIn("缝盘后整组别", approval_src)
        self.assertIn("织机组别", approval_src)

    def test_knitting_work_group_rows_sync(self):
        self.assertEqual(
            [list(row) for row in python_assigned(PR_APP / "domain" / "pricing.py", "KNITTING_WORK_GROUP_ROWS")],
            EXPECTED_KNITTING_WORK_GROUP_ROWS,
        )
        approval_src = read_text(
            PR_APP / "knitwear_piece_rate" / "doctype" / "style_piece_rate_approval"
            / "style_piece_rate_approval.js"
        )
        self.assertEqual(js_array(approval_src, "KNITTING_WORK_GROUP_ROWS"), EXPECTED_KNITTING_WORK_GROUP_ROWS)
        ppc_src = read_text(
            PR_APP / "knitwear_piece_rate" / "doctype" / "production_piece_cost"
            / "production_piece_cost.js"
        )
        self.assertEqual(js_array(ppc_src, "PPC_KNITTING_WORK_GROUP_ROWS"), EXPECTED_KNITTING_WORK_GROUP_ROWS)

    def test_knitwear_qc_verdict_server_script_valid_groups(self):
        script = server_script("Knitwear QC verdict")
        tree = ast.parse(script)
        valid_groups = None
        for node in ast.walk(tree):
            if isinstance(node, ast.Assign) and any(
                isinstance(t, ast.Name) and t.id == "VALID_WORK_GROUPS" for t in node.targets
            ):
                valid_groups = ast.literal_eval(node.value)
        self.assertIsNotNone(valid_groups, "VALID_WORK_GROUPS missing in Knitwear QC verdict")
        self.assertEqual(list(valid_groups), flatten(EXPECTED_WORK_GROUP_ROWS))
        self.assertIn("not in VALID_WORK_GROUPS", script)


class QCStageOrderTests(unittest.TestCase):
    """The seven inspection stages must keep the same order in every entry point."""

    def test_workspace_tile_stages(self):
        source = read_text(QC_START_JS)
        self.assertEqual([pair[0] for pair in js_array(source, "STAGES")], EXPECTED_STAGES)

    def test_production_order_form_stages(self):
        script = client_script(START_QC_FORM_SCRIPT)
        self.assertEqual([pair[0] for pair in js_array(script, "stages")], EXPECTED_STAGES)

    def test_production_order_list_stages(self):
        script = client_script(START_QC_LIST_SCRIPT)
        self.assertEqual([pair[0] for pair in js_array(script, "stages")], EXPECTED_STAGES)

    def test_autofill_templates_order(self):
        script = client_script(AUTOFILL_SCRIPT)
        self.assertEqual(js_array(script, "QC_STAGE_TEMPLATES"), EXPECTED_STAGES)

    def test_install_templates_cover_every_stage(self):
        tree = ast.parse(read_text(QC_APP / "install.py"))
        env = module_literals(QC_APP / "install.py")
        templates = None
        for node in ast.walk(tree):
            if isinstance(node, ast.Assign) and any(
                isinstance(t, ast.Name) and t.id == "STAGE_CHECKLIST_TEMPLATES" for t in node.targets
            ):
                templates = resolve_literal(node.value, env)
        self.assertIsNotNone(templates)
        self.assertEqual(sorted(templates), sorted(EXPECTED_STAGES))


class DashboardPageWiringTests(unittest.TestCase):
    """The Desk Page JS lives only in the page module; no stale duplicate may return."""

    def test_page_json_matches_dashboard_title_and_module(self):
        meta = json.loads(read_text(PAGE_DIR / "worker_quality_dashboard.json"))
        self.assertEqual(meta["page_name"], "worker-quality-dashboard")
        self.assertEqual(meta["module"], "QC Dashboards")
        self.assertEqual(meta["standard"], "Yes")
        self.assertEqual(meta["title"], "QA品质实时看板 QA Quality Dashboard")

    def test_page_module_js_exists(self):
        self.assertTrue((PAGE_DIR / "worker_quality_dashboard.js").is_file())

    def test_no_stale_public_js_duplicate(self):
        # Frappe 16 serves standard Page JS from {module}/page/{name}/{name}.js only;
        # public/js copies are never loaded and previously drifted out of date.
        stale = QC_APP / "public" / "js" / "worker_quality_dashboard.js"
        self.assertFalse(stale.exists(), f"{stale} is dead code; remove it instead of syncing two files")

    def test_dashboard_not_loaded_twice_via_hooks(self):
        hooks = read_text(QC_APP / "hooks.py")
        self.assertNotIn("worker_quality_dashboard", hooks)

    def test_install_page_creation_matches_page_json(self):
        tree = ast.parse(read_text(QC_APP / "install.py"))
        env = module_literals(QC_APP / "install.py")
        ensure_page = next(
            node for node in ast.walk(tree)
            if isinstance(node, ast.FunctionDef) and node.name == "ensure_page"
        )
        page_meta = None
        for node in ast.walk(ensure_page):
            if isinstance(node, ast.Dict):
                value = resolve_literal(node, env)
                if value.get("doctype") == "Page":
                    page_meta = value
                    break
        self.assertIsNotNone(page_meta, "ensure_page() no longer creates a Page dict")
        meta = json.loads(read_text(PAGE_DIR / "worker_quality_dashboard.json"))
        for key in ("page_name", "title", "module", "standard"):
            self.assertEqual(
                page_meta.get(key),
                meta[key],
                f"ensure_page() creates Page with stale {key!r}; fresh local sites would differ from the JSON",
            )


class StaticAssetCacheBustingTests(unittest.TestCase):
    """qc_start.js is copied to the site and referenced with a version query string."""

    def _versions(self):
        versions = {}
        for script in ("local/init-site.sh", "local/restore-backup.sh"):
            text = read_text(ROOT / script)
            found = re.findall(r"/files/qc_start\.js\?v=([A-Za-z0-9_-]+)", text)
            self.assertTrue(found, f"{script} no longer wires /files/qc_start.js")
            versions[script] = set(found)
        return versions

    def test_cache_version_matches_in_both_site_scripts(self):
        versions = self._versions()
        self.assertEqual(versions["local/init-site.sh"], versions["local/restore-backup.sh"])

    def test_cache_version_has_expected_shape(self):
        (version,) = self._versions()["local/init-site.sh"]
        self.assertRegex(version, r"^\d{8}[a-z]$")


if __name__ == "__main__":
    unittest.main()
