package com.example.erp

import android.Manifest
import android.app.AlertDialog
import android.content.Intent
import android.content.pm.PackageManager
import android.graphics.Color
import android.graphics.Bitmap
import android.graphics.Typeface
import android.net.Uri
import android.net.http.SslError
import android.os.Build
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.provider.MediaStore
import android.text.InputType
import android.text.SpannableStringBuilder
import android.text.Spanned
import android.text.TextUtils
import android.text.style.StyleSpan
import android.util.TypedValue
import android.view.Gravity
import android.view.View
import android.view.WindowManager
import android.view.inputmethod.EditorInfo
import android.webkit.CookieManager
import android.webkit.PermissionRequest
import android.webkit.RenderProcessGoneDetail
import android.webkit.SslErrorHandler
import android.webkit.ValueCallback
import android.webkit.WebChromeClient
import android.webkit.WebResourceError
import android.webkit.WebResourceRequest
import android.webkit.WebResourceResponse
import android.webkit.WebSettings
import android.webkit.WebView
import android.webkit.WebViewClient
import android.widget.Button
import android.widget.EditText
import android.widget.FrameLayout
import android.widget.ImageButton
import android.widget.LinearLayout
import android.widget.ProgressBar
import android.widget.TextView
import android.widget.Toast
import androidx.activity.ComponentActivity
import androidx.activity.OnBackPressedCallback
import androidx.activity.result.contract.ActivityResultContracts
import androidx.core.view.ViewCompat
import androidx.core.view.WindowInsetsCompat
import androidx.webkit.WebViewCompat
import androidx.webkit.WebViewFeature
import java.io.ByteArrayInputStream
import java.net.URI
import java.security.MessageDigest
import java.util.concurrent.Executors

class MainActivity : ComponentActivity() {
    private lateinit var root: FrameLayout
    private lateinit var progress: ProgressBar
    private lateinit var errorPanel: LinearLayout
    private lateinit var errorText: TextView
    private lateinit var serverAddress: TextView
    private lateinit var serverBar: LinearLayout
    private lateinit var serverSettings: ServerSettings
    private lateinit var site: SitePolicy
    private var webView: WebView? = null
    private var browserCookies: CookieManager? = null
    private var fileCallback: ValueCallback<Array<Uri>>? = null
    private var pickingImage = false
    private var cameraRequest: PermissionRequest? = null
    private var cameraPromptActive = false
    private var cameraApproved = false
    private var cameraDialog: AlertDialog? = null
    private var loginBoundary = false
    private var awaitingPage = false
    private val appVersion = BuildConfig.VERSION_NAME.substringBefore('-')
    private val handler = Handler(Looper.getMainLooper())
    private val pageTimeout = Runnable {
        if (awaitingPage) failNavigation()
    }
    private val files by lazy { AttachmentDownloads(this, ::notifyUser) }
    private val reportPrinting by lazy {
        ReportPrinting(this, { policy -> newSiteWebView(policy).first }, ::notifyUser)
    }
    private val frappePrintScript by lazy {
        assets.open("frappe_pdf.js").bufferedReader().use { it.readText() }
    }

    private val filePicker = registerForActivityResult(ActivityResultContracts.StartActivityForResult()) { result ->
        val callback = fileCallback
        fileCallback = null
        val wasImagePick = pickingImage
        pickingImage = false
        val uris = extractPickedUris(result.resultCode, result.data)
        val filtered = uris.filter { uri ->
            if (wasImagePick) isSafePickedImageUri(uri) else isDocumentUri(uri)
        }
        callback?.onReceiveValue(filtered.toTypedArray().takeIf { it.isNotEmpty() })
    }
    private val cameraPermission = registerForActivityResult(ActivityResultContracts.RequestPermission()) { granted ->
        val request = cameraRequest
        cameraRequest = null
        cameraPromptActive = false
        if (request != null) {
            if (granted && canUseCamera(request)) request.grant(arrayOf(PermissionRequest.RESOURCE_VIDEO_CAPTURE))
            else request.deny()
        }
    }
    private val saveDocument = registerForActivityResult(ActivityResultContracts.StartActivityForResult()) { result ->
        files.finishPicking(result.data?.data?.takeIf { result.resultCode == RESULT_OK && isDocumentUri(it) })
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        serverSettings = ServerSettings(this)
        site = serverSettings.active()
        setupLayout()
        onBackPressedDispatcher.addCallback(this, object : OnBackPressedCallback(true) {
            override fun handleOnBackPressed() {
                val browser = webView
                if (errorPanel.visibility != View.VISIBLE && browser?.canGoBack() == true) {
                    browser.goBack()
                } else {
                    moveTaskToBack(true)
                }
            }
        })
        openDesk()
    }

