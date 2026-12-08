"""Turn the old public signatures and photos of our business documents into private files.

Since v1.3.78 every new signature/photo is uploaded as a private file. This patch moves the
older ones too: for every /files/… URL that a business document refers to (parent fields,
child-table rows, JSON/text fields), it

1. copies the file into private/files (a new name when a different file already uses it),
2. marks every File record of that URL private, points it at the new URL and attaches it to
   the document that refers to it when it is not attached yet,
3. rewrites the URL in every document field that refers to it (without touching `modified`),
4. commits, then deletes the public copy.

A URL is left public when one of its File records is attached to a document outside these
business doctypes (letter heads, website images, items …), or when the file is missing on disk.
Running it again only finds what is still public, so it is safe to repeat.
"""

import hashlib
import os
import re
import shutil
from urllib.parse import unquote

import frappe
from frappe.utils import get_files_path

URL_FIELDTYPES = ("Attach", "Attach Image", "Data", "Small Text", "Text", "Long Text", "Code", "JSON")
# /files/… that is not part of /private/files/…; stops at the characters that end a URL in JSON/HTML
PUBLIC_URL_RE = re.compile(r"(?<!/private)/files/[^\s\"'<>,\]\)?#]+")
END = r"(?=$|[\s\"'<>,\]\)?#])"
# apps whose own doctypes are business documents even without the attach hook
EXTRA_APPS = ("transit_warehouse",)
BATCH = 50


def execute():
	parents = target_doctypes()
	if not parents:
		return
	refs = collect_refs(parents)
	moved = skipped = 0
	for i, url in enumerate(sorted(refs)):
		if make_private(url, refs[url], parents):
			moved += 1
		else:
			skipped += 1
		if (i + 1) % BATCH == 0:
			frappe.db.commit()
	frappe.db.commit()
	print(f"make_old_files_private: {moved} files made private, {skipped} left public")


def target_doctypes():
	"""Parent doctypes whose files must be private: the ones that attach their private files on save."""
	doctypes = set()
	for doctype, events in (frappe.get_hooks("doc_events") or {}).items():
		if doctype == "*" or not isinstance(events, dict):
			continue
		handlers = events.get("on_update") or []
		if isinstance(handlers, str):
			handlers = [handlers]
		if any(h.endswith(".attach_private_files") for h in handlers):
			doctypes.add(doctype)
	installed = frappe.get_installed_apps()
	for app in EXTRA_APPS:
		if app not in installed:
			continue
		modules = frappe.get_module_list(app)
		doctypes.update(
			frappe.get_all(
				"DocType",
				filters={"module": ["in", modules], "istable": 0, "issingle": 0, "is_virtual": 0},
				pluck="name",
			)
		)
	return {dt for dt in doctypes if frappe.db.exists("DocType", dt) and frappe.db.table_exists(dt)}


def public_urls(value):
	if not isinstance(value, str) or "/files/" not in value:
		return []
	text = value.strip()
	if text.startswith("/files/") and not any(c in text for c in "\"'\n<>[]"):
		return [text.split("?", 1)[0]]  # a plain Attach value (the file name may contain spaces)
	return [url.rstrip(".") for url in PUBLIC_URL_RE.findall(value)]  # a sentence's full stop


def collect_refs(parents):
	"""{url: [(doctype, name, fieldname, parent_doctype, parent_name, parent_field)]}"""
	refs = {}
	tables = []
	for parent in parents:
		meta = frappe.get_meta(parent)
		tables.append((parent, meta, False))
		for df in meta.get_table_fields():
			if frappe.db.table_exists(df.options):
				tables.append((df.options, frappe.get_meta(df.options), True))
	seen = set()
	for doctype, meta, is_child in tables:
		for df in meta.fields:
			if df.fieldtype not in URL_FIELDTYPES or not frappe.db.has_column(doctype, df.fieldname):
				continue
			if (doctype, df.fieldname) in seen:
				continue
			seen.add((doctype, df.fieldname))
			cols = "name, `{0}` as value".format(df.fieldname)
			if is_child:
				cols += ", parenttype, parent"
			rows = frappe.db.sql(
				"select {0} from `tab{1}` where `{2}` like %s".format(cols, doctype, df.fieldname),
				("%/files/%",),
				as_dict=True,
			)
			for row in rows:
				for url in public_urls(row.value):
					if is_child:
						if row.parenttype not in parents:
							continue
						owner = (row.parenttype, row.parent, None)
					else:
						owner = (doctype, row.name, df.fieldname)
					refs.setdefault(url, []).append((doctype, row.name, df.fieldname, *owner))
	return refs


