import 'dart:convert';
import 'dart:io';

import 'package:flutter/foundation.dart';
import 'package:http/http.dart' as http;
import 'package:path/path.dart' as p;
import 'package:path_provider/path_provider.dart';

import '../../domain/models/qcy_store_models.dart';
import '../../domain/models/watchface_item.dart';
import '../../domain/watchface/rle_codec.dart';
import '../../domain/watchface/watchface_binary.dart';

class _RleCompressResult {
  const _RleCompressResult({
    required this.bytes,
    required this.originalSize,
    required this.snNo,
    required this.snNoHex,
    required this.compressionMode,
  });

  final Uint8List bytes;
  final int originalSize;
  final int snNo;
  final String snNoHex;
  final int compressionMode;
}

/// Top-level Isolate worker that validates an official QCY `.bin` and auto-compresses
/// raw watchfaces into hardware RLE (`header[19]=2`) for 3x-4x faster BLE uploads.
_RleCompressResult _validateAndAutoCompressWatchface(Uint8List rawBytes) {
  final initial = WatchfaceBinary.validate(rawBytes);
  if (!initial.isValid) {
    throw FormatException('Invalid official watchface binary: ${initial.errors.join("; ")}');
  }
  final origHeader = initial.header!;
  if (origHeader.isCompressed) {
    return _RleCompressResult(
      bytes: rawBytes,
      originalSize: rawBytes.length,
      snNo: origHeader.snNo,
      snNoHex: origHeader.snNoHex,
      compressionMode: origHeader.compressionMode,
    );
  }

  final compressed = RleCodec.compressWatchfaceBin(rawBytes, compressionMode: 2);
  final check = WatchfaceBinary.validate(compressed);
  if (check.isValid && compressed.length < rawBytes.length) {
    final h = check.header!;
    return _RleCompressResult(
      bytes: compressed,
      originalSize: rawBytes.length,
      snNo: h.snNo,
      snNoHex: h.snNoHex,
      compressionMode: h.compressionMode,
    );
  }

  return _RleCompressResult(
    bytes: rawBytes,
    originalSize: rawBytes.length,
    snNo: origHeader.snNo,
    snNoHex: origHeader.snNoHex,
    compressionMode: origHeader.compressionMode,
  );
}

/// Anonymous official QCY Watch GTS (`modelId=35572`) watchface store client.
/// Uses `user/touristMode` guest JWT — zero QCY account or tracking required.
class QcyStoreService {
  QcyStoreService({http.Client? client}) : _client = client ?? http.Client();

  static const String authBase = 'https://appcontent.qcy.com/';
  static const String watchApiBase = 'https://api.watch.qcy.com/';
  static const String modelId = '35572';

  final http.Client _client;
  String? _guestToken;

  Map<String, String> _headers({
    String? token,
    String userAgent = 'Android-XT-Water-Phone',
  }) {
    return {
      'User-Agent': userAgent,
      'lang': 'en',
      'country': 'US',
      'sys_': 'android',
      'app_version': '4.0.7_715',
      if (token != null) 'Authorization': 'Bearer $token',
    };
  }

  Future<Directory> _cacheDir() async {
    final docs = await getApplicationDocumentsDirectory();
    final dir = Directory(p.join(docs.path, 'qcy_store_cache'));
    if (!dir.existsSync()) {
      dir.createSync(recursive: true);
    }
    return dir;
  }

  /// Strictly read-only firmware version query against official QCY backend (`public/getFirmwareVersion`).
  /// Never downloads or flashes firmware (RealSil single-bank DFU remains permanently blocked).
  Future<Map<String, dynamic>> checkLatestFirmwareVersion(String currentVersion) async {
    final tokenRes = await _client
        .get(Uri.parse('${authBase}user/touristMode'), headers: _headers(userAgent: 'okhttp/4.9.0'))
        .timeout(const Duration(seconds: 10));
    if (tokenRes.statusCode != 200) {
      throw StateError('Guest auth HTTP ${tokenRes.statusCode}');
    }
    final tokenJson = jsonDecode(tokenRes.body) as Map<String, dynamic>;
    final token = (tokenJson['data'] as String?) ?? '';
    final uri = Uri.parse(
      '${watchApiBase}public/getFirmwareVersion'
      '?flagId=&modelId=$modelId&type=2&currentVersion=${Uri.encodeQueryComponent(currentVersion)}&versionName=QCY%20Watch%20GTS',
    );
    final res = await _client.get(uri, headers: _headers(token: token)).timeout(const Duration(seconds: 10));
    if (res.statusCode != 200) {
      throw StateError('Firmware check HTTP ${res.statusCode}');
    }
    final parsed = jsonDecode(res.body) as Map<String, dynamic>;
    final data = parsed['data'];
    if (data is Map<String, dynamic>) {
      return {
        'ok': true,
        'currentVersion': currentVersion,
        'latestVersion': data['version'] ?? data['firmwareVersion'] ?? currentVersion,
        'hasUpdate': data['version'] != null && data['version'] != currentVersion,
        'notes': data['updateContent'] ?? data['description'] ?? '',
      };
    }
    return {
      'ok': true,
      'currentVersion': currentVersion,
      'latestVersion': currentVersion,
      'hasUpdate': false,
      'notes': '',
    };
  }

  Future<String> _ensureGuestToken({bool forceRefresh = false}) async {
    if (_guestToken != null && !forceRefresh) return _guestToken!;
    final uri = Uri.parse('${authBase}user/touristMode');
    final resp = await _client
        .get(uri, headers: _headers(userAgent: 'okhttp/4.9.0'))
        .timeout(const Duration(seconds: 20));
    if (resp.statusCode != 200) {
      throw HttpException('QCY touristMode failed (HTTP ${resp.statusCode})');
    }
    final decoded = jsonDecode(resp.body) as Map<String, dynamic>;
    final data = decoded['data'];
    final token = data is Map<String, dynamic> ? data['token']?.toString() : null;
    if (token == null || token.isEmpty) {
      throw const FormatException('Guest token missing in touristMode response');
    }
    _guestToken = token;
    return token;
  }

