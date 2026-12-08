from decimal import Decimal, InvalidOperation
from hashlib import sha256
import json
from math import exp

ALL_SIZE_SAMPLE_COUNT = 12
MAX_SAMPLE_COUNT = 2_147_483_647  # Frappe Int uses a signed 32-bit column.
REPORT = "Garment Measurement Report"
CHART = "Garment Size Chart"
BREAKDOWN = "Production Size Breakdown"
SIZE_RUN = "Accessory Size Run"


def chart_name(customer, style, size):
	scope = [str(value or "").strip().casefold() for value in (customer, style, size)]
	return "GSC-" + sha256(json.dumps(scope).encode()).hexdigest()[:32]


def chart_matrix_name(customer, style):
	return "GSM-" + chart_name(customer, style, "")[4:]


def measurement_value(value):
	try:
		number = Decimal(str(value).strip().replace(",", "."))
		if not number.is_finite() or not 0 <= number < 1_000_000:
			raise ValueError
		if number != number.quantize(Decimal("0.0001")):
			raise ValueError
	except (InvalidOperation, ValueError):
		raise ValueError("Enter a non-negative measurement with up to four decimal places.") from None
	return float(number)


PO_HEADERS = ("po", "po号", "po no", "po no.", "po#", "po number", "订单号", "客户po")
COLOR_HEADERS = ("颜色", "color", "colour", "颜色/color", "color/颜色", "色")
TOTAL_HEADERS = ("合计", "小计", "总计", "total", "sum", "subtotal", "总计 total", "合计 total", "数量合计")


def _label(value):
	return " ".join(str(value or "").replace("\u3000", " ").split())


def _is_header(value, names):
	label = _label(value).casefold().rstrip(":：")
	if names is COLOR_HEADERS:
		return label in names or label.startswith(("颜色", "color", "colour"))
	if names is PO_HEADERS:
		return label in names or label.startswith(("po号", "po no", "po#", "po "))
	return label in names


def _is_total(value):
	label = _label(value).casefold()
	return bool(label) and (label in TOTAL_HEADERS or label.startswith(("总计", "合计")) or label.endswith("total"))


def size_label(value):
	"""Excel turns size 6 into 6.0; keep the label people typed."""
	label = _label(value)
	if label.endswith(".0") and label[:-2].isdigit():
		label = label[:-2]
	return label


def breakdown_quantity(value):
	if value is None:
		return 0
	if isinstance(value, bool):
		raise ValueError
	if isinstance(value, (int, float)):
		number = value
	else:
		text = _label(value).replace(",", "").replace("，", "")
		if not text or text in ("-", "—"):
			return 0
		number = float(text)
	if number != int(number) or number < 0:
		raise ValueError
	return int(number)


def breakdown_key(po_no, color, size):
	return (po_no or "").strip().casefold(), (color or "").strip().casefold(), (size or "").strip().casefold()


def breakdown_total(rows, allowed_sizes, order_quantity=None):
	"""Validate (po_no, color, size, customer_qty, production_qty) rows.

	customer_qty is the customer's order; production_qty is what the factory
	actually makes (customer quantity plus extra for seconds). Either may be
	zero, not both. Returns (customer total, production total). A total that
	differs from the order quantity is allowed; callers warn.
	"""
	seen = set()
	total = production_total = 0
	allowed = {size.casefold() for size in allowed_sizes} if allowed_sizes else None
	for po_no, color, size, quantity, production in rows:
		if not color or not size:
			raise ValueError("Enter a color and a size on every row.")
		if allowed is not None and size.casefold() not in allowed:
			raise ValueError("Size {0} is not in the selected size run.", size)
		key = breakdown_key(po_no, color, size)
		if key in seen:
			raise ValueError("Enter each PO, color and size combination once.")
		quantity, production = quantity or 0, production or 0
		if quantity < 0 or production < 0 or not (quantity or production):
			raise ValueError("Enter a positive quantity for each color and size.")
		seen.add(key)
		total += quantity
		production_total += production
	return total, production_total


