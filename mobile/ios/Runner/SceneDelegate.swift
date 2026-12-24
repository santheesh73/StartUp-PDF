import Flutter
import UIKit

/// Takes PDF files that another app opens with this app, or shares with it.
class SceneDelegate: FlutterSceneDelegate {
  private var waiting: [String] = []
  private var channel: FlutterMethodChannel?

  override func scene(
    _ scene: UIScene,
    willConnectTo session: UISceneSession,
    options connectionOptions: UIScene.ConnectionOptions
  ) {
    super.scene(scene, willConnectTo: session, options: connectionOptions)
    if let controller = window?.rootViewController as? FlutterViewController {
      let channel = FlutterMethodChannel(
        name: "com.startuppdf.mobile/shared", binaryMessenger: controller.binaryMessenger)
      channel.setMethodCallHandler { [weak self] call, result in
        guard call.method == "take", let self else { return result(FlutterMethodNotImplemented) }
        result(self.waiting)
        self.waiting = []
      }
      self.channel = channel
    }
    receive(connectionOptions.urlContexts)
  }

  override func scene(_ scene: UIScene, openURLContexts URLContexts: Set<UIOpenURLContext>) {
    super.scene(scene, openURLContexts: URLContexts)
    receive(URLContexts)
  }

  /// iOS puts these files into the Inbox of the app, so they are copies already.
  private func receive(_ contexts: Set<UIOpenURLContext>) {
    let paths = contexts.map(\.url).filter { $0.isFileURL }.map(\.path)
    guard !paths.isEmpty else { return }
    waiting += paths
    channel?.invokeMethod("received", arguments: nil)
  }
}
