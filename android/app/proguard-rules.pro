# Keep kotlinx.serialization generated serializers
-keepattributes *Annotation*, InnerClasses
-dontnote kotlinx.serialization.**
-keepclassmembers class com.krikora.app.core.network.** {
    *** Companion;
}
-keepclasseswithmembers class com.krikora.app.core.network.** {
    kotlinx.serialization.KSerializer serializer(...);
}