    private fun setupLayout() {
        root = FrameLayout(this).apply { setBackgroundColor(Color.rgb(250, 247, 242)) }
        progress = ProgressBar(this, null, android.R.attr.progressBarStyleHorizontal).apply {
            importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_NO
            max = 100
        }
        errorText = TextView(this).apply {
            gravity = Gravity.CENTER
            textSize = 17f
            accessibilityLiveRegion = View.ACCESSIBILITY_LIVE_REGION_POLITE
        }
        errorPanel = LinearLayout(this).apply {
            gravity = Gravity.CENTER
            orientation = LinearLayout.VERTICAL
            setPadding(dp(24), dp(24), dp(24), dp(24))
            visibility = View.GONE
            addView(errorText, LinearLayout.LayoutParams(-1, -2).apply {
                bottomMargin = dp(12)
            })
            addView(Button(context).apply {
                setText(R.string.retry)
                minHeight = dp(48)
                setOnClickListener { openDesk() }
            }, LinearLayout.LayoutParams(-2, -2))
            addView(Button(context).apply {
                setText(R.string.servers)
                minHeight = dp(48)
                setOnClickListener { showServers() }
            }, LinearLayout.LayoutParams(-2, -2))
        }
        root.addView(progress, FrameLayout.LayoutParams(-1, dp(3), Gravity.TOP))
        root.addView(errorPanel, FrameLayout.LayoutParams(-1, -1))
        serverAddress = TextView(this).apply {
            text = site.origin
            textSize = 14f
            maxLines = 1
            ellipsize = TextUtils.TruncateAt.MIDDLE
            textDirection = View.TEXT_DIRECTION_LTR
            setTextIsSelectable(false)
        }
        serverBar = LinearLayout(this).apply {
            gravity = Gravity.CENTER_VERTICAL
            setPadding(dp(8), 0, dp(8), 0)
            setBackgroundColor(Color.rgb(250, 247, 242))
            visibility = View.GONE
            val touchBackground = TypedValue()
            theme.resolveAttribute(android.R.attr.selectableItemBackgroundBorderless, touchBackground, true)
            addView(ImageButton(context).apply {
                setImageResource(R.drawable.ic_globe)
                contentDescription = getString(R.string.servers)
                setBackgroundResource(touchBackground.resourceId)
                setPadding(dp(12), dp(12), dp(12), dp(12))
                setOnClickListener { showServers() }
            }, LinearLayout.LayoutParams(dp(48), dp(48)))
            addView(serverAddress, LinearLayout.LayoutParams(0, -2, 1f))
            addView(Button(context).apply {
                text = getString(R.string.version_label, appVersion)
                contentDescription = getString(R.string.version_content_description, appVersion)
                isAllCaps = false
                textSize = 13f
                setTextColor(Color.rgb(101, 98, 94))
                minWidth = dp(64)
                minHeight = dp(48)
                setPadding(dp(8), 0, dp(8), 0)
                setBackgroundResource(touchBackground.resourceId)
                setOnClickListener { showReleaseNotes() }
            }, LinearLayout.LayoutParams(-2, -2))
        }
        val layout = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            addView(serverBar, LinearLayout.LayoutParams(-1, -2))
            addView(root, LinearLayout.LayoutParams(-1, 0, 1f))
        }
        ViewCompat.setOnApplyWindowInsetsListener(layout) { view, insets ->
            val edges = insets.getInsets(WindowInsetsCompat.Type.systemBars() or
                WindowInsetsCompat.Type.displayCutout() or WindowInsetsCompat.Type.ime())
            view.setPadding(edges.left, edges.top, edges.right, edges.bottom)
            insets
        }
        setContentView(layout)
        ViewCompat.requestApplyInsets(layout)
    }

    private fun dp(value: Int) = (value * resources.displayMetrics.density + .5f).toInt()

    private fun showReleaseNotes() {
        val releases = listOf(
            Triple("1.1.6", "2026-12-08", R.string.release_1_1_6),
            Triple("1.1.5", "2026-11-25", R.string.release_1_1_5),
            Triple("1.1.4", "2026-11-23", R.string.release_1_1_4),
        )
        val notes = SpannableStringBuilder()
        releases.forEachIndexed { index, (version, date, description) ->
            if (index > 0) notes.append("\n\n")
            notes.append(
                getString(R.string.release_heading, version, date),
                StyleSpan(Typeface.BOLD),
                Spanned.SPAN_EXCLUSIVE_EXCLUSIVE,
            )
            notes.append("\n").append(getString(description))
        }
        AlertDialog.Builder(this)
            .setTitle(R.string.release_notes)
            .setMessage(notes)
            .setPositiveButton(android.R.string.ok, null)
            .show()
    }

    private fun showServers() {
        val origins = serverSettings.origins()
        AlertDialog.Builder(this)
            .setTitle(R.string.servers)
            .setSingleChoiceItems(origins.toTypedArray(), origins.indexOf(site.origin)) { dialog, index ->
                dialog.dismiss()
                SitePolicy.fromInput(origins[index])?.let(::selectServer)
            }
            .setNeutralButton(R.string.add_server) { _, _ -> showAddServer() }
            .setNegativeButton(R.string.cancel, null)
            .show()
    }

    private fun showAddServer() {
        val input = EditText(this).apply {
            inputType = InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_VARIATION_URI or
                InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS
            imeOptions = EditorInfo.IME_ACTION_GO
            isSingleLine = true
            hint = SitePolicy.default.origin
            textDirection = View.TEXT_DIRECTION_LTR
        }
        val validation = TextView(this).apply {
            setText(R.string.invalid_server)
            setTextColor(Color.rgb(158, 38, 30))
            accessibilityLiveRegion = View.ACCESSIBILITY_LIVE_REGION_POLITE
            visibility = View.GONE
        }
        val field = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(dp(24), dp(8), dp(24), 0)
            addView(input, LinearLayout.LayoutParams(-1, -2))
            addView(validation, LinearLayout.LayoutParams(-1, -2))
        }
        val dialog = AlertDialog.Builder(this)
            .setTitle(R.string.add_server)
            .setView(field)
            .setNegativeButton(R.string.cancel, null)
            .setPositiveButton(R.string.connect_server, null)
            .create()
        val submit: () -> Unit = {
            val newSite = SitePolicy.fromInput(input.text.toString())
            when {
                newSite == null -> validation.visibility = View.VISIBLE
                selectServer(newSite) -> dialog.dismiss()
            }
        }
        dialog.setOnShowListener {
            dialog.getButton(AlertDialog.BUTTON_POSITIVE).setOnClickListener { submit() }
        }
        input.setOnEditorActionListener { _, action, _ ->
            if (action != EditorInfo.IME_ACTION_GO) return@setOnEditorActionListener false
            submit()
            true
        }
        dialog.window?.setSoftInputMode(WindowManager.LayoutParams.SOFT_INPUT_STATE_ALWAYS_VISIBLE)
        input.requestFocus()
        dialog.show()
    }

    private fun selectServer(newSite: SitePolicy): Boolean {
        if (newSite.origin == site.origin) return true
        if (!supportsProfiles(newSite)) {
            notifyUser(R.string.server_profiles_unavailable)
            return false
        }
        flushCookies()
        stopWaiting()
        reportPrinting.close()
        destroyBrowser()
        loginBoundary = false
        site = newSite
        serverSettings.select(site)
        serverAddress.text = site.origin
        openDesk()
        return true
    }

    private fun supportsProfiles(site: SitePolicy): Boolean =
        site.origin == SitePolicy.default.origin || WebViewFeature.isFeatureSupported(WebViewFeature.MULTI_PROFILE)

    private fun openDesk() {
        serverBar.visibility = View.GONE
        if (!supportsProfiles(site)) {
            showError(R.string.server_profiles_unavailable)
            return
        }
        val browser = webView ?: try {
            createBrowser(site).also {
                webView = it
                root.addView(it, 0, FrameLayout.LayoutParams(-1, -1))
            }
        } catch (_: RuntimeException) {
            showError(R.string.webview_error)
            return
        }
        errorPanel.visibility = View.GONE
        browser.visibility = View.VISIBLE
        startWaiting()
        browser.loadUrl(site.desk)
    }

    @Suppress("SetJavaScriptEnabled", "DEPRECATION")
    private fun newSiteWebView(policy: SitePolicy): Pair<WebView, CookieManager> {
        val browser = WebView(this)
        val cookies = if (policy.origin == SitePolicy.default.origin) {
            // Keep the original WebView profile when upgrading a single-server install.
            CookieManager.getInstance()
        } else if (WebViewFeature.isFeatureSupported(WebViewFeature.MULTI_PROFILE)) {
            val digest = MessageDigest.getInstance("SHA-256").digest(policy.origin.toByteArray(Charsets.UTF_8))
            WebViewCompat.setProfile(browser, "erp-" + digest.joinToString("") { "%02x".format(it) })
            WebViewCompat.getProfile(browser).cookieManager
        } else {
            browser.destroy()
            error("This WebView does not support separate server profiles.")
        }
        browser.settings.apply {
            javaScriptEnabled = true
            domStorageEnabled = true
            allowFileAccess = false
            allowContentAccess = false
            allowFileAccessFromFileURLs = false
            allowUniversalAccessFromFileURLs = false
            mixedContentMode = WebSettings.MIXED_CONTENT_NEVER_ALLOW
            javaScriptCanOpenWindowsAutomatically = false
            setSupportMultipleWindows(false)
            safeBrowsingEnabled = true
            cacheMode = WebSettings.LOAD_DEFAULT
            useWideViewPort = true
        }
        cookies.setAcceptCookie(true)
        cookies.setAcceptThirdPartyCookies(browser, false)
        return browser to cookies
    }

    private fun createBrowser(policy: SitePolicy): WebView {
        val (browser, cookies) = newSiteWebView(policy)
        browserCookies = cookies
        return browser.apply {
            val printHookAtDocumentStart = if (WebViewFeature.isFeatureSupported(WebViewFeature.DOCUMENT_START_SCRIPT)) {
                WebViewCompat.addDocumentStartJavaScript(this, frappePrintScript, setOf(policy.origin))
                true
            } else {
                false
            }
            this.webViewClient = SiteClient(policy, cookies, printHookAtDocumentStart)
            webChromeClient = ChromeClient(policy, this)
            setDownloadListener { url, userAgent, disposition, mime, _ ->
                if (this !== webView) return@setDownloadListener
                // An attachment response opens the picker instead of committing a web page.
                stopWaiting()
                if (policy.isTrusted(this.url.orEmpty()) && policy.isTrusted(url)) {
                    files.pickDestination(url, userAgent, disposition, mime, policy, cookies) { saveDocument.launch(it) }
                } else {
                    notifyUser(R.string.unsafe_link)
                }
            }
        }
    }

    private inner class SiteClient(
        private val policy: SitePolicy,
        private val cookies: CookieManager,
        private val printHookAtDocumentStart: Boolean,
    ) : WebViewClient() {
        override fun shouldOverrideUrlLoading(view: WebView, request: WebResourceRequest): Boolean {
            if (view !== webView) return true
            if (policy.isTrusted(request.url.toString())) {
                if (request.isForMainFrame && request.method == "GET") {
                    val report = HtmlPrintRequest.fromNavigation(policy, request.url)
                    if (report != null) {
                        reportPrinting.start(report, policy, view)
                        return true
                    }
                    val pdf = PrintPdfRequest.fromNavigation(policy, request.url)
                    if (pdf != null) {
                        val preview = HtmlPrintRequest.forVisiblePdf(policy, request.url, view.url.orEmpty())
                        if (preview != null) {
                            reportPrinting.start(preview, policy, view)
                            return true
                        }
                        stopWaiting()
                        files.pickDestination(
                            pdf.url, view.settings.userAgentString, null, "application/pdf",
                            policy, cookies, suggestedName = pdf.fileName,
                        ) { saveDocument.launch(it) }
                        return true
                    }
                }
                return false
            }
            if (!request.isForMainFrame) return true
            val external = policy.externalHttps(request.url.toString())
            if (!BuildConfig.DEBUG && request.hasGesture() && !request.isRedirect && external != null) {
                confirmExternal(external)
            } else {
                notifyUser(R.string.unsafe_link)
            }
            return true
        }

        // shouldOverrideUrlLoading does not receive POST navigations.
        override fun shouldInterceptRequest(view: WebView, request: WebResourceRequest): WebResourceResponse? {
            if (!request.isForMainFrame || policy.isTrusted(request.url.toString())) return null
            return WebResourceResponse("text/plain", "UTF-8", 403, "Forbidden",
                emptyMap(), ByteArrayInputStream(ByteArray(0)))
        }

        override fun onPageStarted(view: WebView, url: String, favicon: Bitmap?) {
            if (view !== webView) return
            if (!policy.isTrusted(url)) {
                failNavigation()
                return
            }
            if (errorPanel.visibility != View.VISIBLE) startWaiting()
        }

        override fun onPageCommitVisible(view: WebView, url: String) {
            if (view !== webView || errorPanel.visibility == View.VISIBLE || !policy.isTrusted(url)) return
            stopWaiting()
            val isLogin = policy.isLogin(url)
            serverBar.visibility = if (isLogin) View.VISIBLE else View.GONE
            if (isLogin || loginBoundary) {
                view.clearHistory()
                flushCookies()
            }
            loginBoundary = isLogin
        }

        override fun onPageFinished(view: WebView, url: String) {
            if (!printHookAtDocumentStart && view === webView &&
                policy.isTrusted(url) && policy.isTrusted(view.url.orEmpty())) {
                view.evaluateJavascript(frappePrintScript, null)
            }
        }

        override fun onReceivedError(view: WebView, request: WebResourceRequest, error: WebResourceError) {
            if (view === webView && request.isForMainFrame) failNavigation()
        }

        override fun onReceivedHttpError(view: WebView, request: WebResourceRequest, response: WebResourceResponse) {
            if (view === webView && request.isForMainFrame && response.statusCode >= 500) failNavigation()
        }

        override fun onReceivedSslError(view: WebView, handler: SslErrorHandler, error: SslError) {
            handler.cancel()
        }

        override fun onRenderProcessGone(view: WebView, detail: RenderProcessGoneDetail): Boolean {
            if (view === webView) {
                destroyBrowser()
                showError(R.string.connection_error)
            }
            return true
        }
    }

    private inner class ChromeClient(private val policy: SitePolicy, private val browser: WebView) : WebChromeClient() {
        override fun onProgressChanged(view: WebView, newProgress: Int) {
            if (view === webView && awaitingPage) progress.progress = newProgress
        }

        override fun onShowFileChooser(view: WebView, callback: ValueCallback<Array<Uri>>, params: FileChooserParams): Boolean {
            if (view !== webView || !policy.isTrusted(view.url.orEmpty()) || fileCallback != null ||
                params.mode !in setOf(FileChooserParams.MODE_OPEN, FileChooserParams.MODE_OPEN_MULTIPLE)) {
                callback.onReceiveValue(null)
                return true
            }
            val types = params.acceptTypes.filter { it.matches(Regex("[\\w.+-]+/[\\w.+*-]+")) }.distinct()
            val allowMultiple = params.mode == FileChooserParams.MODE_OPEN_MULTIPLE
            val imageOnly = types.isNotEmpty() && types.all { it.startsWith("image/") }
            val candidates = if (imageOnly && !params.isCaptureEnabled) {
                buildImagePickerIntents(types, allowMultiple)
            } else {
                listOf(
                    Intent(Intent.ACTION_OPEN_DOCUMENT).apply {
                        addCategory(Intent.CATEGORY_OPENABLE)
                        type = types.singleOrNull() ?: "*/*"
                        if (types.size > 1) putExtra(Intent.EXTRA_MIME_TYPES, types.toTypedArray())
                        putExtra(Intent.EXTRA_ALLOW_MULTIPLE, allowMultiple)
                    }
                )
            }
            fileCallback = callback
            var launched = false
            for (candidate in candidates) {
                pickingImage = (candidate.action != Intent.ACTION_OPEN_DOCUMENT)
                try {
                    filePicker.launch(candidate)
                    launched = true
                    break
                } catch (_: android.content.ActivityNotFoundException) {
                    // Try next picker intent.
                }
            }
            if (!launched) {
                cancelFilePicker()
                notifyUser(R.string.no_file_picker)
            }
            return true
        }

        override fun onPermissionRequest(request: PermissionRequest) {
            if (browser !== webView || !canUseCamera(request) || cameraPromptActive || cameraDialog != null) {
                request.deny()
            } else if (policy.origin != SitePolicy.default.origin && !cameraApproved) {
                cameraRequest = request
                cameraDialog = AlertDialog.Builder(this@MainActivity)
                    .setMessage(getString(R.string.camera_server_prompt, policy.origin))
                    .setPositiveButton(android.R.string.ok) { _, _ ->
                        cameraRequest = null
                        if (canUseCamera(request)) {
                            cameraApproved = true
                            requestCamera(request)
                        } else {
                            request.deny()
                        }
                    }
                    .setNegativeButton(R.string.cancel, null)
                    .create().also { dialog ->
                        dialog.setOnDismissListener {
                            cameraDialog = null
                            if (!cameraPromptActive && cameraRequest === request) {
                                cameraRequest = null
                                request.deny()
                            }
                        }
                        dialog.show()
                    }
            } else {
                requestCamera(request)
            }
        }

        override fun onPermissionRequestCanceled(request: PermissionRequest) {
            if (cameraRequest === request) {
                cameraRequest = null
                cameraDialog?.dismiss()
            }
        }
    }

    private fun requestCamera(request: PermissionRequest) {
        if (checkSelfPermission(Manifest.permission.CAMERA) == PackageManager.PERMISSION_GRANTED) {
            request.grant(arrayOf(PermissionRequest.RESOURCE_VIDEO_CAPTURE))
        } else {
            cameraPromptActive = true
            cameraRequest = request
            cameraPermission.launch(Manifest.permission.CAMERA)
        }
    }

    private fun canUseCamera(request: PermissionRequest): Boolean =
        site.isTrusted(request.origin.toString()) &&
            site.isTrusted(webView?.url.orEmpty()) &&
            request.resources.contentEquals(arrayOf(PermissionRequest.RESOURCE_VIDEO_CAPTURE))

    private fun buildImagePickerIntents(types: List<String>, allowMultiple: Boolean): List<Intent> {
        val candidates = mutableListOf<Intent>()
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
            candidates += Intent(MediaStore.ACTION_PICK_IMAGES).apply {
                type = "image/*"
                if (allowMultiple) putExtra(MediaStore.EXTRA_PICK_IMAGES_MAX, MediaStore.getPickImagesMaxLimit())
            }
        }
        candidates += Intent(Intent.ACTION_PICK, MediaStore.Images.Media.EXTERNAL_CONTENT_URI).apply {
            type = "image/*"
            if (allowMultiple) putExtra(Intent.EXTRA_ALLOW_MULTIPLE, true)
        }
        candidates += Intent(Intent.ACTION_OPEN_DOCUMENT).apply {
            addCategory(Intent.CATEGORY_OPENABLE)
            type = types.singleOrNull() ?: "image/*"
            if (types.size > 1) putExtra(Intent.EXTRA_MIME_TYPES, types.toTypedArray())
            putExtra(Intent.EXTRA_ALLOW_MULTIPLE, allowMultiple)
        }
        return candidates
    }

    private fun extractPickedUris(resultCode: Int, data: Intent?): List<Uri> {
        if (resultCode != RESULT_OK || data == null) return emptyList()
        val uris = LinkedHashSet<Uri>()
        WebChromeClient.FileChooserParams.parseResult(resultCode, data)?.forEach { uris.add(it) }
        val clip = data.clipData
        if (clip != null) {
            for (i in 0 until clip.itemCount) {
                clip.getItemAt(i)?.uri?.let { uris.add(it) }
            }
        }
        data.data?.let { uris.add(it) }
        return uris.toList()
    }

    private fun isSafePickedImageUri(uri: Uri): Boolean {
        if (uri.scheme != "content") return false
        val authority = uri.authority ?: return false
        if (authority.startsWith(packageName)) return false
        val mime = contentResolver.getType(uri)
        return mime == null || mime.startsWith("image/")
    }

    private fun isDocumentUri(uri: Uri) =
        uri.scheme == "content" && android.provider.DocumentsContract.isDocumentUri(this, uri)

    private fun confirmExternal(uri: URI) {
        AlertDialog.Builder(this)
            .setTitle(R.string.external_link_title)
            .setMessage(getString(R.string.external_link_message, uri.host))
            .setNegativeButton(R.string.cancel, null)
            .setPositiveButton(R.string.open_browser) { _, _ ->
                try {
                    startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(uri.toString())).addCategory(Intent.CATEGORY_BROWSABLE))
                } catch (_: android.content.ActivityNotFoundException) {
                    notifyUser(R.string.unsafe_link)
                }
            }
            .show()
    }

    private fun startWaiting() {
        awaitingPage = true
        progress.progress = 5
        progress.visibility = View.VISIBLE
        handler.removeCallbacks(pageTimeout)
        handler.postDelayed(pageTimeout, 25_000)
    }

    private fun stopWaiting() {
        awaitingPage = false
        handler.removeCallbacks(pageTimeout)
        progress.visibility = View.GONE
    }

    private fun failNavigation() {
        showError(R.string.connection_error)
        webView?.stopLoading()
    }

    private fun showError(message: Int) {
        stopWaiting()
        serverBar.visibility = View.GONE
        webView?.visibility = View.INVISIBLE
        errorText.setText(message)
        errorPanel.visibility = View.VISIBLE
    }

    private fun cancelFilePicker() {
        pickingImage = false
        val callback = fileCallback
        fileCallback = null
        callback?.onReceiveValue(null)
    }

    private fun destroyBrowser() {
        cancelFilePicker()
        cameraRequest?.deny()
        cameraRequest = null
        cameraDialog?.dismiss()
        cameraApproved = false
        val browser = webView
        webView = null
        browserCookies = null
        browser?.let {
            root.removeView(it)
            it.destroy()
        }
    }

    private fun notifyUser(message: Int) {
        Toast.makeText(this, message, Toast.LENGTH_SHORT).show()
    }

    override fun onStop() {
        if (webView != null) flushCookies()
        super.onStop()
    }

    override fun onDestroy() {
        handler.removeCallbacksAndMessages(null)
        reportPrinting.close()
        destroyBrowser()
        super.onDestroy()
    }

    private fun flushCookies() {
        val cookies = browserCookies ?: return
        cookieWrites.execute { cookies.flush() }
    }

    private companion object {
        val cookieWrites = Executors.newSingleThreadExecutor()
    }
}
