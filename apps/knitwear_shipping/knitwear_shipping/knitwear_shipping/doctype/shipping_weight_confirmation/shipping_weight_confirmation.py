import frappe
from frappe.model.document import Document


class ShippingWeightConfirmation(Document):
    def validate(self):
        if int(self.docstatus or 0) == 1:
            self.before_submit()
        # No privileged review workflow exists yet; never trust client markers.
        for field in ("reviewed_by", "reviewed_on", "review_status"):
            if getattr(self, field, None) not in (None, ""):
                frappe.throw("Draft review markers must be empty until a privileged review workflow is implemented.")
        if self.company and self.company != "EXAMPLE KNITWEAR CO., LTD.":
            frappe.throw("Only the approved company is allowed on shipping drafts.")

    def before_submit(self):
        frappe.throw("Submission is disabled until the shipping domain backend is connected and validated.")

    def on_submit(self):
        self.before_submit()
