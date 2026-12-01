import 'dart:typed_data';

import 'crc32.dart';
import 'rle_codec.dart';

class WatchfaceHeader {
  const WatchfaceHeader({
    required this.snNo,
    required this.payloadSize,
    required this.crc32,
    required this.width,
    required this.height,
    required this.screenType,
    required this.hasBg,
    required this.isValid,
    required this.compressionMode,
  });

  final int snNo;
  final int payloadSize;
  final int crc32;
  final int width;
  final int height;
  final int screenType;
  final int hasBg;
  final int isValid;
  final int compressionMode;

  bool get isCompressed => compressionMode == 2 || compressionMode == 3;
  String get snNoHex => '0x${snNo.toRadixString(16).toUpperCase().padLeft(8, '0')}';
}

class WatchfaceEntry {
  const WatchfaceEntry({
    required this.typeId,
    required this.width,
    required this.picStartAddr,
    required this.height,
    required this.x,
    required this.y,
    required this.animationTime,
    required this.animationCnt,
  });

  final int typeId;
  final int width;
  final int picStartAddr;
  final int height;
  final int x;
  final int y;
  final int animationTime;
  final int animationCnt;

  int get effectiveFrames => animationCnt > 0 ? animationCnt : 1;
}

class WatchfaceValidationResult {
  const WatchfaceValidationResult({
    required this.header,
    required this.entries,
    required this.errors,
    required this.warnings,
    required this.fileSizeBytes,
  });

  final WatchfaceHeader? header;
  final List<WatchfaceEntry> entries;
  final List<String> errors;
  final List<String> warnings;
  final int fileSizeBytes;

  bool get isValid => errors.isEmpty && header != null;
}

class DecodedPreviewImage {
  const DecodedPreviewImage({
    required this.width,
    required this.height,
    required this.rgbaBytes,
  });

  final int width;
  final int height;
  final Uint8List rgbaBytes;
}

/// Validates and inspects QCY Watch GTS (`WA22GTSA` / `RH303LDV002985`) `.bin` containers
/// against every firmware contract before allowing BLE transmission.
class WatchfaceBinary {
  static const int expectedWidth = 240;
  static const int expectedHeight = 280;
  static const int maxFileSize = 1048576; // 1 MiB hardware limit
  static const int maxSprites = 34; // Firmware 0x04A7A4 `cmp r5, #0x21`

  static const Set<int> numeric14FrameTypes = {
    4, 5, 6, 11, 13, 19, 21, 25, 27, 30, 33, 47,
    35, 36, 37, 38, 39, 40, 41, 42, 43, 44, 45, 46,
    57, 58, 59, 60, 61, 62,
  };

