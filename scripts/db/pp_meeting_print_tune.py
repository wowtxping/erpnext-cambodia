import frappe

frappe.init(site="erp.example.com", sites_path=".")
frappe.connect()
frappe.set_user("Administrator")

pf = frappe.get_doc("Print Format", "QC 产前会记录（毛衫）")
h = pf.html

h = h.replace(".photos .ph { width:31.5%; border:1px solid #d5dce3; border-radius:4px; padding:4px; }",
              ".photos .ph { width:32%; box-sizing:border-box; border:1px solid #d5dce3; border-radius:4px; padding:4px; }")
h = h.replace(".photos .ph img { width:100%; height:auto; display:block; }",
              ".photos .ph img { width:100%; height:190px; object-fit:contain; display:block; background:#fafbfc; }")
h = h.replace(".minutes { border:1px solid #c9d2da; border-radius:4px; padding:10px 12px; min-height:150px; line-height:1.7;",
              ".minutes { border:1px solid #c9d2da; border-radius:4px; padding:8px 10px; min-height:110px; line-height:1.6; page-break-inside:avoid; break-inside:avoid;")
h = h.replace(".signs { display:flex; gap:16px; margin-top:16px; }",
              ".signs { display:flex; gap:16px; margin-top:12px; page-break-inside:avoid; break-inside:avoid; }")
h = h.replace("table.att { width:100%; border-collapse:collapse; }",
              "table.att { width:100%; border-collapse:collapse; page-break-inside:avoid; break-inside:avoid; }")
h = h.replace(".pp-head { text-align:center; border-bottom:2px solid #1f272e; padding-bottom:8px; margin-bottom:12px; }",
              ".pp-head { text-align:center; border-bottom:2px solid #1f272e; padding-bottom:6px; margin-bottom:9px; }")
h = h.replace("table.meta th, table.meta td { border:1px solid #c9d2da; padding:5px 7px; vertical-align:top; }",
              "table.meta th, table.meta td { border:1px solid #c9d2da; padding:4px 6px; vertical-align:top; }")
h = h.replace(".sec { font-size:12.5px; font-weight:700; margin:14px 0 6px;",
              ".sec { font-size:12.5px; font-weight:700; margin:10px 0 5px;")
h = h.replace("table.att td.sig { text-align:center; height:62px; }",
              "table.att td.sig { text-align:center; height:50px; }")
h = h.replace("table.att td.sig img { height:52px; width:auto; max-width:none; }",
              "table.att td.sig img { height:42px; width:auto; max-width:none; }")
h = h.replace(".signbox .img { height:92px; display:flex; align-items:center; }",
              ".signbox .img { height:78px; display:flex; align-items:center; }")
h = h.replace(".signbox .img img { height:88px; width:auto; max-width:none; }",
              ".signbox .img img { height:74px; width:auto; max-width:none; }")

pf.html = h
pf.save(ignore_permissions=True)
frappe.db.commit()
frappe.clear_cache()
print("css tightened:", "height:190px" in h, "| avoid:", "break-inside:avoid" in h)
frappe.destroy()