def merge_production(old_rows, new_rows):
	"""Re-importing customer quantities keeps hand-adjusted production quantities.

	A cell whose production quantity still equals its old customer quantity
	follows the new customer quantity; an adjusted cell keeps its number.
	"""
	old = {breakdown_key(*row[:3]): row for row in old_rows}
	merged = []
	for po_no, color, size, quantity in new_rows:
		previous = old.get(breakdown_key(po_no, color, size))
		production = quantity
		if previous is not None and (previous[4] or 0) != (previous[3] or 0):
			production = previous[4] or 0
		merged.append((po_no, color, size, quantity, production))
	return merged


def lines_to_rows(lines, sizes):
	"""Turn editor lines {po_no, color_name, quantities{}, production{}} into rows."""
	rows = []
	for index, line in enumerate(lines or [], start=1):
		po_no = _label(line.get("po_no"))
		color = _label(line.get("color_name"))
		quantities = line.get("quantities") or {}
		production = line.get("production") or {}
		cells = []
		for size in sizes:
			try:
				quantity = breakdown_quantity(quantities.get(size))
				made = production.get(size)
				made = quantity if made is None or made == "" else breakdown_quantity(made)
			except (TypeError, ValueError):
				raise ValueError("Row {0}, size {1}: enter a whole number.", index, size) from None
			if quantity or made:
				cells.append((size, quantity, made))
		if not cells and not color and not po_no:
			continue
		if not color:
			raise ValueError("Row {0}: enter a color.", index)
		rows.extend((po_no, color, size, quantity, made) for size, quantity, made in cells)
	return rows


def split_pasted_text(text):
	lines = [line for line in str(text or "").replace("\r\n", "\n").replace("\r", "\n").split("\n")]
	if any("\t" in line for line in lines):
		return [line.split("\t") for line in lines]
	import csv
	return list(csv.reader(lines))


def parse_breakdown_table(table):
	"""Read an Excel-shaped grid: PO号 | 颜色 | size... | 合计, with an optional 总计 row.

	Returns sizes in column order, rows of (po_no, color, size, quantity) and
	warnings about the sheet's own totals as (template, *args) tuples.
	Errors are ValueError(template, *args) so callers can translate them.
	"""
	table = [list(row) for row in table or []]
	header_index = next(
		(index for index, row in enumerate(table) if any(_is_header(cell, COLOR_HEADERS) for cell in row)),
		None,
	)
	if header_index is None:
		raise ValueError("Copy the header row too: it needs a 颜色/Color column and size columns.")
	header = table[header_index]
	po_col = next((i for i, cell in enumerate(header) if _is_header(cell, PO_HEADERS)), None)
	color_col = next(i for i, cell in enumerate(header) if _is_header(cell, COLOR_HEADERS))
	total_col = None
	size_cols = []
	for index, cell in enumerate(header):
		if index in (po_col, color_col) or not _label(cell):
			continue
		if _is_total(cell):
			total_col = index if total_col is None else total_col
			continue
		if index < max(color_col, po_col if po_col is not None else -1):
			continue
		size_cols.append((index, size_label(cell)))
	sizes = [size for _, size in size_cols]
	if not sizes:
		raise ValueError("No size columns were found after the 颜色/Color column.")
	if len({size.casefold() for size in sizes}) != len(sizes):
		raise ValueError("A size column appears twice in the header.")

	def cell(row, index):
		return row[index] if index is not None and index < len(row) else None

	rows = []
	warnings = []
	seen = {}
	sheet_total = None
	last_po = last_color = ""
	for line_no, row in enumerate(table[header_index + 1:], start=header_index + 2):
		if not any(_label(value) for value in row):
			continue
		po_no, color = _label(cell(row, po_col)), _label(cell(row, color_col))
		leading = [_label(value) for value in row[:max(color_col, po_col or 0) + 1]]
		if any(_is_total(value) for value in leading):
			sheet_total = row
			continue
		quantities = []
		for index, size in size_cols:
			try:
				quantity = breakdown_quantity(cell(row, index))
			except (TypeError, ValueError):
				raise ValueError("Row {0}, size {1}: enter a whole number.", line_no, size) from None
			if quantity:
				quantities.append((size, quantity))
		if not quantities:
			continue
		# Merged cells in Excel paste as blanks under the first row.
		po_no = po_no or (last_po if po_col is not None else "")
		color = color or last_color
		if not color:
			raise ValueError("Row {0}: enter a color.", line_no)
		last_po, last_color = po_no, color
		row_total = sum(quantity for _, quantity in quantities)
		if total_col is not None and _label(cell(row, total_col)):
			try:
				stated = breakdown_quantity(cell(row, total_col))
			except (TypeError, ValueError):
				stated = None
			if stated is not None and stated != row_total:
				warnings.append(("Row {0} ({1} {2}): sheet total {3}, sizes add up to {4}.",
					line_no, po_no, color, stated, row_total))
		for size, quantity in quantities:
			key = breakdown_key(po_no, color, size)
			if key in seen:
				raise ValueError("Row {0}: {1} {2} size {3} appears twice.", line_no, po_no, color, size)
			seen[key] = True
			rows.append((po_no, color, size, quantity))
	if not rows:
		raise ValueError("No quantities were found under the header row.")
	if sheet_total is not None:
		for index, size in size_cols + ([(total_col, None)] if total_col is not None else []):
			try:
				stated = breakdown_quantity(cell(sheet_total, index))
			except (TypeError, ValueError):
				continue
			if not _label(cell(sheet_total, index)):
				continue
			actual = sum(q for _, _, s, q in rows if size is None or s == size)
			if stated != actual:
				warnings.append(("TOTAL row, {0}: sheet says {1}, rows add up to {2}.",
					size or "grand total", stated, actual))
	return {"sizes": sizes, "rows": rows, "warnings": warnings}


