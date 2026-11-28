import 'package:firebase_core/firebase_core.dart' show FirebaseOptions;
import 'package:flutter/foundation.dart'
    show defaultTargetPlatform, kIsWeb, TargetPlatform;

class DefaultFirebaseOptions {
  static FirebaseOptions get currentPlatform {
    if (kIsWeb) {
      return web;
    }
    switch (defaultTargetPlatform) {
      case TargetPlatform.android:
        return android;
      case TargetPlatform.iOS:
        return ios;
      case TargetPlatform.macOS:
        return macos;
      case TargetPlatform.windows:
        return windows;
      default:
        throw UnsupportedError(
          'DefaultFirebaseOptions are not supported for this platform.',
        );
    }
  }

  static const FirebaseOptions android = FirebaseOptions(
    apiKey: 'AIzaSyBzM7Ms1Te2pCLg1lRR4m3HDcRPrDDRj2A',
    appId: '1:487571832111:android:b94968a0b119aa952df5da',
    messagingSenderId: '487571832111',
    projectId: 'vidyut-vaani-app-2026',
    storageBucket: 'vidyut-vaani-app-2026.firebasestorage.app',
  );

  // Fallback options using the same project config; register platform-specific
  // apps in Firebase Console if targeting Web/iOS/Desktop builds.
  static const FirebaseOptions web = android;
  static const FirebaseOptions ios = android;
  static const FirebaseOptions macos = android;
  static const FirebaseOptions windows = android;
}
