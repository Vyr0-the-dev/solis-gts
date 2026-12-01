import 'dart:convert';
import 'dart:io';

import 'package:flutter/services.dart';

import '../../domain/models/watchface_item.dart';

class WatchfaceCatalogService {
  static const String catalogAssetPath = 'assets/watchfaces/catalog.json';

  Future<List<WatchfaceItem>> loadBundledWatchfaces() async {
    final raw = await rootBundle.loadString(catalogAssetPath);
    final decoded = jsonDecode(raw) as Map<String, dynamic>;
    final list = (decoded['watchfaces'] as List<dynamic>? ?? const []);
    return list
        .map((item) => WatchfaceItem.fromCatalogJson(item as Map<String, dynamic>))
        .toList();
  }

  Future<Uint8List> loadWatchfaceBytes(WatchfaceItem item) async {
    if (item.localBytes != null) {
      return item.localBytes!;
    }
    if (item.localFilePath != null && item.localFilePath!.isNotEmpty) {
      final file = File(item.localFilePath!);
      if (file.existsSync()) {
        return file.readAsBytes();
      }
    }
    final asset = item.binAsset;
    if (asset == null) {
      throw StateError('Watchface ${item.name} has no binary bytes, file, or asset');
    }
    final byteData = await rootBundle.load(asset);
    return byteData.buffer.asUint8List(byteData.offsetInBytes, byteData.lengthInBytes);
  }
}
