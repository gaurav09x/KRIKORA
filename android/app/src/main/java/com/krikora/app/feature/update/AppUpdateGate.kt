package com.krikora.app.feature.update

import android.content.Context
import android.content.Intent
import android.net.Uri
import android.provider.Settings
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.unit.dp
import androidx.core.content.FileProvider
import androidx.lifecycle.ViewModel
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewModelScope
import androidx.lifecycle.viewmodel.compose.viewModel
import com.krikora.app.core.AppContainer
import com.krikora.app.core.network.AppRelease
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import okhttp3.OkHttpClient
import okhttp3.Request
import java.io.File
import java.security.MessageDigest
import java.util.concurrent.TimeUnit

data class AppUpdateState(
    val release: AppRelease? = null,
    val checking: Boolean = true,
    val downloading: Boolean = false,
    val progress: Int = 0,
    val message: String? = null,
    val readyApk: File? = null,
)

/**
 * In-app update check. On start the app asks the server for the latest release
 * (`GET /api/v1/app/release`). If the server has a newer version_code and the APK
 * is available, a dialog offers to download it and open the Android installer.
 * Android always asks the user to confirm the install.
 */
class AppUpdateViewModel(private val container: AppContainer, private val appContext: Context) : ViewModel() {

    private val _state = MutableStateFlow(AppUpdateState())
    val state: StateFlow<AppUpdateState> = _state

    private val http = OkHttpClient.Builder()
        .connectTimeout(15, TimeUnit.SECONDS)
        .readTimeout(90, TimeUnit.SECONDS)
        .build()

    private fun installedVersionCode(): Long = try {
        val info = appContext.packageManager.getPackageInfo(appContext.packageName, 0)
        if (android.os.Build.VERSION.SDK_INT >= 28) info.longVersionCode
        else @Suppress("DEPRECATION") info.versionCode.toLong()
    } catch (_: Exception) {
        0L
    }

    fun check() {
        if (_state.value.checking && _state.value.release != null) return
        _state.value = _state.value.copy(checking = true, message = null)
        viewModelScope.launch {
            val release = runCatching { container.repository.appRelease() }.getOrNull()
            val current = installedVersionCode()
            val newer = release != null && release.versionCode > current && release.downloadAvailable && release.downloadPath.isNotBlank()
            _state.value = _state.value.copy(
                release = if (newer) release else null,
                checking = false,
            )
        }
    }

    fun dismiss() {
        if (_state.value.downloading) return
        _state.value = _state.value.copy(release = null, message = null)
    }

    fun downloadAndInstall() {
        val release = _state.value.release ?: return
        if (_state.value.downloading) return
        val ready = _state.value.readyApk
        if (ready != null) {
            val err = installApk(appContext, ready)
            if (err != null) _state.value = _state.value.copy(message = err)
            return
        }
        _state.value = _state.value.copy(downloading = true, progress = 0, message = null)
        viewModelScope.launch {
            val result = runCatching { download(release) }
            val file = result.getOrNull()
            if (file == null) {
                _state.value = _state.value.copy(
                    downloading = false,
                    message = "Download failed. Check your network and try again.",
                )
                return@launch
            }
            _state.value = _state.value.copy(downloading = false, progress = 100, readyApk = file)
            val err = installApk(appContext, file)
            if (err != null) _state.value = _state.value.copy(message = err)
        }
    }

