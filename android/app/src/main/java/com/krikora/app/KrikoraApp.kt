package com.krikora.app

import android.app.Application
import com.krikora.app.core.AppContainer
import com.krikora.app.core.sync.SyncScheduler
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch

class KrikoraApp : Application() {

    lateinit var container: AppContainer
        private set

    override fun onCreate() {
        super.onCreate()
        container = AppContainer(this)
        SyncScheduler.schedule(this)
        // Run a one-time refresh in the background on start so the offline cache stays warm.
        CoroutineScope(Dispatchers.IO).launch {
            runCatching { container.repository.prefetchHome() }
        }
    }
}
