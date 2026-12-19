package com.krikora.app.ui

import retrofit2.HttpException
import java.net.ConnectException
import java.net.SocketTimeoutException
import java.net.UnknownHostException

/** Turns a failed API call into a short message for the user. */
fun Throwable.userMessage(): String = when (this) {
    is UnknownHostException, is ConnectException, is SocketTimeoutException ->
        "No connection to the KRIKORA server. Check that the API is running and the server address in Profile is correct."
    is HttpException -> apiErrorMessage(this) ?: "The server answered with an error (${code()})."
    else -> message ?: "Something went wrong."
}

/** Reads error.message from the API error body: {"error":{"code":"...","message":"..."}} */
private fun apiErrorMessage(e: HttpException): String? {
    val raw = runCatching { e.response()?.errorBody()?.string() }.getOrNull() ?: return null
    val marker = "\"message\":"
    val idx = raw.indexOf(marker)
    if (idx < 0) return null
    val rest = raw.substring(idx + marker.length).trimStart()
    if (!rest.startsWith("\"")) return null
    val end = rest.indexOf('"', 1)
    if (end <= 1) return null
    return rest.substring(1, end).takeIf { it.isNotBlank() }
}
