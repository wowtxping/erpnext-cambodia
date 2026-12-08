package com.example.erp

import android.content.Context

internal class ServerSettings(context: Context) {
    private val preferences = context.getSharedPreferences("servers", Context.MODE_PRIVATE)
    private val defaultOrigin = SitePolicy.default.origin

    fun active(): SitePolicy =
        preferences.getString("active", null)?.let(SitePolicy::fromInput) ?: SitePolicy.default

    fun origins(): List<String> = listOf(defaultOrigin) +
        savedOrigins().mapNotNull { SitePolicy.fromInput(it)?.origin }
            .filter { it != defaultOrigin }.distinct().sorted()

    fun select(site: SitePolicy) {
        preferences.edit()
            .putString("active", site.origin)
            .putStringSet("saved", savedOrigins() + site.origin)
            .apply()
    }

    private fun savedOrigins() = preferences.getStringSet("saved", emptySet()).orEmpty()
}