def ordered_sizes(rows, size_order=(), run_sizes=()):
	"""Columns: every size of the selected run, then other sizes in saved/entry order."""
	order = []
	seen = set()
	for size in list(run_sizes or []) + list(size_order or []) + [row[2] for row in rows]:
		key = (size or "").casefold()
		if key and key not in seen:
			seen.add(key)
			order.append(size)
	if run_sizes:
		return order[:len(run_sizes)] + [s for s in order[len(run_sizes):] if s.casefold() in {r[2].casefold() for r in rows}]
	used = {row[2].casefold() for row in rows}
	return [size for size in order if size.casefold() in used]


def breakdown_matrix(rows, sizes):
	"""Group (po_no, color, size, customer_qty[, production_qty]) rows into lines with totals."""
	lines = {}
	for row in rows:
		po_no, color, size, quantity = row[:4]
		production = row[4] if len(row) > 4 else quantity
		key = breakdown_key(po_no, color, "")[:2]
		line = lines.setdefault(key, {
			"po_no": po_no or "", "color_name": color, "quantities": {}, "production": {},
			"total": 0, "production_total": 0,
		})
		line["quantities"][size] = line["quantities"].get(size, 0) + (quantity or 0)
		line["production"][size] = line["production"].get(size, 0) + (production or 0)
		line["total"] += quantity or 0
		line["production_total"] += production or 0
	lines = list(lines.values())
	return {
		"sizes": list(sizes),
		"lines": lines,
		"size_totals": {size: sum(line["quantities"].get(size, 0) for line in lines) for size in sizes},
		"production_size_totals": {size: sum(line["production"].get(size, 0) for line in lines) for size in sizes},
		"total": sum(line["total"] for line in lines),
		"production_total": sum(line["production_total"] for line in lines),
	}


