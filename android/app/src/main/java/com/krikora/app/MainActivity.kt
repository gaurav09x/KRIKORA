package com.krikora.app

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.compose.runtime.getValue
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.krikora.app.feature.update.AppUpdateGate
import com.krikora.app.ui.KrikoraRoot
import com.krikora.app.ui.theme.KrikoraTheme

class MainActivity : ComponentActivity() {

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        val container = (application as KrikoraApp).container
        setContent {
            val themeMode by container.preferences.themeMode.collectAsStateWithLifecycle(initialValue = "system")
            KrikoraTheme(themeMode = themeMode) {
                AppUpdateGate(container)
                KrikoraRoot(container)
            }
        }
    }
}