  Future<QcyStoreCatalog?> loadCachedCatalog() async {
    try {
      final dir = await _cacheDir();
      final file = File(p.join(dir.path, 'catalog_$modelId.json'));
      if (!file.existsSync()) return null;
      final decoded = jsonDecode(await file.readAsString()) as Map<String, dynamic>;
      return QcyStoreCatalog.fromJson(decoded);
    } catch (_) {
      return null;
    }
  }

  /// Fetches the live 110+ official QCY Watch GTS catalog via anonymous `touristMode`
  /// and caches it locally for instant future opens.
  Future<QcyStoreCatalog> fetchLiveCatalog({bool forceRefresh = false}) async {
    if (!forceRefresh) {
      final cached = await loadCachedCatalog();
      if (cached != null &&
          cached.dials.isNotEmpty &&
          DateTime.now().difference(cached.fetchedAt) < const Duration(hours: 12)) {
        return cached;
      }
    }

    var token = await _ensureGuestToken(forceRefresh: forceRefresh);
    var styles = await _fetchStyles(token);
    if (styles == null) {
      token = await _ensureGuestToken(forceRefresh: true);
      styles = await _fetchStyles(token) ?? const [];
    }

    final dials = await _fetchAllDials(token);
    final catalog = QcyStoreCatalog(
      styles: styles,
      dials: dials,
      fetchedAt: DateTime.now(),
    );

    final dir = await _cacheDir();
    final cacheFile = File(p.join(dir.path, 'catalog_$modelId.json'));
    await cacheFile.writeAsString(jsonEncode(catalog.toJson()));
    return catalog;
  }

  Future<List<QcyStoreStyle>?> _fetchStyles(String token) async {
    final uri = Uri.parse('${watchApiBase}userWatch/getStyleNameList?lang=en');
    final resp = await _client
        .get(uri, headers: _headers(token: token))
        .timeout(const Duration(seconds: 20));
    if (resp.statusCode == 401) return null;
    if (resp.statusCode != 200) {
      throw HttpException('getStyleNameList failed (HTTP ${resp.statusCode})');
    }
    final decoded = jsonDecode(resp.body) as Map<String, dynamic>;
    final raw = decoded['data'];
    if (raw is! List) return const [];
    return raw
        .whereType<Map<String, dynamic>>()
        .map(QcyStoreStyle.fromJson)
        .toList();
  }

  Future<List<QcyStoreDial>> _fetchAllDials(String token) async {
    final all = <QcyStoreDial>[];
    final seenIds = <int>{};
    var pageNum = 1;
    const pageSize = 30;
    var total = 9999;

    while (all.length < total && pageNum <= 10) {
      final uri = Uri.parse(
        '${watchApiBase}userWatch/getWatchDialListByType'
        '?modelId=$modelId&styleType=0&pageSize=$pageSize&pageNum=$pageNum&lang=en',
      );
      final resp = await _client
          .get(uri, headers: _headers(token: token))
          .timeout(const Duration(seconds: 25));
      if (resp.statusCode != 200) {
        throw HttpException('getWatchDialListByType page $pageNum failed (HTTP ${resp.statusCode})');
      }
      final decoded = jsonDecode(resp.body) as Map<String, dynamic>;
      final rows = decoded['rows'];
      if (rows is! List || rows.isEmpty) break;
      total = (decoded['total'] as num?)?.toInt() ?? rows.length;
      for (final r in rows) {
        if (r is Map<String, dynamic>) {
          final dial = QcyStoreDial.fromJson(r);
          if (dial.binUrl.isNotEmpty && seenIds.add(dial.id)) {
            all.add(dial);
          }
        }
      }
      pageNum++;
    }
    return all;
  }

  /// Downloads [dial] (using local cache if already downloaded), validates it,
  /// and auto-compresses raw QCY binaries via hardware RLE (`header[19]=2`) in an Isolate.
  Future<WatchfaceItem> prepareWatchfaceForUpload(QcyStoreDial dial) async {
    final dir = await _cacheDir();
    final rawFile = File(p.join(dir.path, 'raw_${dial.id}.bin'));

    Uint8List rawBytes;
    if (rawFile.existsSync() && rawFile.lengthSync() > 26) {
      rawBytes = await rawFile.readAsBytes();
    } else {
      final resp = await _client
          .get(Uri.parse(dial.binUrl), headers: _headers())
          .timeout(const Duration(seconds: 35));
      if (resp.statusCode != 200 || resp.bodyBytes.length < 26) {
        throw HttpException('Failed to download ${dial.name} (HTTP ${resp.statusCode})');
      }
      rawBytes = resp.bodyBytes;
      await rawFile.writeAsBytes(rawBytes, flush: true);
    }

    final result = await compute(_validateAndAutoCompressWatchface, rawBytes);
    final rleFile = File(p.join(dir.path, 'rle_${dial.id}.bin'));
    await rleFile.writeAsBytes(result.bytes, flush: true);

    return WatchfaceItem(
      id: 'qcy_${dial.id}',
      snNo: result.snNo,
      snNoHex: result.snNoHex,
      name: dial.name,
      sizeBytes: result.bytes.length,
      originalSizeBytes: result.originalSize,
      compressionMode: result.compressionMode,
      source: WatchfaceSource.qcyStore,
      localFilePath: rleFile.path,
      previewUrl: dial.previewUrl,
      localBytes: result.bytes,
    );
  }
}
