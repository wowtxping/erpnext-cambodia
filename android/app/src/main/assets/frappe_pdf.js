(() => {
    if (window.top !== window || window.__knitwearBrandPrintInstalled) return;
    window.__knitwearBrandPrintInstalled = true;

    if (location.pathname === "/printview") {
        window.print = () => {
            const report = new URL(location.href);
            if (!report.searchParams.get("doctype") || !report.searchParams.get("name")) return;
            report.searchParams.set("trigger_print", "1");
            location.assign(report.href);
        };
    }

    let adapted;
    function adaptPrintView() {
        const view = window.frappe?.ui?.form?.PrintView?.prototype;
        if (!view || view === adapted || typeof view.get_page_url !== "function") return;

        function printReport() {
            const generator = this.get_print_format?.()?.pdf_generator;
            const report = new URL(this.get_page_url("/printview?", true, generator), location.href);
            if (report.origin === location.origin && report.pathname === "/printview") {
                location.assign(report.href);
            }
        }

        // Android prints the server's HTML preview without fetching a browser PDF.
        view.render_pdf = printReport;
        view.print_pdf = printReport;
        const renderPage = view.render_page;
        if (typeof renderPage === "function") {
            view.render_page = function (method, print, ...options) {
                if (method === "/printview?" && print) return printReport.call(this);
                return renderPage.call(this, method, print, ...options);
            };
        }
        adapted = view;
    }

    // Desk can load the print page lazily. Adapt it before its click or shortcut handler runs.
    window.addEventListener("click", adaptPrintView, true);
    window.addEventListener("keydown", adaptPrintView, true);
})();