def _same_file(a, b):
	if os.path.getsize(a) != os.path.getsize(b):
		return False
	with open(a, "rb") as fa, open(b, "rb") as fb:
		return fa.read() == fb.read()


def _private_name(src, file_name):
	"""A private file name for src: the same name, unless a different file already has it."""
	stem, ext = os.path.splitext(file_name)
	candidate = file_name
	n = 0
	while True:
		dest = get_files_path(candidate, is_private=1)
		if not os.path.exists(dest) or _same_file(src, dest):
			return candidate, dest
		# derived from the content, so a re-run after a crash reuses the same copy
		with open(src, "rb") as fh:
			digest = hashlib.sha1(fh.read() + str(n).encode()).hexdigest()[:8]
		candidate = f"{stem}-{digest}{ext}"
		n += 1


def _disk_path(url):
	name = url[len("/files/") :]
	for candidate in (name, unquote(name)):
		path = get_files_path(candidate)
		if candidate and "/" not in candidate and os.path.isfile(path):
			return candidate, path
	return None, None


def _move_copy(url):
	"""Copy a public file into private/files; returns (new_url, public_path) or (None, None)."""
	if not url or not url.startswith("/files/"):
		return None, None
	name, src = _disk_path(url)
	if not src:
		return None, None
	private_name, dest = _private_name(src, name)
	if not os.path.exists(dest):
		shutil.copy2(src, dest)
	return "/private/files/" + private_name, src


def make_private(url, url_refs, parents):
	files = frappe.get_all(
		"File",
		filters={"file_url": url},
		fields=["name", "attached_to_doctype", "attached_to_name", "thumbnail_url"],
	)
	if any(f.attached_to_doctype and f.attached_to_doctype not in parents for f in files):
		return False  # also used by something else (letter head, website, item image …)
	new_url, src = _move_copy(url)
	if not new_url:
		return False

	# attach to the document whose Attach field holds exactly this URL, else the first one
	# (attached_to_field only for real Attach fields: Frappe clears that field when the file is deleted)
	attach_types = ("Attach", "Attach Image")
	best = url_refs[0]
	for ref in url_refs:
		if ref[5] and frappe.get_meta(ref[3]).get_field(ref[5]).fieldtype in attach_types:
			best = ref
			break
	owner_dt, owner_name, owner_field = best[3:]
	if owner_field and frappe.get_meta(owner_dt).get_field(owner_field).fieldtype not in attach_types:
		owner_field = None
	old_thumbs = []
	for f in files:
		values = {"is_private": 1, "file_url": new_url}
		if not f.attached_to_name:
			values.update(
				attached_to_doctype=owner_dt, attached_to_name=owner_name, attached_to_field=owner_field
			)
		if f.thumbnail_url and f.thumbnail_url.startswith("/files/"):
			thumb_url, thumb_src = _move_copy(f.thumbnail_url)
			values["thumbnail_url"] = thumb_url  # None when the thumbnail is gone; Frappe can rebuild it
			if thumb_src:
				old_thumbs.append((f.thumbnail_url, thumb_src))
		frappe.db.set_value("File", f.name, values, update_modified=False)
	if not files:
		# no File record yet (very old uploads): add one without re-saving the file
		file_doc = frappe.get_doc(
			{
				"doctype": "File",
				"file_name": new_url.rsplit("/", 1)[-1],
				"file_url": new_url,
				"is_private": 1,
				"folder": "Home",
				"file_size": os.path.getsize(src),
				"attached_to_doctype": owner_dt,
				"attached_to_name": owner_name,
				"attached_to_field": owner_field,
			}
		)
		file_doc.name = frappe.generate_hash(length=10)
		file_doc.owner = file_doc.modified_by = "Administrator"
		file_doc.creation = file_doc.modified = frappe.utils.now()
		file_doc.db_insert()

	pattern = re.compile(r"(?<!/private)" + re.escape(url) + END)
	done = set()
	for doctype, name, fieldname, *_owner in url_refs:
		if (doctype, name, fieldname) in done:
			continue
		done.add((doctype, name, fieldname))
		value = frappe.db.get_value(doctype, name, fieldname)
		if not isinstance(value, str):
			continue
		new_value = new_url if value.strip() == url else pattern.sub(new_url, value)
		if new_value != value:
			frappe.db.set_value(doctype, name, fieldname, new_value, update_modified=False)
	frappe.db.commit()

	# the DB now points at the private copy; drop the public one unless a File still uses it
	for old_url, path in [(url, src), *old_thumbs]:
		if not frappe.db.exists("File", {"file_url": old_url}) and os.path.exists(path):
			os.remove(path)
	return True
