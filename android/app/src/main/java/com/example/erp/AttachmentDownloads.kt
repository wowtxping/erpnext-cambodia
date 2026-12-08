package com.example.erp

import android.content.Context
import android.content.Intent
import android.net.Uri
import android.os.Handler
import android.os.Looper
import android.provider.DocumentsContract
import android.webkit.CookieManager
import android.webkit.URLUtil
import java.io.File
import java.io.IOException
import java.net.HttpURLConnection
import java.net.URI
import kotlin.concurrent.thread

internal class AttachmentDownloads(
    context: Context,
    private val notifyUser: (Int) -> Unit
) {
    private val app = context.applicationContext
    private val main = Handler(Looper.getMainLooper())
    private var pending: Download? = null
    private var saving = false

    private data class Download(
        val url: String,
        val userAgent: String?,
        val site: SitePolicy,
        val cookies: CookieManager,
        val pdf: Boolean,
    )

    fun pickDestination(
        url: String,
        userAgent: String?,
        disposition: String?,
        mime: String?,
        site: SitePolicy,
        cookies: CookieManager,
        suggestedName: String? = null,
        launch: (Intent) -> Unit
    ) {
        if (pending != null || saving) {
            notifyUser(R.string.download_busy)
            return
        }
        val name = (suggestedName ?: URLUtil.guessFileName(url, disposition, mime))
            .replace(Regex("[\\p{Cntrl}/\\\\]"), "_").trim().take(180)
            .takeUnless { it.isEmpty() || it == "." || it == ".." }
            ?: app.getString(R.string.download_name)
        val intent = Intent(Intent.ACTION_CREATE_DOCUMENT).apply {
            addCategory(Intent.CATEGORY_OPENABLE)
            type = mime?.substringBefore(';')?.takeIf { it.matches(Regex("[\\w.+-]+/[\\w.+-]+")) }
                ?: "application/octet-stream"
            putExtra(Intent.EXTRA_TITLE, name)
        }
        pending = Download(url, userAgent, site, cookies, mime.equals("application/pdf", ignoreCase = true))
        try {
            launch(intent)
        } catch (_: android.content.ActivityNotFoundException) {
            pending = null
            notifyUser(R.string.no_file_picker)
        }
    }

    fun finishPicking(destination: Uri?) {
        val request = pending
        pending = null
        if (destination == null) return
        if (request == null) {
            removeIncompleteFile(destination)
            notifyUser(R.string.download_failed)
            return
        }
        saving = true
        thread(name = "erp-attachment") {
            val success = try {
                val temp = File.createTempFile("erp-attachment-", ".part", app.cacheDir)
                try {
                    fetch(request, temp)
                    val output = app.contentResolver.openOutputStream(destination, "w")
                        ?: throw IOException("Document unavailable")
                    output.use { stream -> temp.inputStream().use { it.copyTo(stream) } }
                } finally {
                    temp.delete()
                }
                true
            } catch (_: IOException) {
                false
            } catch (_: SecurityException) {
                false
            } catch (_: IllegalArgumentException) {
                false
            }
            if (!success) removeIncompleteFile(destination)
            main.post {
                saving = false
                notifyUser(when {
                    success -> R.string.download_saved
                    request.pdf -> R.string.pdf_failed
                    else -> R.string.download_failed
                })
            }
        }
    }

    private fun fetch(request: Download, target: File) {
        var url = URI(request.url)
        repeat(MAX_REDIRECTS + 1) {
            if (!request.site.isTrusted(url.toString()) || request.site.isLogin(url.toString())) {
                throw IOException("Download left the ERP session")
            }
            val connection = url.toURL().openConnection() as HttpURLConnection
            try {
                connection.instanceFollowRedirects = false
                connection.useCaches = false
                connection.connectTimeout = 10_000
                connection.readTimeout = 20_000
                request.userAgent?.let { connection.setRequestProperty("User-Agent", it) }
                request.cookies.getCookie(url.toString())?.let {
                    connection.setRequestProperty("Cookie", it)
                }
                val status = connection.responseCode
                if (status in REDIRECT_CODES) {
                    val location = connection.getHeaderField("Location") ?: throw IOException("Missing redirect")
                    url = url.resolve(location)
                    return@repeat
                }
                if (status != HttpURLConnection.HTTP_OK || connection.contentLengthLong > MAX_BYTES ||
                    connection.contentType?.substringBefore(';').equals("text/html", ignoreCase = true)) {
                    throw IOException("Unexpected attachment response")
                }
                connection.inputStream.buffered().use { input ->
                    if (request.pdf) {
                        val signature = "%PDF-".toByteArray(Charsets.US_ASCII)
                        input.mark(signature.size)
                        for (byte in signature) {
                            if (input.read() != byte.toInt()) throw IOException("Invalid PDF response")
                        }
                        input.reset()
                    }
                    target.outputStream().use { output ->
                        val buffer = ByteArray(DEFAULT_BUFFER_SIZE)
                        var bytes = 0L
                        while (true) {
                            val count = input.read(buffer)
                            if (count == -1) break
                            bytes += count
                            if (bytes > MAX_BYTES) throw IOException("Attachment too large")
                            output.write(buffer, 0, count)
                        }
                    }
                }
                return
            } finally {
                connection.disconnect()
            }
        }
        throw IOException("Too many redirects")
    }

    private fun removeIncompleteFile(uri: Uri) {
        try {
            DocumentsContract.deleteDocument(app.contentResolver, uri)
        } catch (_: Exception) {
            // Some document providers do not support deletion.
        }
    }

    private companion object {
        const val MAX_REDIRECTS = 4
        const val MAX_BYTES = 100L * 1024 * 1024
        val REDIRECT_CODES = setOf(301, 302, 303, 307, 308)
    }
}