  static WatchfaceValidationResult validate(Uint8List data) {
    final errors = <String>[];
    final warnings = <String>[];

    if (data.length < RleCodec.headerSize + RleCodec.separatorSize) {
      return WatchfaceValidationResult(
        header: null,
        entries: const [],
        errors: ['File too small (${data.length} B < 26 B minimum)'],
        warnings: const [],
        fileSizeBytes: data.length,
      );
    }

    if (data.length > maxFileSize) {
      errors.add('File size ${data.length} B exceeds 1 MiB hardware limit ($maxFileSize B)');
    }

    final view = ByteData.sublistView(data);
    final header = WatchfaceHeader(
      snNo: view.getUint32(0, Endian.little),
      payloadSize: view.getUint32(4, Endian.little),
      crc32: view.getUint32(8, Endian.little),
      width: view.getUint16(12, Endian.little),
      height: view.getUint16(14, Endian.little),
      screenType: data[16],
      hasBg: data[17],
      isValid: data[18],
      compressionMode: data[19],
    );

    if (header.width != expectedWidth || header.height != expectedHeight) {
      errors.add('Unsupported resolution ${header.width}x${header.height} (expected 240x280)');
    }
    if (header.payloadSize != data.length - RleCodec.headerSize) {
      errors.add(
        'payload_size mismatch: header=${header.payloadSize}, actual=${data.length - RleCodec.headerSize}',
      );
    }
    final actualCrc = Crc32.compute(data, RleCodec.headerSize);
    if (actualCrc != header.crc32) {
      errors.add(
        'CRC32 mismatch: header=0x${header.crc32.toRadixString(16)}, actual=0x${actualCrc.toRadixString(16)}',
      );
    }
    if (header.hasBg != 1) {
      warnings.add('has_bg is ${header.hasBg} (official GTS dials always set 1)');
    }

    final entries = <WatchfaceEntry>[];
    var offset = RleCodec.headerSize;
    var previousType = -1;
    var sawTerminator = false;

    while (offset + RleCodec.entrySize <= data.length) {
      final typeId = view.getUint16(offset, Endian.little);
      if (typeId == 0) {
        sawTerminator = true;
        break;
      }
      if (typeId <= previousType) {
        errors.add('Entry table not strictly ascending: type $typeId after $previousType');
      }
      previousType = typeId;

      final entry = WatchfaceEntry(
        typeId: typeId,
        width: view.getUint16(offset + 2, Endian.little),
        picStartAddr: view.getUint32(offset + 4, Endian.little),
        height: view.getUint16(offset + 8, Endian.little),
        x: view.getUint16(offset + 10, Endian.little),
        y: view.getUint16(offset + 12, Endian.little),
        animationTime: view.getUint16(offset + 14, Endian.little),
        animationCnt: data[offset + 16],
      );
      entries.add(entry);
      offset += RleCodec.entrySize;
      if (entries.length > maxSprites) {
        errors.add('Sprite count exceeds firmware limit of $maxSprites');
        break;
      }
    }

    if (!sawTerminator) {
      errors.add('Missing 0x0000 entry table terminator');
    }
    if (entries.isEmpty) {
      errors.add('Entry table contains zero sprites');
    }

    // Validate pixel bounds & RLE frame integrity
    for (final entry in entries) {
      final frames = entry.effectiveFrames;
      if (entry.typeId == 15 && frames != 14) {
        errors.add('Weekday Type 15 must have 14 frames, found $frames');
      }
      if (numeric14FrameTypes.contains(entry.typeId) && frames != 14) {
        warnings.add('Numeric Type ${entry.typeId} has $frames frames (expected 14)');
      }

      final usesRle = header.isCompressed && RleCodec.isCompressedTypeId(entry.typeId);
      if (usesRle) {
        var cursor = entry.picStartAddr;
        for (var f = 0; f < frames; f++) {
          try {
            final decoded = RleCodec.decodeFrameRle(data, cursor, entry.width, entry.height);
            cursor += decoded.bytesConsumed;
          } catch (e) {
            errors.add('RLE decode failed on Type ${entry.typeId} frame $f: $e');
            break;
          }
        }
      } else {
        final rawLen = entry.width * entry.height * 2 * frames;
        if (entry.picStartAddr + rawLen > data.length) {
          errors.add(
            'Raw payload OOB on Type ${entry.typeId}: ${entry.picStartAddr}+$rawLen > ${data.length}',
          );
        }
      }
    }

    return WatchfaceValidationResult(
      header: header,
      entries: entries,
      errors: errors,
      warnings: warnings,
      fileSizeBytes: data.length,
    );
  }

  /// Extracts the `Type 10` preview (falling back to `Type 17` background) as RGBA8888 bytes.
  static DecodedPreviewImage? extractPreviewRgba(Uint8List data) {
    final validation = validate(data);
    final header = validation.header;
    if (header == null || validation.entries.isEmpty) return null;

    WatchfaceEntry? target;
    for (final e in validation.entries) {
      if (e.typeId == 10) {
        target = e;
        break;
      }
    }
    target ??= validation.entries.cast<WatchfaceEntry?>().firstWhere(
          (e) => e?.typeId == 17,
          orElse: () => null,
        );
    if (target == null || target.width <= 0 || target.height <= 0) return null;

    final usesRle = header.isCompressed && RleCodec.isCompressedTypeId(target.typeId);
    final Uint8List rgb565;
    if (usesRle) {
      rgb565 = RleCodec.decodeFrameRle(
        data,
        target.picStartAddr,
        target.width,
        target.height,
      ).pixels;
    } else {
      final len = target.width * target.height * 2;
      if (target.picStartAddr + len > data.length) return null;
      rgb565 = Uint8List.sublistView(data, target.picStartAddr, target.picStartAddr + len);
    }

    return DecodedPreviewImage(
      width: target.width,
      height: target.height,
      rgbaBytes: RleCodec.rgb565BeToRgba(rgb565, target.width, target.height),
    );
  }
}
