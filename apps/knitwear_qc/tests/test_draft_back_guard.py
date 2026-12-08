"""Offline checks for draft_back_guard.js, knitwear_qc hooks, and QI sample fields."""

from __future__ import annotations

import json
from pathlib import Path
import shutil
import subprocess
import textwrap
import unittest

QC_ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = QC_ROOT.parents[1]
BACK_GUARD_JS = QC_ROOT / "knitwear_qc" / "public" / "js" / "draft_back_guard.js"


class DraftBackGuardTests(unittest.TestCase):
	def test_hooks_registers_draft_back_guard_asset(self):
		hooks = (QC_ROOT / "knitwear_qc" / "hooks.py").read_text(encoding="utf-8")
		self.assertIn("/assets/knitwear_qc/js/draft_back_guard.js?v=2", hooks)

	def test_guard_covers_both_doctypes_with_bilingual_prompt(self):
		js = BACK_GUARD_JS.read_text(encoding="utf-8")
		for token in (
			"Quality Inspection",
			"Style Piece Rate Approval",
			"继续验货",
			"退出验货",
			"Continue",
			"Exit",
			"popstate",
			"pushState",
		):
			self.assertIn(token, js)

	def test_behavioral_back_navigation_across_forms(self):
		node = (
			shutil.which("node")
			or shutil.which("node.exe")
			or (
				"/mnt/c/Program Files/nodejs/node.exe"
				if Path("/mnt/c/Program Files/nodejs/node.exe").exists()
				else None
			)
		)
		self.assertIsNotNone(node, "node is required to run behavioral back-guard tests")

		js_source = BACK_GUARD_JS.read_text(encoding="utf-8")
		script = textwrap.dedent(
			f"""
			const assert = require("node:assert/strict");
			const vm = require("node:vm");

			const jsCode = {json.dumps(js_source)};

			function createEnv() {{
				const capturePopListeners = [];
				const docListeners = {{}};
				const formHandlers = {{}};
				const dialogs = [];

				const historyStack = [{{ state: null, route: ["List", "Quality Inspection"] }}];
				let historyIndex = 0;

				function routeToStr(route) {{
					return Array.isArray(route) ? route.join("/") : String(route || "");
				}}

				function routeToSubPath(route) {{
					if (!Array.isArray(route)) return "";
					if (route[0] === "Form") {{
						return route[1].toLowerCase().replace(/ /g, "-") + "/" + route[2];
					}}
					if (route[0] === "List") {{
						return route[1].toLowerCase().replace(/ /g, "-");
					}}
					return route.join("/");
				}}

				const location = {{
					pathname: "/desk/quality-inspection",
					get href() {{
						return "http://localhost:8080/desk/" + routeToSubPath(historyStack[historyIndex].route);
					}},
				}};

				const history = {{
					get state() {{
						return historyStack[historyIndex].state;
					}},
					pushState(state, _title, _url) {{
						historyStack.splice(historyIndex + 1);
						historyStack.push({{
							state: state ? JSON.parse(JSON.stringify(state)) : null,
							route: [...frappe.currentRoute],
						}});
						historyIndex = historyStack.length - 1;
					}},
					replaceState(state, _title, _url) {{
						historyStack[historyIndex] = {{
							state: state ? JSON.parse(JSON.stringify(state)) : null,
							route: [...frappe.currentRoute],
						}};
					}},
					go(delta) {{
						const target = Math.max(0, Math.min(historyStack.length - 1, historyIndex + delta));
						historyIndex = target;
						dispatchPopstate();
					}},
					back() {{
						history.go(-1);
					}},
				}};

				function routerHandlePop() {{
					const entry = historyStack[historyIndex];
					const subPath = routeToSubPath(entry.route);
					const rerouteTarget = frappe.re_route[subPath];
					if (rerouteTarget && rerouteTarget === frappe.currentSubPath) {{
						history.back();
						return;
					}}
					frappe.currentRoute = [...entry.route];
					frappe.currentSubPath = subPath;
					if (entry.route[0] === "List" && frappe.route_history.length > 1) {{
						frappe.route_history.pop();
					}}
				}}

				function dispatchPopstate() {{
					const entry = historyStack[historyIndex];
					frappe.currentRoute = [...entry.route];
					let stopped = false;
					const ev = {{
						state: entry.state,
						preventDefault() {{}},
						stopImmediatePropagation() {{
							stopped = true;
						}},
					}};
					for (const fn of capturePopListeners) {{
						fn(ev);
						if (stopped) break;
					}}
					if (!stopped) {{
						routerHandlePop();
					}}
				}}

				function triggerDoc(eventName, ...args) {{
					for (const fn of docListeners[eventName] || []) {{
						fn({{ type: eventName }}, ...args);
					}}
				}}

				class MockDialog {{
					constructor(opts) {{
						this.opts = opts;
						this.shown = false;
						this.$wrapper = {{
							find() {{
								return {{ css() {{}} }};
							}},
						}};
						dialogs.push(this);
					}}
					show() {{
						this.shown = true;
					}}
					hide() {{
						this.shown = false;
						if (this.onhide) this.onhide();
					}}
					get_secondary_btn() {{
						return {{
							length: 1,
							removeClass() {{ return this; }},
							addClass() {{ return this; }},
						}};
					}}
				}}

				const frappe = {{
					currentRoute: ["List", "Quality Inspection"],
					currentSubPath: "quality-inspection",
					route_history: [["List", "Quality Inspection"]],
					re_route: {{}},
					get_route() {{
						return [...this.currentRoute];
					}},
					get_route_str() {{
						return routeToStr(this.currentRoute);
					}},
					set_route(...args) {{
						const route = Array.isArray(args[0]) ? args[0] : args;
						this.currentRoute = [...route];
						this.currentSubPath = routeToSubPath(route);
						this.route_history.push([...route]);
						history.pushState(null, "", "");
					}},
					ui: {{
						Dialog: MockDialog,
						form: {{
							on(dt, handlers) {{
								formHandlers[dt] = handlers;
							}},
						}},
					}},
				}};

				const documentObj = {{
					addEventListener() {{}},
				}};

				const windowObj = {{
					history,
					location,
					frappe,
					cur_frm: null,
					confirm() {{ return false; }},
					addEventListener(name, fn, capture) {{
						if (name === "popstate" && capture) {{
							capturePopListeners.push(fn);
						}}
					}},
				}};

				function dollar(target) {{
					if (target !== documentObj) return {{}};
					return {{
						on(evName, fn) {{
							docListeners[evName] = docListeners[evName] || [];
							docListeners[evName].push(fn);
						}},
					}};
				}}
				windowObj.$ = dollar;

				const context = {{
					window: windowObj,
					document: documentObj,
					history,
					location,
					frappe,
					$: dollar,
					cint: (v) => parseInt(v || 0, 10) || 0,
					setTimeout: (fn) => {{ fn(); return 1; }},
					console,
				}};
				context.globalThis = context;
				vm.runInNewContext(jsCode, context);

				function makeFrm(doctype, name, opts = {{}}) {{
					const frm = {{
						doctype,
						docname: name,
						in_form: true,
						meta: {{ in_dialog: 0 }},
						doc: {{
							doctype,
							name,
							docstatus: opts.docstatus ?? 0,
							workflow_state: opts.workflow_state,
							__islocal: opts.isNew ? 1 : 0,
							__unsaved: opts.isDirty ? 1 : 0,
						}},
						is_new() {{ return Boolean(this.doc.__islocal); }},
						is_dirty() {{ return Boolean(this.doc.__unsaved); }},
						is_form_builder() {{ return false; }},
					}};
					return frm;
				}}

				function openForm(frm) {{
					frappe.set_route("Form", frm.doctype, frm.docname);
					windowObj.cur_frm = frm;
					triggerDoc("form-refresh", frm);
					if (formHandlers[frm.doctype] && formHandlers[frm.doctype].refresh) {{
						formHandlers[frm.doctype].refresh(frm);
					}}
				}}

				function saveForm(frm, newName) {{
					if (frm.is_new() && newName) {{
						const oldSubPath = routeToSubPath(["Form", frm.doctype, frm.docname]);
						const newSubPath = routeToSubPath(["Form", frm.doctype, newName]);
						frappe.re_route[oldSubPath] = newSubPath;
						frappe.route_history = frappe.route_history.filter(
							(r) => r.join("/") !== frappe.get_route_str()
						);
						frm.docname = newName;
						frm.doc.name = newName;
						history.replaceState(null, null, " ");
						frappe.set_route("Form", frm.doctype, newName);
					}} else {{
						history.replaceState(null, null, " ");
					}}
					frm.doc.__islocal = 0;
					frm.doc.__unsaved = 0;
					triggerDoc("save", frm.doc);
					if (formHandlers[frm.doctype] && formHandlers[frm.doctype].after_save) {{
						formHandlers[frm.doctype].after_save(frm);
					}}
					triggerDoc("form-refresh", frm);
					if (formHandlers[frm.doctype] && formHandlers[frm.doctype].refresh) {{
						formHandlers[frm.doctype].refresh(frm);
					}}
				}}

				return {{
					windowObj,
					frappe,
					dialogs,
					historyStack,
					makeFrm,
					openForm,
					saveForm,
					dirtyForm(frm) {{
						frm.doc.__unsaved = 1;
						triggerDoc("dirty");
					}},
					pressBack() {{
						assert.ok(historyIndex > 0, "expected history entry behind current");
						historyIndex -= 1;
						dispatchPopstate();
					}},
					resetToList(doctype) {{
						historyStack.length = 0;
						historyStack.push({{ state: null, route: ["List", doctype] }});
						historyIndex = 0;
						frappe.currentRoute = ["List", doctype];
						frappe.currentSubPath = routeToSubPath(["List", doctype]);
						frappe.route_history = [["List", doctype]];
						frappe.re_route = {{}};
						windowObj.cur_frm = null;
						triggerDoc("page-change");
					}},
					get stackLen() {{ return historyStack.length; }},
					get index() {{ return historyIndex; }},
				}};
			}}

			// 1. Saved Draft Quality Inspection exits directly with 0 dialogs.
			{{
				const env = createEnv();
				const frm = env.makeFrm("Quality Inspection", "MAT-QA-2026-00001", {{ isNew: false, isDirty: false }});
				env.openForm(frm);
				assert.equal(env.stackLen, 2);
				env.pressBack();
				assert.equal(env.dialogs.length, 0);
				assert.deepEqual(env.frappe.get_route(), ["List", "Quality Inspection"]);
			}}

			// 2. Unsaved new Quality Inspection prompts; Continue keeps form; Exit leaves.
			{{
				const env = createEnv();
				const frm = env.makeFrm("Quality Inspection", "new-quality-inspection-1", {{ isNew: true, isDirty: true }});
				env.openForm(frm);
				assert.equal(env.stackLen, 3);
				env.pressBack();
				assert.equal(env.dialogs.length, 1);
				assert.match(env.dialogs[0].opts.title, /确认退出验货/);
				env.dialogs[0].opts.primary_action();
				assert.deepEqual(env.frappe.get_route(), ["Form", "Quality Inspection", "new-quality-inspection-1"]);
				env.pressBack();
				assert.equal(env.dialogs.length, 2);
				env.dialogs[1].opts.secondary_action();
				assert.deepEqual(env.frappe.get_route(), ["List", "Quality Inspection"]);
			}}

			// 3. Saving a new Quality Inspection allows direct Back with 0 dialogs.
			{{
				const env = createEnv();
				const frm = env.makeFrm("Quality Inspection", "new-quality-inspection-2", {{ isNew: true, isDirty: true }});
				env.openForm(frm);
				env.saveForm(frm, "MAT-QA-2026-00002");
				env.pressBack();
				assert.equal(env.dialogs.length, 0);
				assert.deepEqual(env.frappe.get_route(), ["List", "Quality Inspection"]);
			}}

			// 4. Editing a saved Draft QI then saving (wiping history.state) exits on a SINGLE Back press.
			{{
				const env = createEnv();
				const frm = env.makeFrm("Quality Inspection", "MAT-QA-2026-00003", {{ isNew: false, isDirty: false }});
				env.openForm(frm);
				env.dirtyForm(frm);
				assert.equal(env.stackLen, 3);
				env.saveForm(frm);
				assert.equal(env.windowObj.history.state, null);
				env.pressBack();
				assert.equal(env.dialogs.length, 0);
				assert.deepEqual(env.frappe.get_route(), ["List", "Quality Inspection"]);
			}}

			// 5. Multiple edit -> save cycles reuse sentinel and still exit on a SINGLE Back press.
			{{
				const env = createEnv();
				const frm = env.makeFrm("Quality Inspection", "MAT-QA-2026-00004", {{ isNew: false, isDirty: false }});
				env.openForm(frm);
				env.dirtyForm(frm);
				env.saveForm(frm);
				env.dirtyForm(frm);
				assert.equal(env.stackLen, 3);
				env.saveForm(frm);
				assert.equal(env.stackLen, 3);
				env.pressBack();
				assert.equal(env.dialogs.length, 0);
				assert.deepEqual(env.frappe.get_route(), ["List", "Quality Inspection"]);
			}}

			// 6. Style Piece Rate Approval: saved draft exits, unsaved prompts, after save exits.
			{{
				const env = createEnv();
				env.resetToList("Style Piece Rate Approval");
				const saved = env.makeFrm("Style Piece Rate Approval", "SPRA-001", {{
					isNew: false,
					isDirty: false,
					workflow_state: "草稿",
				}});
				env.openForm(saved);
				env.pressBack();
				assert.equal(env.dialogs.length, 0);
				assert.deepEqual(env.frappe.get_route(), ["List", "Style Piece Rate Approval"]);

				const edited = env.makeFrm("Style Piece Rate Approval", "SPRA-002", {{
					isNew: false,
					isDirty: false,
					workflow_state: "草稿",
				}});
				env.openForm(edited);
				env.dirtyForm(edited);
				env.pressBack();
				assert.equal(env.dialogs.length, 1);
				assert.match(env.dialogs[0].opts.title, /确认退出单价审批/);
				env.dialogs[0].opts.primary_action();
				env.saveForm(edited);
				env.pressBack();
				assert.equal(env.dialogs.length, 1);
				assert.deepEqual(env.frappe.get_route(), ["List", "Style Piece Rate Approval"]);
			}}

			// 7. Other DocTypes (e.g., Completion Order, Yarn Quality Inspection, Quality Meeting).
			for (const dt of ["Completion Order", "Yarn Quality Inspection", "Quality Meeting"]) {{
				const env = createEnv();
				env.resetToList(dt);
				const frm = env.makeFrm(dt, "DOC-001", {{ isNew: false, isDirty: false }});
				env.openForm(frm);
				env.dirtyForm(frm);
				env.pressBack();
				assert.equal(env.dialogs.length, 1);
				assert.match(env.dialogs[0].opts.title, /确认退出当前单据/);
				env.dialogs[0].opts.primary_action();
				env.saveForm(frm);
				env.pressBack();
				assert.equal(env.dialogs.length, 1);
				assert.deepEqual(env.frappe.get_route(), ["List", dt]);
			}}

			// 8. Live popstate re-check: clearing __unsaved directly without save/after_save still exits.
			{{
				const env = createEnv();
				const frm = env.makeFrm("Quality Inspection", "MAT-QA-2026-00005", {{ isNew: false, isDirty: false }});
				env.openForm(frm);
				env.dirtyForm(frm);
				frm.doc.__unsaved = 0;
				env.pressBack();
				assert.equal(env.dialogs.length, 0);
				assert.deepEqual(env.frappe.get_route(), ["List", "Quality Inspection"]);
			}}

			// 9. Saving a new Quality Inspection via replaceState (no re_route) preserves sentinel and exits directly.
			{{
				const env = createEnv();
				const frm = env.makeFrm("Quality Inspection", "new-quality-inspection-9", {{ isNew: true, isDirty: true }});
				env.openForm(frm);
				// Simulate Frappe replacing URL in place without pushing an extra history entry or re_route
				const realName = "MAT-QA-2026-00009";
				frm.docname = realName;
				frm.doc.name = realName;
				frm.doc.__islocal = 0;
				frm.doc.__unsaved = 0;
				env.frappe.currentRoute = ["Form", "Quality Inspection", realName];
				env.windowObj.history.replaceState(null, "", "");
				env.pressBack();
				assert.equal(env.dialogs.length, 0);
				assert.deepEqual(env.frappe.get_route(), ["List", "Quality Inspection"]);
			}}
			"""
		)

		proc = subprocess.run([node, "-e", script], capture_output=True, text=True, check=False)
		self.assertEqual(proc.returncode, 0, f"stdout:\n{proc.stdout}\nstderr:\n{proc.stderr}")

	def test_qi_sample_row_auto_aql_and_manual_checked_sample(self):
		data = json.loads((REPO_ROOT / "fixtures" / "customisations.json").read_text(encoding="utf-8"))
		cf = next(r for r in data["Custom Field"] if r.get("name") == "Quality Inspection-aql_sample_size")
		self.assertEqual(cf.get("read_only"), 1)
		self.assertEqual(cf.get("hidden"), 0)

		cs = next(r for r in data["Client Script"] if r.get("name") == "Knitwear QI sample size")
		script = cs["script"]
		for token in (
			"function qc_refresh_aql_sample(frm)",
			"function qc_backfill_aql_sample(frm)",
			'frm.set_value("aql_sample_size", n)',
			"qc-sample-row-css",
			"grid-template-columns: minmax(0, 1fr) minmax(0, 1fr)",
		):
			self.assertIn(token, script, token)
		self.assertNotIn('frm.set_value("sample_size", n)', script)
		self.assertNotIn("qc_sample_size_changed", script)

		ss = next(r for r in data["Server Script"] if r.get("name") == "Knitwear QC verdict")
		self.assertIn("if lot:\n    doc.aql_sample_size = SIZES[idx]", ss["script"])
		self.assertNotIn("doc.sample_size = SIZES[idx]", ss["script"])
		self.assertIn("n = int(doc.sample_size or doc.aql_sample_size or 0)", ss["script"])


if __name__ == "__main__":
	unittest.main()
