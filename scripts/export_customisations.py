import json
import os

import frappe

SITE = os.environ.get("FRAPPE_SITE", "erp.example.com")

frappe.init(site=SITE, sites_path=".")
frappe.connect()
frappe.set_user("Administrator")

DTS = ["Quality Inspection", "QC Defect", "QC Defect Log", "Production Order", "QC Checklist Item",
       "QC Size Chart", "Color Size Detail", "QC Meeting Attendee", "QC Sample Photo", "QC Inspection Task"]

out = {}


def dump(doctype, filters, fields="*"):
    rows = frappe.get_all(doctype, filters=filters, fields=[f for f in ["name"] + ([] if fields == "*" else fields)], limit=0)
    names = [r.name for r in rows]
    docs = []
    for n in names:
        try:
            d = frappe.get_doc(doctype, n).as_dict(no_default_fields=True)
            d["name"] = n
            docs.append(d)
        except Exception:
            pass
    out[doctype] = sorted(docs, key=lambda d: d.get("name") or "")
    return len(docs)


out["__meta"] = {
    "site": SITE,
    "frappe": frappe.__version__,
    "erpnext": (__import__("erpnext").__version__ if True else ""),
    "exported_on": frappe.utils.now(),
}

dump("Custom Field", {"dt": ["in", DTS + ["Quality Inspection"]]} if False else {})
# Custom Field: keep only ours (custom fields have owner/set by us); take those without 'insert_after' from core? keep all custom ones
cfs = [d for d in out["Custom Field"] if d.get("dt") in DTS]
out["Custom Field"] = sorted(cfs, key=lambda d: (d.get("dt"), d.get("fieldname")))

dump("Property Setter", {"doc_type": ["in", DTS]})
dump("Client Script", {"dt": ["in", DTS]})
dump("Server Script", {})
dump("Print Format", {"doc_type": "Quality Inspection"})
dump("Report", {"ref_doctype": "Quality Inspection"})
dump("Workspace", {"name": ["in", ["Quality", "Home"]]})
dump("DocType", {"custom": 1, "module": "Quality Management"})
dump("QC Defect", {})
dump("Translation", {"language": "zh"})
dump("Role", {"name": ["like", "QC%"]})
out["Website Settings"] = [frappe.get_doc("Website Settings").as_dict(no_default_fields=True)]
dump("Custom DocPerm", {"role": ["in", ["GM Viewer", "General Manager", "QC Inspector"]]})

# trim noisy fields
for dt, docs in out.items():
    if dt.startswith("__"):
        continue
    for d in docs:
        for k in ("creation", "modified", "owner", "modified_by", "idx", "docstatus", "_user_tags",
                  "_comments", "_assign", "_liked_by"):
            d.pop(k, None)

body = json.dumps(out, ensure_ascii=False, indent=1, sort_keys=True)
open("/tmp/customisations.json", "w", encoding="utf-8").write(body)

summary = {k: (len(v) if isinstance(v, list) else v) for k, v in out.items()}
print(json.dumps(summary, ensure_ascii=False))
print("bytes:", len(body))
frappe.destroy()
