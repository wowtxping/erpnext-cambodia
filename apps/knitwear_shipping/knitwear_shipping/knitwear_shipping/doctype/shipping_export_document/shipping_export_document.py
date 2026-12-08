from frappe.model.document import Document
import frappe


class ShippingExportDocument(Document):
    def validate(self):
        if int(self.docstatus or 0) == 1:
            self._block_submission()
        # No privileged review workflow exists yet; never trust client markers.
        for field in ("reviewed_by", "reviewed_on", "review_status"):
            if getattr(self, field, None) not in (None, ""):
                frappe.throw("Draft review markers must be empty until a privileged review workflow is implemented.")
        if self.company and self.company != "EXAMPLE KNITWEAR CO., LTD.":
            frappe.throw("Only the approved company is allowed on shipping drafts.")

    def before_submit(self):
        self._block_submission()

    def _block_submission(self):
        frappe.throw("Submission is disabled until the shipping domain backend is connected and validated. Drafts may be saved.")
