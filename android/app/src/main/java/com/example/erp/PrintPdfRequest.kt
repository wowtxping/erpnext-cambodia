package com.example.erp

import android.net.Uri

internal data class PrintPdfRequest(val url: String, val fileName: String?) {
    companion object {
        private const val DOWNLOAD = "/api/method/frappe.utils.print_format.download_pdf"
        private const val GENERATOR_DOWNLOAD = "/api/method/frappe.utils.print_format_generator.download_pdf"

        fun fromNavigation(site: SitePolicy, uri: Uri): PrintPdfRequest? {
            if (!site.isTrusted(uri.toString())) return null
            if (uri.encodedPath != DOWNLOAD && uri.encodedPath != GENERATOR_DOWNLOAD) return null
            val name = uri.getQueryParameter("name")?.takeIf { it.isNotBlank() }?.take(160)
            return PrintPdfRequest(uri.toString(), name?.let { "$it.pdf" })
        }
    }
}
