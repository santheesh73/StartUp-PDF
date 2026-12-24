package com.startuppdf.mobile

import android.content.Intent
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.provider.OpenableColumns
import io.flutter.embedding.android.FlutterActivity
import io.flutter.embedding.engine.FlutterEngine
import io.flutter.plugin.common.MethodChannel
import java.io.File
import java.util.concurrent.Executors

/** Takes PDF files that another app opens with this app, or shares with it. */
class MainActivity : FlutterActivity() {
    private val worker = Executors.newSingleThreadExecutor()
    private val waiting = mutableListOf<String>()
    private var channel: MethodChannel? = null

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        // After a rotation, Android delivers the same intent again
        if (savedInstanceState == null) {
            worker.execute { folder().deleteRecursively() }
            receive(intent)
        }
    }

    override fun configureFlutterEngine(flutterEngine: FlutterEngine) {
        super.configureFlutterEngine(flutterEngine)
        channel = MethodChannel(
            flutterEngine.dartExecutor.binaryMessenger,
            "com.startuppdf.mobile/shared",
        ).apply {
            setMethodCallHandler { call, result ->
                if (call.method == "take") {
                    result.success(waiting.toList())
                    waiting.clear()
                } else {
                    result.notImplemented()
                }
            }
        }
    }

    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        receive(intent)
    }

    override fun onDestroy() {
        worker.shutdown()
        super.onDestroy()
    }

    private fun folder() = File(cacheDir, "received")

    private fun receive(intent: Intent) {
        val uris = when (intent.action) {
            Intent.ACTION_VIEW -> listOfNotNull(intent.data)
            Intent.ACTION_SEND -> listOfNotNull(stream(intent))
            Intent.ACTION_SEND_MULTIPLE -> streams(intent)
            else -> emptyList()
        }
        // Only files that the other app hands over, never a path that it names
        val content = uris.filter { it.scheme == "content" }
        if (content.isEmpty()) return
        worker.execute {
            val paths = content.mapNotNull(::copy)
            runOnUiThread {
                waiting.addAll(paths)
                if (paths.isNotEmpty()) channel?.invokeMethod("received", null)
            }
        }
    }

    @Suppress("DEPRECATION")
    private fun stream(intent: Intent): Uri? =
        if (Build.VERSION.SDK_INT >= 33) {
            intent.getParcelableExtra(Intent.EXTRA_STREAM, Uri::class.java)
        } else {
            intent.getParcelableExtra(Intent.EXTRA_STREAM)
        }

    @Suppress("DEPRECATION")
    private fun streams(intent: Intent): List<Uri> =
        if (Build.VERSION.SDK_INT >= 33) {
            intent.getParcelableArrayListExtra(Intent.EXTRA_STREAM, Uri::class.java)
        } else {
            intent.getParcelableArrayListExtra(Intent.EXTRA_STREAM)
        }.orEmpty()

    /** Copy a file into the private folder of the app. Returns null if it cannot be read. */
    private fun copy(uri: Uri): String? {
        val target = File(folder(), "${System.nanoTime()}/${safeName(uri)}")
        return try {
            target.parentFile?.mkdirs()
            contentResolver.openInputStream(uri)?.use { input ->
                target.outputStream().use { output -> input.copyTo(output) }
            } ?: return null
            target.path
        } catch (_: Exception) {
            target.delete()
            null
        }
    }

    /** The name comes from another app, so it must not lead out of the folder. */
    private fun safeName(uri: Uri): String {
        val given = try {
            contentResolver.query(uri, arrayOf(OpenableColumns.DISPLAY_NAME), null, null, null)
                ?.use { if (it.moveToFirst()) it.getString(0) else null }
        } catch (_: Exception) {
            null
        }
        val name = given.orEmpty()
            .replace(Regex("[\\p{Cntrl}/\\\\:*?\"<>|]"), "_")
            .trim('.', ' ')
            .removeSuffix(".pdf")
            .take(60)
        return "${name.ifEmpty { "document" }}.pdf"
    }
}
