import 'dart:typed_data';

enum WatchfaceSource {
  customBundled,
  localImport,
  qcyStore,
  studioCreated,
}

class WatchfaceItem {
  const WatchfaceItem({
    required this.id,
    required this.snNo,
    required this.snNoHex,
    required this.name,
    required this.sizeBytes,
    required this.compressionMode,
    required this.source,
    this.isAnimated = false,
    this.originalSizeBytes,
    this.binAsset,
    this.previewAsset,
    this.localFilePath,
    this.previewFilePath,
    this.previewUrl,
    this.localBytes,
    this.previewRgba,
    this.previewWidth = 240,
    this.previewHeight = 280,
  });

  final String id;
  final int snNo;
  final String snNoHex;
  final String name;
  final int sizeBytes;
  final int compressionMode;
  final WatchfaceSource source;
  final bool isAnimated;
  final int? originalSizeBytes;
  final String? binAsset;
  final String? previewAsset;
  final String? localFilePath;
  final String? previewFilePath;
  final String? previewUrl;
  final Uint8List? localBytes;
  final Uint8List? previewRgba;
  final int previewWidth;
  final int previewHeight;

  bool get isCompressed => compressionMode == 2 || compressionMode == 3;
  double get sizeKiB => sizeBytes / 1024.0;

  int? get compressionSavingsPercent {
    final orig = originalSizeBytes;
    if (orig == null || orig <= 0 || sizeBytes >= orig) return null;
    return (((orig - sizeBytes) * 100.0) / orig).round();
  }

  factory WatchfaceItem.fromCatalogJson(Map<String, dynamic> json) {
    final snNo = (json['snNo'] as num).toInt();
    final animatedFlag = (json['isAnimated'] as bool?) ??
        (snNo >= 0x00F00011 && snNo <= 0x00F00015);
    return WatchfaceItem(
      id: json['id'] as String,
      snNo: snNo,
      snNoHex: json['snNoHex'] as String,
      name: json['name'] as String,
      sizeBytes: (json['sizeBytes'] as num).toInt(),
      compressionMode: (json['compressionMode'] as num?)?.toInt() ?? 2,
      source: WatchfaceSource.customBundled,
      isAnimated: animatedFlag,
      binAsset: json['binAsset'] as String?,
      previewAsset: json['previewAsset'] as String?,
    );
  }
}
