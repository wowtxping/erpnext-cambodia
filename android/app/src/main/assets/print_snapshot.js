(() => {
    delete window.__knitwearBrandPrintSnapshot;
    const frames = Array.from(document.querySelectorAll(".preview-beta-wrapper iframe, .print-preview-wrapper iframe"));
    const previews = frames.filter(frame => frame.getClientRects().length && frame.clientHeight > 0)
        .map(frame => ({ report: frame.contentDocument, srcdoc: frame.hasAttribute("srcdoc") }));
    if (location.pathname === "/printview") previews.push({ report: document, srcdoc: false });
    for (const { report, srcdoc } of previews) {
        const content = report?.querySelector(".print-format, .document-content, .document-body");
        if (report?.readyState !== "complete" || !content ||
            content.querySelector(":scope > .text-muted.text-center.text-medium.margin-top:only-child") ||
            (!content.textContent.trim() && !content.querySelector("img, svg, canvas"))) continue;

        const baseUrl = report.baseURI.startsWith("about:") ? location.href : report.baseURI;
        const base = new URL(baseUrl, location.href);
        if (base.origin !== location.origin) continue;

        const copy = report.documentElement.cloneNode(true);
        copy.style.removeProperty("zoom");
        copy.querySelectorAll("base, script, iframe, object, embed, meta[http-equiv]").forEach(node => node.remove());
        const baseTag = report.createElement("base");
        baseTag.href = base.href;
        copy.querySelector("head").prepend(baseTag);
        copy.querySelectorAll("img[loading=lazy]").forEach(image => { image.loading = "eager"; });

        if (srcdoc) {
            copy.querySelectorAll("#footer-html.hidden-pdf").forEach(footer => {
                footer.classList.replace("hidden-pdf", "visible-pdf");
            });
        }

        const html = "<!doctype html>" + copy.outerHTML;
        if (html.length > 16 * 1024 * 1024) return 0;
        window.__knitwearBrandPrintSnapshot = html;
        return html.length;
    }
    return 0;
})();
