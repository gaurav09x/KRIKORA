package com.krikora.app.core

import android.content.Context
import androidx.lifecycle.ViewModel
import androidx.lifecycle.ViewModelProvider
import androidx.room.Room
import com.krikora.app.core.db.KrikoraDatabase
import com.krikora.app.core.network.ApiProvider
import com.krikora.app.core.prefs.UserPreferences
import com.krikora.app.data.CricketRepository
import com.krikora.app.data.ExpansionRepository
import kotlinx.serialization.json.Json

/** Manual dependency container. No DI framework, low build risk, easy to test. */
class AppContainer(context: Context) {

    private val appContext = context.applicationContext

    val json: Json = Json {
        ignoreUnknownKeys = true
        coerceInputValues = true
        explicitNulls = false
    }

    val database: KrikoraDatabase = Room.databaseBuilder(appContext, KrikoraDatabase::class.java, "krikora-cache.db")
        .fallbackToDestructiveMigration()
        .build()

    val preferences: UserPreferences = UserPreferences(appContext)
    val apiProvider: ApiProvider = ApiProvider(preferences, json)
    val repository: CricketRepository = CricketRepository(apiProvider, database.cacheDao(), json)
    val expansionRepository: ExpansionRepository = ExpansionRepository(apiProvider, database.cacheDao(), json)

    fun <T : ViewModel> viewModelFactory(create: () -> T): ViewModelProvider.Factory =
        object : ViewModelProvider.Factory {
            @Suppress("UNCHECKED_CAST")
            override fun <VM : ViewModel> create(modelClass: Class<VM>): VM = create() as VM
        }
}
