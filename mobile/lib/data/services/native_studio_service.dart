import 'package:flutter/services.dart';

class SegmentedPhotoResult {
  const SegmentedPhotoResult({
    required this.width,
    required this.height,
    required this.bgRgba,
    required this.fgMask,
    required this.subjectCoverage,
    this.maskWarning,
  });

  final int width;
  final int height;
  final Uint8List bgRgba;
  final Uint8List fgMask;
  final double subjectCoverage;
  final String? maskWarning;

  bool get hasUsableSubject => subjectCoverage >= 0.015;
}

/// Bridge to native Android Google ML Kit Subject Segmentation (`SubjectSegmenterBridge.kt`).
class NativeStudioService {
  static const MethodChannel _channel = MethodChannel('com.solis.solis_gts/studio');

  Future<SegmentedPhotoResult> segmentPhoto(String imagePath) async {
    final res = await _channel.invokeMethod<Map<dynamic, dynamic>>(
      'segmentPhoto',
      {'path': imagePath},
    );
    if (res == null || res['ok'] != true) {
      throw StateError((res?['error'] as String?) ?? 'Segmentation failed');
    }
    return SegmentedPhotoResult(
      width: (res['width'] as num).toInt(),
      height: (res['height'] as num).toInt(),
      bgRgba: res['bgRgba'] as Uint8List,
      fgMask: res['fgMask'] as Uint8List,
      subjectCoverage: (res['subjectCoverage'] as num?)?.toDouble() ?? 0.0,
      maskWarning: res['maskWarning'] as String?,
    );
  }
}
