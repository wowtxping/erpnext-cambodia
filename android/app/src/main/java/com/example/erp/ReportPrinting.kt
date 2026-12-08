package com.example.erp

import android.app.Activity
import android.net.Uri
import android.net.http.SslError
import android.os.Bundle
import android.os.CancellationSignal
import android.os.Handler
import android.os.Looper
import android.os.ParcelFileDescriptor
import android.print.PageRange
import android.print.PrintAttributes
import android.print.PrintDocumentAdapter
import android.print.PrintJob
import android.print.PrintManager
import android.webkit.RenderProcessGoneDetail
import android.webkit.SslErrorHandler
import android.webkit.WebResourceError
import android.webkit.WebResourceRequest
import android.webkit.WebResourceResponse
import android.webkit.WebView
import android.webkit.WebViewClient
import org.json.JSONTokener
import java.io.ByteArrayInputStream

internal data class HtmlPrintRequest(val url: String, val name: String) {
    companion object {
        fun fromNavigation(site: SitePolicy, uri: Uri): HtmlPrintRequest? {
            if (!isReport(site, uri) || uri.getQueryParameter("trigger_print") != "1") return null
            val name = uri.getQueryParameter("name")?.takeIf { it.isNotBlank() } ?: return null
            val query = uri.encodedQuery.orEmpty().split('&')
                .filterNot { Uri.decode(it.substringBefore('=')) == "trigger_print" }
                .joinToString("&")
            val url = uri.buildUpon().encodedQuery(query).fragment(null).build().toString()
            return HtmlPrintRequest(url, name.take(160))
        }

        fun isReport(site: SitePolicy, uri: Uri): Boolean =
            site.isTrusted(uri.toString()) && uri.encodedPath == "/printview" &&
                !uri.getQueryParameter("doctype").isNullOrBlank() &&
                !uri.getQueryParameter("name").isNullOrBlank()

        fun forVisiblePdf(site: SitePolicy, pdf: Uri, currentPage: String): HtmlPrintRequest? {
            if (!site.isTrusted(currentPage) || !site.isTrusted(pdf.toString())) return null
            val current = Uri.parse(currentPage)
            val (currentDoctype, currentName) = if (isReport(site, current)) {
                current.getQueryParameter("doctype") to current.getQueryParameter("name")
            } else {
                val route = deskPrintRoute(current)
                route.getOrNull(1) to route.drop(2).joinToString("/")
            }
            val name = pdf.getQueryParameter("name")?.takeIf { it.isNotBlank() } ?: return null
            val doctype = pdf.getQueryParameter("doctype")?.takeIf { it.isNotBlank() } ?: return null
            if (name != currentName || !doctype.replace('-', ' ').equals(
                    currentDoctype?.replace('-', ' '), ignoreCase = true,
                )) return null
            val query = pdf.encodedQuery.orEmpty().split('&').joinToString("&") { entry ->
                when (Uri.decode(entry.substringBefore('='))) {
                    "print_format" -> "format=" + entry.substringAfter('=', "")
                    "language" -> "_lang=" + entry.substringAfter('=', "")
                    else -> entry
                }
            }
            val report = pdf.buildUpon().encodedPath("/printview").encodedQuery(query).fragment(null).build()
            return HtmlPrintRequest(report.toString(), name.take(160))
        }

        private fun deskPrintRoute(uri: Uri): List<String> {
            val segments = uri.pathSegments
            if (segments.firstOrNull() !in setOf("desk", "app")) return emptyList()
            val route = segments.drop(1).ifEmpty { uri.fragment.orEmpty().trimStart('/').split('/') }
            return if (route.firstOrNull() == "print") route else emptyList()
        }

    }
}