    private suspend fun download(release: AppRelease): File {
        val base = container.apiProvider.currentBaseUrl().trim().trimEnd('/')
        val path = release.downloadPath.trim()
        val url = if (path.startsWith("http://") || path.startsWith("https://")) path else base + "/" + path.trimStart('/')
        val dir = File(appContext.filesDir, "updates").apply { mkdirs() }
        val part = File(dir, "krikora-update.apk.part")
        val out = File(dir, "krikora-update.apk")
        val request = Request.Builder().url(url).header("ngrok-skip-browser-warning", "true").build()
        http.newCall(request).execute().use { response ->
            if (!response.isSuccessful) throw IllegalStateException("HTTP ${response.code}")
            val body = response.body ?: throw IllegalStateException("Empty response")
            val total = body.contentLength()
            var done = 0L
            body.byteStream().use { input ->
                part.outputStream().use { output ->
                    val buf = ByteArray(64 * 1024)
                    while (true) {
                        val n = input.read(buf)
                        if (n < 0) break
                        output.write(buf, 0, n)
                        done += n
                        if (total > 0) {
                            val pct = ((done * 100) / total).toInt().coerceIn(0, 100)
                            _state.value = _state.value.copy(progress = pct)
                        }
                    }
                }
            }
        }
        if (release.sha256.isNotBlank() && !release.sha256.equals(sha256(part), ignoreCase = true)) {
            part.delete()
            throw IllegalStateException("Checksum mismatch")
        }
        if (out.exists()) out.delete()
        if (!part.renameTo(out)) throw IllegalStateException("Could not save the update file")
        return out
    }

    private fun installApk(context: Context, file: File): String? {
        return try {
            if (android.os.Build.VERSION.SDK_INT >= 26 && !context.packageManager.canRequestPackageInstalls()) {
                val settings = Intent(
                    Settings.ACTION_MANAGE_UNKNOWN_APP_SOURCES,
                    Uri.parse("package:${context.packageName}"),
                ).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
                context.startActivity(settings)
                return "Allow installs from KRIKORA in Settings, then come back and tap Install."
            }
            val uri = FileProvider.getUriForFile(context, "${context.packageName}.fileprovider", file)
            val intent = Intent(Intent.ACTION_VIEW).apply {
                setDataAndType(uri, "application/vnd.android.package-archive")
                addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
                addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
            }
            context.startActivity(intent)
            null
        } catch (e: Exception) {
            "Could not open the installer: ${e.message}"
        }
    }

    private fun sha256(file: File): String {
        val digest = MessageDigest.getInstance("SHA-256")
        file.inputStream().use { input ->
            val buf = ByteArray(64 * 1024)
            while (true) {
                val n = input.read(buf)
                if (n < 0) break
                digest.update(buf, 0, n)
            }
        }
        return digest.digest().joinToString("") { "%02x".format(it) }
    }
}

@Composable
fun AppUpdateGate(container: AppContainer) {
    val context = LocalContext.current
    val vm: AppUpdateViewModel = viewModel(
        factory = container.viewModelFactory { AppUpdateViewModel(container, context.applicationContext) },
    )
    val state by vm.state.collectAsStateWithLifecycle()
    LaunchedEffect(Unit) { vm.check() }
    val release = state.release ?: return

    AlertDialog(
        onDismissRequest = { vm.dismiss() },
        title = { Text("Update available") },
        text = {
            Column {
                Text(
                    text = "KRIKORA ${release.versionName} is ready.",
                    style = MaterialTheme.typography.bodyMedium,
                )
                if (release.notes.isNotBlank()) {
                    Spacer(Modifier.height(8.dp))
                    Text(
                        text = release.notes,
                        style = MaterialTheme.typography.bodySmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                    )
                }
                if (state.downloading) {
                    Spacer(Modifier.height(14.dp))
                    LinearProgressIndicator(
                        progress = { state.progress / 100f },
                        modifier = Modifier.fillMaxWidth(),
                    )
                    Spacer(Modifier.height(6.dp))
                    Text(
                        text = "Downloading ${state.progress}%",
                        style = MaterialTheme.typography.bodySmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                    )
                }
                val msg = state.message
                if (!msg.isNullOrBlank()) {
                    Spacer(Modifier.height(10.dp))
                    Text(
                        text = msg,
                        style = MaterialTheme.typography.bodySmall,
                        color = MaterialTheme.colorScheme.error,
                    )
                }
            }
        },
        confirmButton = {
            TextButton(onClick = { vm.downloadAndInstall() }, enabled = !state.downloading) {
                Text(if (state.readyApk != null) "Install" else "Update now")
            }
        },
        dismissButton = {
            TextButton(onClick = { vm.dismiss() }, enabled = !state.downloading) {
                Text("Later")
            }
        },
    )
}
