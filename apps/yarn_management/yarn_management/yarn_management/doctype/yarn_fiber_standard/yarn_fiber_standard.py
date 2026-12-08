from frappe.model.document import Document

from yarn_management.domain.standards import regain_to_moisture_content


class YarnFiberStandard(Document):
	def validate(self):
		self.standard_moisture_pct = regain_to_moisture_content(float(self.official_regain_pct or 0.0))
