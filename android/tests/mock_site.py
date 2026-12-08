"""Local-only Android smoke-test site. It uses synthetic data and no ERP backend."""

from argparse import ArgumentParser
from html import escape
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlencode, urlsplit


PDF_PATH = "/api/method/frappe.utils.print_format.download_pdf"
GENERATOR_PATH = "/api/method/frappe.utils.print_format_generator.download_pdf"
PREVIEW_PATH = "/desk/print/quality-inspection/QA-lab-001"
PRINT_OPTIONS = {
    "doctype": "Quality Inspection",
    "name": "QA-lab-001",
    "format": "Lab QC + signatures",
    "_lang": "km",
    "no_letterhead": "1",
    "settings": '{"compact":true}',
}

PREVIEW_HTML = (
    '<!doctype html><html style="zoom: 0.8"><head><meta charset="utf-8">'
    '<style>@media print {.next-page {break-before: page}}</style></head><body>'
    '<main class="print-format"><h1>Snapshot quality report QA-lab-001</h1>'
    '<p>Inspection: Passed</p><!--' + "x" * 150_000 +
    '--><p class="next-page">Snapshot report second page</p>'
    '</main></body></html>'
)


def qc_report_pdf():
    stream = b"BT /F1 20 Tf 32 360 Td (Synthetic QC report QA-lab-001) Tj ET"
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 460 400] /Contents 4 0 R "
        b"/Resources << /Font << /F1 5 0 R >> >> >>",
        f"<< /Length {len(stream)} >>\nstream\n".encode() + stream + b"\nendstream",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    pdf = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for index, obj in enumerate(objects, 1):
        offsets.append(len(pdf))
        pdf.extend(f"{index} 0 obj\n".encode() + obj + b"\nendobj\n")
    xref = len(pdf)
    pdf.extend(f"xref\n0 {len(offsets)}\n0000000000 65535 f \n".encode())
    for offset in offsets[1:]:
        pdf.extend(f"{offset:010d} 00000 n \n".encode())
    pdf.extend(f"trailer\n<< /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode())
    return bytes(pdf)


class MockERP(BaseHTTPRequestHandler):
    def do_GET(self):
        path = urlsplit(self.path).path
        signed_in = "sid=android-lab" in self.headers.get("Cookie", "").split("; ")
        if path == "/desk":
            if not signed_in:
                self.redirect("/login")
                return
            self.page(
                "Lab workbench",
                f'<p>Lab server {self.server.server_port}</p>'
                '<p><a href="/desk/inspection">Open inspection</a></p>'
                '<p><a href="/lab-attachment.txt">Save attachment</a></p>'
                '<p><a href="https://example.org">External website</a></p>'
                '<p><a href="/login?logout=1">Sign out</a></p>',
            )
        elif path == "/desk/inspection" and signed_in:
            self.page(
                "Lab inspection",
                f'<p><a href="{PREVIEW_PATH}">Open print preview</a></p>'
                '<label>Inspection note <input aria-label="Inspection note"></label>'
                '<p><label>Select attachment <input type="file" aria-label="Select attachment" '
                'onchange="document.getElementById(\'upload\').textContent=this.files[0]?.name"></label></p>'
                '<p id="upload" aria-live="polite"></p>'
                '<p><button onclick="navigator.mediaDevices.getUserMedia({video:true}).then(s=>{'
                's.getTracks().forEach(t=>t.stop());this.textContent=\'Camera ready\''
                '}).catch(()=>{this.textContent=\'Camera unavailable\'})">Open camera</button></p>',
            )
        elif path == PREVIEW_PATH and signed_in:
            options = urlencode(PRINT_OPTIONS)
            legacy = escape("/printview?" + options + "&trigger_print=1", quote=True)
            inline_pdf = escape(PDF_PATH + "?" + options, quote=True)
            self.page(
                "Lab QC print preview",
                '<p><button onclick="report.render_page(\'/printview?\', true)">Print report</button></p>'
                '<p><button onclick="report.print_pdf()">Print pre-generated PDF</button></p>'
                '<p><button onclick="report.render_pdf()">Download report PDF</button></p>'
                f'<p><a href="{legacy}" target="_blank">Legacy print link</a></p>'
                f'<p><a href="{inline_pdf}" target="_blank">Direct PDF link</a></p>'
                f'<div class="preview-beta-wrapper"><iframe height="240" width="600" srcdoc="{escape(PREVIEW_HTML, quote=True)}"></iframe></div>'
                "<script>window.frappe = {ui: {form: {PrintView: class {"
                f"get_pdf_url() {{return '{GENERATOR_PATH}?{options}';}}"
                f"get_page_url(method, print) {{return method + '{options}' + (print ? '&trigger_print=1' : '');}}"
                f"render_page() {{window.open('/printview?{options}&trigger_print=1');}}"
                "print_pdf() {document.title = 'Browser PDF frame';}"
                "render_pdf() {window.open(this.get_pdf_url());}"
                "}}}}; const report = new frappe.ui.form.PrintView();</script>",
            )
        elif path in (PDF_PATH, GENERATOR_PATH) and signed_in:
            if self.server.disable_pdf_api:
                self.respond(HTTPStatus.SERVICE_UNAVAILABLE, b"PDF generator unavailable", "text/plain")
                return
            if parse_qs(urlsplit(self.path).query) != {key: [value] for key, value in PRINT_OPTIONS.items()}:
                self.respond(HTTPStatus.BAD_REQUEST, b"Missing print options", "text/plain")
                return
            self.respond(
                HTTPStatus.OK, qc_report_pdf(), "application/pdf",
                {"Content-Disposition": 'inline; filename="QA-lab-001.pdf"'},
            )
        elif path == "/printview" and signed_in:
            if self.server.disable_printview:
                self.respond(HTTPStatus.FORBIDDEN, b"Standalone print view unavailable", "text/plain")
                return
            options = parse_qs(urlsplit(self.path).query)
            trigger_print = options.pop("trigger_print", None)
            if options != {key: [value] for key, value in PRINT_OPTIONS.items()}:
                self.respond(HTTPStatus.BAD_REQUEST, b"Missing print options", "text/plain")
                return
            self.page(
                "Lab printed quality report",
                "<p>Synthetic QC report QA-lab-001</p><p>Inspection: Passed</p>"
                + ("<script>window.print();</script>" if trigger_print else ""),
            )
        elif path == "/login":
            expire = "sid=; Path=/; Max-Age=0" if urlsplit(self.path).query == "logout=1" else None
            self.page(
                "Lab sign in",
                f'<p>Lab server {self.server.server_port}</p>'
                '<form action="/login" method="post"><button>Sign in to lab</button></form>',
                expire,
            )
        elif path == "/lab-attachment.txt" and signed_in:
            self.respond(
                HTTPStatus.OK, b"synthetic attachment\n", "text/plain",
                {"Content-Disposition": 'attachment; filename="lab-attachment.txt"'},
            )
        else:
            self.respond(HTTPStatus.NOT_FOUND, b"Not found", "text/plain")

    def do_POST(self):
        if self.path == "/login":
            self.redirect("/desk", "sid=android-lab; Path=/; Max-Age=3600; HttpOnly; SameSite=Lax")
        else:
            self.respond(HTTPStatus.METHOD_NOT_ALLOWED, b"", "text/plain")

    def redirect(self, location, cookie=None):
        headers = {"Location": location}
        if cookie:
            headers["Set-Cookie"] = cookie
        self.respond(HTTPStatus.SEE_OTHER, b"", "text/plain", headers)

    def page(self, title, body, cookie=None):
        html = (
            '<!doctype html><html lang="en"><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width, initial-scale=1">'
            f'<title>{title}</title><body><h1>{title}</h1>{body}</body></html>'
        )
        self.respond(HTTPStatus.OK, html.encode(), "text/html; charset=utf-8",
                     {"Set-Cookie": cookie} if cookie else {})

    def respond(self, status, body, content_type, headers=None):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        for key, value in (headers or {}).items():
            self.send_header(key, value)
        self.end_headers()
        self.wfile.write(body)


if __name__ == "__main__":
    parser = ArgumentParser()
    parser.add_argument("--port", type=int, default=18765)
    parser.add_argument("--disable-pdf-api", action="store_true")
    parser.add_argument("--disable-printview", action="store_true")
    options = parser.parse_args()
    with ThreadingHTTPServer(("127.0.0.1", options.port), MockERP) as server:
        server.disable_pdf_api = options.disable_pdf_api
        server.disable_printview = options.disable_printview
        print(f"Android test fixture listening on 127.0.0.1:{server.server_port}", flush=True)
        server.serve_forever()