def size_run_match(parsed_sizes, runs):
	"""Pick the run whose sizes cover the pasted header: exact set first, then smallest superset."""
	wanted = {size.casefold() for size in parsed_sizes}
	best = None
	for name, sizes in runs:
		have = {size.casefold() for size in sizes}
		if not wanted <= have:
			continue
		score = (have != wanted, len(have))
		if best is None or score < best[0]:
			best = (score, name)
	return best[1] if best else None


def normal_sample_counts(size_count):
	if not 1 <= size_count <= ALL_SIZE_SAMPLE_COUNT:
		raise ValueError("A 12-piece plan can cover between 1 and 12 sizes.")
	center = (size_count - 1) / 2
	spread = size_count / 4
	distances = [abs(index - center) for index in range(size_count)]
	weights = [exp(-0.5 * (distance / spread) ** 2) for distance in distances]
	total_weight = sum(weights)
	quotas = [weight * ALL_SIZE_SAMPLE_COUNT / total_weight for weight in weights]
	counts = [1] * size_count
	for _ in range(ALL_SIZE_SAMPLE_COUNT - size_count):
		index = max(range(size_count), key=lambda i: (quotas[i] - counts[i], -distances[i], -i))
		counts[index] += 1
	return counts


def sample_rows(points, sample_number, values, *, size_code=None, unit=None):
	if not isinstance(values, list) or len(values) != len(points):
		raise ValueError("Enter every measurement for the sample.")
	scope = {"size_code": size_code, "unit": unit} if size_code is not None else {}
	return [
		{
			**scope,
			"sample_number": sample_number,
			"point_name": point["name"],
			"target_value": point["target"],
			"actual_value": measurement_value(value),
		}
		for point, value in zip(points, values)
	]


def append_sample(points, sample_count, readings, sample_number, values, *, size_code=None, unit=None):
	completed = readings[-1]["sample_number"] if readings else 0
	rows = sample_rows(points, sample_number, values, size_code=size_code, unit=unit)
	if 1 <= sample_number <= completed:
		if [row for row in readings if row["sample_number"] == sample_number] == rows:
			return []
	if sample_number != completed + 1 or sample_number > sample_count:
		raise ValueError("The report has changed. Reopen the draft to continue.")
	return rows

def tolerance_limits(minus, plus):
	minus, plus = (str(value).strip() if value is not None else "" for value in (minus, plus))
	if not minus and not plus:
		return None
	if not minus or not plus:
		raise ValueError("Enter both lower and upper tolerances, or leave both blank.")
	return measurement_value(minus), measurement_value(plus)


def tolerance_summary(points, readings):
	standards = {
		(point.get("size_code"), point["name"]): (Decimal(str(point["target"])), *(Decimal(str(value)) for value in point["tolerance"]))
		for point in points if point.get("tolerance") is not None
	}
	marks = []
	defective_samples = set()
	major_defects = 0
	for reading in readings:
		standard = standards.get((reading.get("size_code"), reading["point_name"]))
		deviation_label = excess_label = ""
		if standard is not None:
			target, minus, plus = standard
			deviation = Decimal(str(reading["actual_value"])) - target
			if deviation < -minus or deviation > plus:
				excess = deviation + minus if deviation < 0 else deviation - plus
				deviation_label = format(deviation, "+.4f").rstrip("0").rstrip(".")
				excess_label = format(excess, "+.4f").rstrip("0").rstrip(".")
				defective_samples.add(reading["sample_number"])
				major_defects += 1
		marks.append((deviation_label, excess_label))
	return bool(standards), marks, major_defects, len(defective_samples)


def order_quantity(manual, entered, breakdown_total, has_breakdown):
	"""Production order 总数量 and 备用件数.

	Manual: the typed quantity stays and anything above the customer breakdown
	total is spare (negative means the typed quantity is short). Not manual:
	the quantity follows the customer breakdown total. Without a breakdown the
	typed quantity always stays.
	"""
	entered = int(entered or 0)
	if not has_breakdown:
		return entered, 0
	if manual:
		return entered, entered - int(breakdown_total or 0)
	return int(breakdown_total or 0), 0
