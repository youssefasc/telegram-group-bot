

import android.app.NotificationChannel
import android.app.NotificationManager
import android.content.ContentValues
import android.content.Intent
import android.net.Uri
import android.os.Build
import android.provider.MediaStore
import android.webkit.MimeTypeMap
import io.flutter.embedding.android.FlutterActivity
import io.flutter.embedding.engine.FlutterEngine
import io.flutter.plugin.common.MethodChannel
import java.io.File

class MainActivity : FlutterActivity() {
    override fun configureFlutterEngine(flutterEngine: FlutterEngine) {
        super.configureFlutterEngine(flutterEngine)
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            getSystemService(NotificationManager::class.java).createNotificationChannel(
                NotificationChannel("news", "إشعارات الكلية", NotificationManager.IMPORTANCE_HIGH))
        }
        MethodChannel(flutterEngine.dartExecutor.binaryMessenger, "folcu/files").setMethodCallHandler { call, result ->
            when (call.method) {
                "save" -> {
                    val path = call.argument<String>("path")!!
                    val name = call.argument<String>("name")!!
                    val ext = call.argument<String>("ext")!!
                    Thread {
                        val uri = try { save(path, name, ext) } catch (e: Exception) { null }
                        runOnUiThread { result.success(uri) }
                    }.start()
                }
                "open" -> result.success(try { open(Uri.parse(call.argument<String>("uri")!!)) } catch (e: Exception) { false })
                else -> result.notImplemented()
            }
        }
    }

    private fun save(path: String, name: String, ext: String): String? {
        if (Build.VERSION.SDK_INT < Build.VERSION_CODES.Q) return null
        val v = ContentValues().apply {
            put(MediaStore.Downloads.DISPLAY_NAME, name)
            put(MediaStore.Downloads.MIME_TYPE, MimeTypeMap.getSingleton().getMimeTypeFromExtension(ext) ?: "application/octet-stream")
            put(MediaStore.Downloads.IS_PENDING, 1)
        }
        val uri = contentResolver.insert(MediaStore.Downloads.EXTERNAL_CONTENT_URI, v) ?: return null
        try {
            contentResolver.openOutputStream(uri)!!.use { o -> File(path).inputStream().use { it.copyTo(o) } }
        } catch (e: Exception) {
            contentResolver.delete(uri, null, null)
            throw e
        }
        contentResolver.update(uri, ContentValues().apply { put(MediaStore.Downloads.IS_PENDING, 0) }, null, null)
        return uri.toString()
    }

    private fun open(uri: Uri): Boolean {
        contentResolver.openInputStream(uri)?.close() ?: return false
        startActivity(Intent(Intent.ACTION_VIEW).setDataAndType(uri, contentResolver.getType(uri))
            .addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION))
        return true
    }
}
