package com.example.erp

import java.net.IDN
import java.net.URI
import java.net.URISyntaxException
import java.util.Locale

internal class SitePolicy private constructor(val origin: String) {
    private val endpoint = URI(origin)
    val desk = "$origin/desk"

    fun isTrusted(url: String): Boolean = parse(url)?.let {
        it.scheme.equals(endpoint.scheme, ignoreCase = true) &&
            it.host.equals(endpoint.host, ignoreCase = true) && effectivePort(it) == effectivePort(endpoint)
    } ?: false

    fun isLogin(url: String): Boolean =
        isTrusted(url) && parse(url)?.path?.trimEnd('/') == "/login"

    fun externalHttps(url: String): URI? = parse(url)?.takeIf {
        it.scheme.equals("https", ignoreCase = true) && !isTrusted(url)
    }

    companion object {
        val default = checkNotNull(fromInput(BuildConfig.SITE_ORIGIN))

        fun fromInput(input: String): SitePolicy? {
            val address = input.trim()
            if (address.isEmpty()) return null
            val uri = parseUri(if ("://" in address) address else "https://$address") ?: return null
            if (uri.rawQuery != null || uri.rawFragment != null ||
                uri.rawPath !in setOf("", "/", "/login", "/login/", "/desk", "/desk/")) return null
            val authority = uri.rawAuthority ?: return null
            if ('@' in authority) return null
            val normalized = if (uri.host != null) uri else {
                // java.net.URI accepts internationalized authorities but only parses ASCII hosts.
                val host = authority.substringBeforeLast(':', authority)
                val asciiHost = try {
                    IDN.toASCII(host, IDN.USE_STD3_ASCII_RULES)
                } catch (_: IllegalArgumentException) {
                    return null
                }
                parse("${uri.scheme}://$asciiHost${authority.removePrefix(host)}") ?: return null
            }
            val scheme = normalized.scheme.lowercase(Locale.ROOT)
            val host = normalized.host.lowercase(Locale.ROOT).trimEnd('.')
            val port = normalized.port
            if (port != -1 && port !in 1..65535) return null
            val lab = BuildConfig.DEBUG && scheme == "http" && host == "localhost" && port in 1..65535
            if (scheme != "https" && !lab) return null
            val explicitPort = if (port == -1 || (scheme == "https" && port == 443)) "" else ":$port"
            return SitePolicy("$scheme://$host$explicitPort")
        }

        private fun parse(url: String): URI? =
            parseUri(url)?.takeIf { it.host != null && it.rawUserInfo == null && it.port in -1..65535 }

        private fun parseUri(url: String): URI? = try {
            URI(url)
        } catch (_: URISyntaxException) {
            null
        }

        private fun effectivePort(uri: URI) =
            if (uri.port != -1) uri.port else if (uri.scheme.equals("https", ignoreCase = true)) 443 else 80
    }
}
