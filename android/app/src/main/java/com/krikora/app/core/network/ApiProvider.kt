package com.krikora.app.core.network

import com.krikora.app.core.prefs.UserPreferences
import kotlinx.coroutines.flow.first
import kotlinx.serialization.json.Json
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.OkHttpClient
import retrofit2.Retrofit
import retrofit2.converter.kotlinx.serialization.asConverterFactory
import java.util.concurrent.TimeUnit

/** Builds the Retrofit client for the currently configured API base URL. */
class ApiProvider(private val preferences: UserPreferences, private val json: Json) {

    private val client = OkHttpClient.Builder()
        .addInterceptor { chain ->
            chain.proceed(chain.request().newBuilder().header("ngrok-skip-browser-warning", "true").build())
        }
        .connectTimeout(10, TimeUnit.SECONDS)
        .readTimeout(30, TimeUnit.SECONDS)
        .writeTimeout(30, TimeUnit.SECONDS)
        .build()

    @Volatile
    private var cached: KrikoraApi? = null

    @Volatile
    private var cachedBase: String? = null

    suspend fun api(): KrikoraApi {
        val base = preferences.baseUrl.first().trim()
        val existing = cached
        if (existing != null && base == cachedBase) return existing
        val normalized = if (base.endsWith("/")) base else "$base/"
        val retrofit = Retrofit.Builder()
            .baseUrl(normalized)
            .client(client)
            .addConverterFactory(json.asConverterFactory("application/json".toMediaType()))
            .build()
        val api = retrofit.create(KrikoraApi::class.java)
        cached = api
        cachedBase = base
        return api
    }

    suspend fun currentBaseUrl(): String = preferences.baseUrl.first()
}
