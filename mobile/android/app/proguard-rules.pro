# Keep Firebase & ML Kit ComponentRegistrar implementations and default constructors under R8 Full Mode.
# Without explicit `<init>()`, R8 full mode strips reflective constructors used by ComponentDiscovery,
# causing MlKitContext.get(...) to return null and crash ML Kit Subject/Selfie Segmentation in release builds.
-keep class * implements com.google.firebase.components.ComponentRegistrar {
    public <init>();
    public java.util.List getComponents();
}
-keep class com.google.firebase.components.** { *; }

# Keep ML Kit SDK, Subject Segmentation (GMS), Selfie Segmentation (bundled TFLite), and JNI bridges
-keep class com.google.mlkit.** { *; }
-keep class com.google.android.gms.internal.mlkit_** { *; }
-keep class com.google.android.gms.common.moduleinstall.** { *; }
-keep class org.tensorflow.** { *; }
-keep class com.google.android.libraries.vision.** { *; }
-keep class androidx.health.connect.** { *; }

-dontwarn org.tensorflow.**
-dontwarn com.google.mlkit.**
-dontwarn com.google.android.gms.internal.mlkit_**