internal class ReportPrinting(
    private val activity: Activity,
    private val createRenderer: (SitePolicy) -> WebView,
    private val notifyUser: (Int) -> Unit,
) {
    private val handler = Handler(Looper.getMainLooper())
    private val snapshotScript by lazy {
        activity.assets.open("print_snapshot.js").bufferedReader().use { it.readText() }
    }
    private var active: HtmlPrintRequest? = null
    private var snapshotSource: WebView? = null
    private var renderer: WebView? = null
    private var job: PrintJob? = null
    private val timeout = Runnable { fail(R.string.print_preview_unavailable) }

    fun start(request: HtmlPrintRequest, site: SitePolicy, source: WebView) {
        if (active != null) {
            notifyUser(R.string.print_busy)
            return
        }
        active = request
        val originalPage = source.url.orEmpty()
        if (!site.isTrusted(originalPage)) {
            render(request, site, null)
            return
        }
        snapshotSource = source
        handler.postDelayed(timeout, 30_000)
        source.evaluateJavascript(snapshotScript) { result ->
            if (!isCurrent(request, source, originalPage)) return@evaluateJavascript
            val size = result?.toIntOrNull() ?: 0
            if (size in 1..MAX_SNAPSHOT_SIZE) {
                readSnapshot(request, site, source, originalPage, size, StringBuilder(size))
            } else {
                finishSnapshot(request, site, null)
            }
        }
    }

    private fun readSnapshot(
        request: HtmlPrintRequest,
        site: SitePolicy,
        source: WebView,
        originalPage: String,
        size: Int,
        html: StringBuilder,
    ) {
        val offset = html.length
        val end = (offset + SNAPSHOT_CHUNK_SIZE).coerceAtMost(size)
        // Keep each returned string below the WebView IPC message limit.
        source.evaluateJavascript(
            "window.__knitwearBrandPrintSnapshot?.slice($offset, $end)",
        ) { value ->
            if (!isCurrent(request, source, originalPage)) return@evaluateJavascript
            val chunk = value?.let { runCatching { JSONTokener(it).nextValue() as? String }.getOrNull() }
            if (chunk == null || chunk.length != end - offset) {
                finishSnapshot(request, site, null)
                return@evaluateJavascript
            }
            html.append(chunk)
            if (html.length == size) {
                finishSnapshot(request, site, html.toString().toByteArray(Charsets.UTF_8))
            } else {
                readSnapshot(request, site, source, originalPage, size, html)
            }
        }
    }

    private fun isCurrent(request: HtmlPrintRequest, source: WebView, page: String): Boolean {
        if (active !== request) return false
        if (source.url == page) return true
        close()
        return false
    }

    private fun finishSnapshot(request: HtmlPrintRequest, site: SitePolicy, snapshot: ByteArray?) {
        clearSnapshot()
        handler.removeCallbacks(timeout)
        render(request, site, snapshot)
    }

    private fun render(request: HtmlPrintRequest, site: SitePolicy, snapshot: ByteArray?) {
        try {
            val view = createRenderer(site)
            renderer = view
            if (snapshot != null) view.settings.javaScriptEnabled = false
            view.webViewClient = object : WebViewClient() {
                override fun shouldInterceptRequest(view: WebView, resource: WebResourceRequest): WebResourceResponse? {
                    if (snapshot == null || !resource.isForMainFrame || resource.url.toString() != request.url) return null
                    return WebResourceResponse(
                        "text/html", "UTF-8", 200, "OK",
                        mapOf(
                            "Cache-Control" to "no-store",
                            "Content-Security-Policy" to
                                "script-src 'none'; object-src 'none'; frame-src 'none'; form-action 'none'; base-uri 'self'",
                        ),
                        ByteArrayInputStream(snapshot),
                    )
                }

                override fun shouldOverrideUrlLoading(view: WebView, request: WebResourceRequest): Boolean {
                    if (!request.isForMainFrame || HtmlPrintRequest.isReport(site, request.url)) return false
                    if (view === renderer) fail(R.string.print_preview_unavailable)
                    return true
                }

                override fun onPageFinished(view: WebView, url: String) {
                    if (view !== renderer || job != null) return
                    if (!HtmlPrintRequest.isReport(site, Uri.parse(url))) {
                        fail(R.string.print_preview_unavailable)
                        return
                    }
                    handler.removeCallbacks(timeout)
                    openPrintDialog(view, request.name)
                }

                override fun onReceivedError(view: WebView, request: WebResourceRequest, error: WebResourceError) {
                    if (view === renderer && request.isForMainFrame) fail(R.string.print_preview_unavailable)
                }

                override fun onReceivedHttpError(view: WebView, request: WebResourceRequest, response: WebResourceResponse) {
                    if (view === renderer && request.isForMainFrame) fail(R.string.print_preview_unavailable)
                }

                override fun onReceivedSslError(view: WebView, handler: SslErrorHandler, error: SslError) {
                    handler.cancel()
                }

                override fun onRenderProcessGone(view: WebView, detail: RenderProcessGoneDetail): Boolean {
                    if (view === renderer) fail(R.string.print_failed)
                    return true
                }
            }
            handler.postDelayed(timeout, 30_000)
            view.loadUrl(request.url)
        } catch (_: RuntimeException) {
            fail(R.string.print_failed)
        }
    }

    private fun openPrintDialog(view: WebView, name: String) {
        try {
            val manager = activity.getSystemService(PrintManager::class.java)
                ?: error("Android printing is unavailable")
            val delegate = view.createPrintDocumentAdapter(name)
            val adapter = object : PrintDocumentAdapter() {
                override fun onStart() {
                    if (renderer === view) delegate.onStart()
                }

                override fun onLayout(
                    oldAttributes: PrintAttributes?,
                    newAttributes: PrintAttributes?,
                    cancellationSignal: CancellationSignal?,
                    callback: LayoutResultCallback?,
                    extras: Bundle?,
                ) {
                    if (renderer === view) {
                        delegate.onLayout(oldAttributes, newAttributes, cancellationSignal, callback, extras)
                    } else {
                        callback?.onLayoutCancelled()
                    }
                }

                override fun onWrite(
                    pages: Array<PageRange>?,
                    destination: ParcelFileDescriptor?,
                    cancellationSignal: CancellationSignal?,
                    callback: WriteResultCallback?,
                ) {
                    if (renderer === view) {
                        delegate.onWrite(pages, destination, cancellationSignal, callback)
                    } else {
                        callback?.onWriteCancelled()
                    }
                }

                override fun onFinish() {
                    if (renderer !== view) return
                    try {
                        delegate.onFinish()
                    } finally {
                        clear()
                    }
                }
            }
            job = manager.print(name, adapter, PrintAttributes.Builder().setMediaSize(PrintAttributes.MediaSize.ISO_A4).build())
                ?: error("Android could not start printing")
        } catch (_: RuntimeException) {
            fail(R.string.print_failed)
        }
    }

    private fun fail(message: Int) {
        close()
        notifyUser(message)
    }

    fun close() {
        val activeJob = job
        clear()
        if (activeJob != null) runCatching { activeJob.cancel() }
    }

    private fun clear() {
        handler.removeCallbacks(timeout)
        active = null
        clearSnapshot()
        val view = renderer
        renderer = null
        job = null
        view?.destroy()
    }

    private fun clearSnapshot() {
        val source = snapshotSource ?: return
        snapshotSource = null
        runCatching { source.evaluateJavascript("delete window.__knitwearBrandPrintSnapshot", null) }
    }

    private companion object {
        const val MAX_SNAPSHOT_SIZE = 16 * 1024 * 1024
        const val SNAPSHOT_CHUNK_SIZE = 64 * 1024
    }
}
