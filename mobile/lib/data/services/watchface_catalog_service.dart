import 'dart:convert';
import 'dart:io';

import 'package:flutter/services.dart';
import 'package:path/path.dart' as p;
import 'package:path_provider/path_provider.dart';

import '../../domain/models/watchface_item.dart';
import '../../domain/watchface/watchface_binary.dart';

class WatchfaceCatalogService {
  static const String catalogAssetPath = 'assets/watchfaces/catalog.json';

  Future<Directory?> getExternalWatchfacesDir() async {
    try {
      final base = await getExternalStorageDirectory();
      if (base == null) return null;
      final dir = Directory(p.join(base.path, 'watchfaces'));
      if (!dir.existsSync()) {
        dir.createSync(recursive: true);
      }
      return dir;
    } catch (_) {
      return null;
    }
  }

  Future<List<WatchfaceItem>> loadBundledWatchfaces() async {
    final raw = await rootBundle.loadString(catalogAssetPath);
    final decoded = jsonDecode(raw) as Map<String, dynamic>;
    final list = (decoded['watchfaces'] as List<dynamic>? ?? const []);
    final items = list
        .map((item) => WatchfaceItem.fromCatalogJson(item as Map<String, dynamic>))
        .toList();

    final externalItems = await _loadExternalWatchfaces();
    if (externalItems.isEmpty) {
      return items;
    }

    // External entries override bundled ones with the same snNo; new snNo entries append cleanly.
    final bySn = <int, WatchfaceItem>{for (final w in items) w.snNo: w};
    final order = <int>[for (final w in items) w.snNo];
    for (final ext in externalItems) {
      if (!bySn.containsKey(ext.snNo)) {
        order.add(ext.snNo);
      }
      bySn[ext.snNo] = ext;
    }
    return [for (final sn in order) bySn[sn]!];
  }

  Future<List<WatchfaceItem>> _loadExternalWatchfaces() async {
    final dir = await getExternalWatchfacesDir();
    if (dir == null || !dir.existsSync()) return const [];

    final result = <WatchfaceItem>[];
    final seenBins = <String>{};

    final extCatalogFile = File(p.join(dir.path, 'catalog.json'));
    if (extCatalogFile.existsSync()) {
      try {
        final decoded = jsonDecode(await extCatalogFile.readAsString()) as Map<String, dynamic>;
        final list = (decoded['watchfaces'] as List<dynamic>? ?? const []);
        for (final entry in list) {
          final map = entry as Map<String, dynamic>;
          final binName = (map['binFile'] as String?) ?? p.basename((map['binAsset'] as String?) ?? '');
          if (binName.isEmpty) continue;
          final binFile = File(p.join(dir.path, binName));
          if (!binFile.existsSync()) continue;
          seenBins.add(binName.toLowerCase());

          final prevName = (map['previewFile'] as String?) ?? p.basename((map['previewAsset'] as String?) ?? '');
          final prevFile = prevName.isNotEmpty ? File(p.join(dir.path, prevName)) : null;
          final snNo = (map['snNo'] as num).toInt();
          final animatedFlag = (map['isAnimated'] as bool?) ??
              (snNo >= 0x00F00011 && snNo <= 0x00F00015);
          result.add(
            WatchfaceItem(
              id: (map['id'] as String?) ?? 'ext_${snNo.toRadixString(16)}',
              snNo: snNo,
              snNoHex: (map['snNoHex'] as String?) ??
                  '0x${snNo.toRadixString(16).toUpperCase().padLeft(8, '0')}',
              name: (map['name'] as String?) ?? p.basenameWithoutExtension(binName),
              sizeBytes: binFile.lengthSync(),
              compressionMode: (map['compressionMode'] as num?)?.toInt() ?? 2,
              source: WatchfaceSource.customBundled,
              isAnimated: animatedFlag,
              localFilePath: binFile.path,
              previewFilePath: (prevFile != null && prevFile.existsSync()) ? prevFile.path : null,
            ),
          );
        }
      } catch (_) {
        // Fall through to loose .bin scan below.
      }
    }

    // Also pick up any loose .bin files dropped directly into the external watchfaces directory.
    try {
      for (final entity in dir.listSync()) {
        if (entity is! File) continue;
        final name = p.basename(entity.path);
        if (!name.toLowerCase().endsWith('.bin')) continue;
        if (seenBins.contains(name.toLowerCase())) continue;
        try {
          final bytes = await entity.readAsBytes();
          final validated = WatchfaceBinary.validate(bytes);
          final header = validated.header;
          if (!validated.isValid || header == null) continue;
          final stem = p.basenameWithoutExtension(name);
          final pngFile = File(p.join(dir.path, '$stem.png'));
          final prev = (!pngFile.existsSync()) ? WatchfaceBinary.extractPreviewRgba(bytes) : null;
          result.add(
            WatchfaceItem(
              id: 'ext_${header.snNo.toRadixString(16)}_$stem',
              snNo: header.snNo,
              snNoHex: header.snNoHex,
              name: stem.replaceAll('_', ' '),
              sizeBytes: bytes.length,
              compressionMode: header.compressionMode,
              source: WatchfaceSource.customBundled,
              localFilePath: entity.path,
              previewFilePath: pngFile.existsSync() ? pngFile.path : null,
              previewRgba: prev?.rgbaBytes,
              previewWidth: prev?.width ?? 240,
              previewHeight: prev?.height ?? 280,
            ),
          );
        } catch (_) {
          // Ignore malformed non-watchface binaries.
        }
      }
    } catch (_) {}

    return result;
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
