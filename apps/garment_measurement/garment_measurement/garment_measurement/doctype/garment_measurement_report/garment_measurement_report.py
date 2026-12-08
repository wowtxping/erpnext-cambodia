import frappe
from frappe import _
from frappe.model.document import Document

from garment_measurement.chart_matrix import size_definition
from garment_measurement.masters import order_scope, production_order
from garment_measurement.rules import (
	MAX_SAMPLE_COUNT, measurement_value, sample_rows, tolerance_summary,
)

READING_FIELDS = ("sample_number", "point_name", "target_value", "actual_value")
FIXED_FIELDS = (
	"production_order", "style_no", "customer_scope", "size_chart",
	"size_code", "measurement_unit", "key_points_only", "sample_count", "measurement_batch", "batch_position",
)


class GarmentMeasurementReport(Document):
	def before_insert(self):
		order = production_order(self.production_order)
		self.customer_scope, self.style_no = order_scope(order)
		self.size_plan_snapshot = None
		if self.flags.aligned_plan:
			sizes = []
			for item in self.flags.aligned_plan:
				chart = size_definition(order, item["size_chart"], item["size_code"])
				points = self.snapshot_points(chart)
				if not points or (item["sample_count"] > 1 and not any(point["key"] for point in points)):
					frappe.throw(_("Size charts changed. Reopen the all-size plan to continue."))
				sizes.append({
					"size_code": chart["size_code"],
					"unit": chart["unit"],
					"sample_count": item["sample_count"],
					"points": points,
				})
			self.size_plan_snapshot = frappe.as_json(sizes)
			self.size_code = "齐码"
			units = {size["unit"] for size in sizes}
			self.measurement_unit = sizes[0]["unit"] if len(units) == 1 else "Mixed"
			self.point_snapshot = frappe.as_json(sizes[0]["points"])
		else:
			chart = size_definition(order, self.size_chart, self.flags.requested_size)
			self.size_code = chart["size_code"]
			self.measurement_unit = chart["unit"]
			self.point_snapshot = frappe.as_json(self.snapshot_points(chart))
		self.set("readings", [])

	def snapshot_points(self, chart):
		return [point for point in chart["points"] if point["key"] or not self.key_points_only]

	def aligned_sizes(self):
		return frappe.parse_json(self.size_plan_snapshot) or []

	def aligned_sample(self, sample_number, sizes=None):
		sizes = self.aligned_sizes() if sizes is None else sizes
		for position, size in enumerate(sizes, 1):
			if sample_number <= size["sample_count"]:
				return size, position, sample_number
			sample_number -= size["sample_count"]
		return None

	def points_for_inspection(self, sample_number=None):
		if sample_number is not None:
			sample = self.aligned_sample(sample_number)
			if sample:
				size, _, piece = sample
				return [point for point in size["points"] if point["key"]] if piece == 2 else size["points"]
		points = frappe.parse_json(self.point_snapshot) or []
		if self.measurement_batch and not self.size_plan_snapshot and self.sample_count > 1 and sample_number == 2:
			# Older per-size reports retain the plan in their original snapshot.
			key_points = [point for point in points if point.get("key")]
			return key_points or points
		return points

	def reading_scope(self, sample_number):
		sample = self.aligned_sample(sample_number)
		if not sample:
			return {}
		size = sample[0]
		return {"size_code": size["size_code"], "unit": size["unit"]}

	def reading_values(self):
		fields = READING_FIELDS + ("size_code", "unit") if self.size_plan_snapshot else READING_FIELDS
		return [{key: row.get(key) for key in fields} for row in self.readings]

	def validate(self):
		production_order(self.production_order)
		points = self.points_for_inspection()
		if not points:
			frappe.throw(_("No measurement points are available for the selected inspection mode."))
		if not 1 <= (self.sample_count or 0) <= MAX_SAMPLE_COUNT:
			frappe.throw(_("Enter a valid positive whole number for the sample count."))
		previous = self.get_doc_before_save()
		readings = self.reading_values()
		previous_readings = previous.reading_values() if previous else []
		if previous and (
			any(self.get(key) != previous.get(key) for key in FIXED_FIELDS)
			or points != previous.points_for_inspection()
			or self.aligned_sizes() != previous.aligned_sizes()
			or readings[:len(previous_readings)] != previous_readings
		):
			frappe.throw(_("Saved measurements and inspection standards cannot be changed."))

		completed = previous_readings[-1]["sample_number"] if previous_readings else 0
		added = readings[len(previous_readings):]
		if added:
			try:
				expected = sample_rows(
					self.points_for_inspection(completed + 1), completed + 1,
					[measurement_value(row["actual_value"]) for row in added],
					**self.reading_scope(completed + 1),
				)
				if added != expected:
					raise ValueError
			except ValueError:
				frappe.throw(_("Save one complete sample at a time in measurement order."))
		self.completed_samples = completed + bool(added)
		if self.completed_samples > self.sample_count:
			frappe.throw(_("The sample count has already been reached."))

		sizes = self.aligned_sizes()
		standards = [
			{**point, "size_code": size["size_code"]} for size in sizes for point in size["points"]
		] if sizes else points
		self.has_tolerance, marks, self.major_defects, self.defective_samples = tolerance_summary(standards, readings)
		for row, (deviation, excess) in zip(self.readings, marks):
			row.signed_deviation = deviation
			row.tolerance_excess = excess
		self.defect_rate = round(100 * self.defective_samples / self.completed_samples, 2) if self.completed_samples else 0

	def before_submit(self):
		if self.completed_samples != self.sample_count:
			frappe.throw(_("Complete all samples before submitting the report."))
