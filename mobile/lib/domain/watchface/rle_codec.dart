import 'dart:typed_data';

import 'crc32.dart';

/// Bit-exact Dart port of `watchfaces/builders/rle_codec.py` matching firmware
/// `RH303LDV002985` (`0x04A78C` + `0x024B8A`) and APK `Rgb.java:146,866-947`.
class RleCodec {
  static const int headerSize = 24;
  static const int entrySize = 24;
  static const int separatorSize = 2;

  /// Returns true if firmware compresses [typeId] when `header[19] in {2, 3}`.
  static bool isCompressedTypeId(int typeId) {
    if (typeId >= 1 && typeId <= 3) return false;
    if (typeId >= 35 && typeId <= 46) return false;
    if (typeId >= 52 && typeId <= 70) return false;
    return true;
  }

  /// Encodes a single raw RGB565-BE frame into firmware RLE wire format (with 4B LE length).
  static Uint8List encodeFrameRle(Uint8List rgb565Be, int width, int height) {
    final expectedBytes = width * height * 2;
    if (rgb565Be.length != expectedBytes) {
      throw ArgumentError(
        'Expected $expectedBytes bytes for ${width}x$height, got ${rgb565Be.length}',
      );
    }

    final rowOffsets = ByteData(height * 4);
    final rleData = BytesBuilder(copy: false);
    var currentOffset = height * 4;
    final rowStride = width * 2;

    final runLengths = List<int>.filled(width, 0);
    final runHi = List<int>.filled(width, 0);
    final runLo = List<int>.filled(width, 0);

    for (var y = 0; y < height; y++) {
      rowOffsets.setUint32(y * 4, currentOffset, Endian.little);
      final rowStart = y * rowStride;

      var runCount = 0;
      var x = 0;
      while (x < width) {
        final pxOff = rowStart + x * 2;
        final hi = rgb565Be[pxOff];
        final lo = rgb565Be[pxOff + 1];
        var runLen = 1;
        while (x + runLen < width && runLen < 255) {
          final nxtOff = rowStart + (x + runLen) * 2;
          if (rgb565Be[nxtOff] != hi || rgb565Be[nxtOff + 1] != lo) {
            break;
          }
          runLen++;
        }
        runLengths[runCount] = runLen;
        runHi[runCount] = hi;
        runLo[runCount] = lo;
        runCount++;
        x += runLen;
      }

      var idx = 0;
      var rowBytesWritten = 0;
      while (idx < runCount) {
        final repeatCount = runLengths[idx];
        var groupCount = 0;
        final groupStart = idx;
        while (idx < runCount &&
            runLengths[idx] == repeatCount &&
            groupCount < 255) {
          groupCount++;
          idx++;
        }
        final groupChunk = Uint8List(2 + groupCount * 2);
        groupChunk[0] = groupCount;
        groupChunk[1] = repeatCount;
        for (var g = 0; g < groupCount; g++) {
          groupChunk[2 + g * 2] = runHi[groupStart + g];
          groupChunk[3 + g * 2] = runLo[groupStart + g];
        }
        rleData.add(groupChunk);
        rowBytesWritten += groupChunk.length;
      }

      currentOffset += rowBytesWritten;
    }

    final rleBytes = rleData.takeBytes();
    final frameBodyLen = rowOffsets.lengthInBytes + rleBytes.length;
    final out = Uint8List(4 + frameBodyLen);
    final outView = ByteData.sublistView(out);
    outView.setUint32(0, frameBodyLen, Endian.little);
    out.setRange(4, 4 + rowOffsets.lengthInBytes, rowOffsets.buffer.asUint8List());
    out.setRange(4 + rowOffsets.lengthInBytes, out.length, rleBytes);
    return out;
  }

  /// Decodes a single firmware RLE frame (starting at [offset] with leading 4B LE length)
  /// back to raw RGB565-BE pixels, returning decoded pixels and bytes consumed.
  static ({Uint8List pixels, int bytesConsumed}) decodeFrameRle(
    Uint8List buffer,
    int offset,
    int width,
    int height,
  ) {
    if (offset + 4 > buffer.length) {
      throw FormatException('Truncated RLE frame header at offset $offset');
    }
    final view = ByteData.sublistView(buffer);
    final frameBodyLen = view.getUint32(offset, Endian.little);
    final bodyStart = offset + 4;
    final bodyEnd = bodyStart + frameBodyLen;
    if (bodyEnd > buffer.length) {
      throw FormatException(
        'Truncated RLE frame body: need $frameBodyLen bytes at $bodyStart, buffer is ${buffer.length}',
      );
    }

    final tableBytes = height * 4;
    if (frameBodyLen < tableBytes) {
      throw FormatException('RLE frame shorter than row offset table ($frameBodyLen < $tableBytes)');
    }

    final output = Uint8List(width * height * 2);
    var outPos = 0;

    for (var y = 0; y < height; y++) {
      final rowRelStart = view.getUint32(bodyStart + y * 4, Endian.little);
      final rowRelEnd = (y + 1 < height)
          ? view.getUint32(bodyStart + (y + 1) * 4, Endian.little)
          : frameBodyLen;
      if (rowRelStart > frameBodyLen || rowRelEnd > frameBodyLen || rowRelStart > rowRelEnd) {
        throw FormatException('Invalid RLE row offset at row $y: $rowRelStart..$rowRelEnd');
      }

      var pos = bodyStart + rowRelStart;
      final end = bodyStart + rowRelEnd;
      var pixelsDecoded = 0;

      while (pos < end && pixelsDecoded < width) {
        if (pos + 2 > end) {
          throw FormatException('Truncated RLE group header at row $y');
        }
        final numRuns = buffer[pos];
        final repeatCount = buffer[pos + 1];
        pos += 2;
        final needed = numRuns * 2;
        if (pos + needed > end) {
          throw FormatException('Truncated RLE pixel list at row $y');
        }
        for (var i = 0; i < numRuns; i++) {
          final hi = buffer[pos + i * 2];
          final lo = buffer[pos + i * 2 + 1];
          if (pixelsDecoded + repeatCount > width) {
            throw FormatException('RLE row $y overflowed width $width');
          }
          for (var r = 0; r < repeatCount; r++) {
            output[outPos++] = hi;
            output[outPos++] = lo;
          }
          pixelsDecoded += repeatCount;
        }
        pos += needed;
      }

      if (pixelsDecoded != width) {
        throw FormatException('Row $y decoded $pixelsDecoded pixels, expected $width');
      }
    }

    return (pixels: output, bytesConsumed: 4 + frameBodyLen);
  }

  /// Compresses an uncompressed (`header[19] < 2`) watchface `.bin` into hardware RLE mode (`2` or `3`).
  static Uint8List compressWatchfaceBin(
    Uint8List rawBin, {
    int compressionMode = 2,
    int? snNoOverride,
  }) {
    if (compressionMode != 2 && compressionMode != 3) {
      throw ArgumentError('compressionMode must be 2 or 3');
    }
    if (rawBin.length < headerSize + separatorSize) {
      throw FormatException('Watchface binary too small (${rawBin.length} B)');
    }

    final header = Uint8List.fromList(rawBin.sublist(0, headerSize));
    if (header[19] >= 2) {
      throw StateError('Watchface is already compressed (header[19]=${header[19]})');
    }

    final rawView = ByteData.sublistView(rawBin);
    final entries = <_RawEntry>[];
    var offset = headerSize;
    while (offset + entrySize <= rawBin.length) {
      final typeId = rawView.getUint16(offset, Endian.little);
      if (typeId == 0) break;
      entries.add(
        _RawEntry(
          typeId: typeId,
          width: rawView.getUint16(offset + 2, Endian.little),
          picStart: rawView.getUint32(offset + 4, Endian.little),
          height: rawView.getUint16(offset + 8, Endian.little),
          x: rawView.getUint16(offset + 10, Endian.little),
          y: rawView.getUint16(offset + 12, Endian.little),
          animTime: rawView.getUint16(offset + 14, Endian.little),
          animCnt: rawBin[offset + 16],
          reserved: rawBin.sublist(offset + 17, offset + 24),
        ),
      );
      offset += entrySize;
    }

    final headerView = ByteData.sublistView(header);
    if (snNoOverride != null) {
      headerView.setUint32(0, snNoOverride, Endian.little);
    }
    header[19] = compressionMode;

    final pixelBase = headerSize + entries.length * entrySize + separatorSize;
    var currentAddr = pixelBase;
    final entryTable = BytesBuilder(copy: false);
    final payload = BytesBuilder(copy: false);
    final cache = <String, int>{};

    for (final entry in entries) {
      final cnt = entry.animCnt > 0 ? entry.animCnt : 1;
      final frameBytes = entry.width * entry.height * 2;
      final compressThis = isCompressedTypeId(entry.typeId);
      final cacheKey = '${entry.picStart}:${entry.width}:${entry.height}:$cnt:$compressThis';

      int newStart;
      if (cache.containsKey(cacheKey)) {
        newStart = cache[cacheKey]!;
      } else {
        final sliceEnd = entry.picStart + frameBytes * cnt;
        if (sliceEnd > rawBin.length) {
          throw FormatException('Truncated raw payload for entry type ${entry.typeId}');
        }

        Uint8List entryBytes;
        if (compressThis) {
          final chunk = BytesBuilder(copy: false);
          for (var f = 0; f < cnt; f++) {
            final fStart = entry.picStart + f * frameBytes;
            final frameRaw = Uint8List.sublistView(rawBin, fStart, fStart + frameBytes);
            chunk.add(encodeFrameRle(frameRaw, entry.width, entry.height));
          }
          entryBytes = chunk.takeBytes();
        } else {
          entryBytes = rawBin.sublist(entry.picStart, sliceEnd);
        }

        newStart = currentAddr;
        payload.add(entryBytes);
        currentAddr += entryBytes.length;
        cache[cacheKey] = newStart;
      }

      final rec = Uint8List(entrySize);
      final recView = ByteData.sublistView(rec);
      recView.setUint16(0, entry.typeId, Endian.little);
      recView.setUint16(2, entry.width, Endian.little);
      recView.setUint32(4, newStart, Endian.little);
      recView.setUint16(8, entry.height, Endian.little);
      recView.setUint16(10, entry.x, Endian.little);
      recView.setUint16(12, entry.y, Endian.little);
      recView.setUint16(14, entry.animTime, Endian.little);
      rec[16] = entry.animCnt;
      rec.setRange(17, 24, entry.reserved);
      entryTable.add(rec);
    }

    final bodyBuilder = BytesBuilder(copy: false);
    bodyBuilder.add(entryTable.takeBytes());
    bodyBuilder.add(Uint8List(separatorSize));
    bodyBuilder.add(payload.takeBytes());
    final body = bodyBuilder.takeBytes();

    headerView.setUint32(4, body.length, Endian.little);
    headerView.setUint32(8, Crc32.compute(body), Endian.little);

    final out = Uint8List(headerSize + body.length);
    out.setRange(0, headerSize, header);
    out.setRange(headerSize, out.length, body);
    return out;
  }

  /// Converts big-endian RGB565 pixels to tightly packed RGBA8888 bytes for Flutter rendering.
  static Uint8List rgb565BeToRgba(Uint8List rgb565Be, int width, int height) {
    final pixelCount = width * height;
    final rgba = Uint8List(pixelCount * 4);
    for (var i = 0; i < pixelCount; i++) {
      final hi = rgb565Be[i * 2];
      final lo = rgb565Be[i * 2 + 1];
      final v = (hi << 8) | lo;
      final r5 = (v >> 11) & 0x1F;
      final g6 = (v >> 5) & 0x3F;
      final b5 = v & 0x1F;
      rgba[i * 4] = (r5 << 3) | (r5 >> 2);
      rgba[i * 4 + 1] = (g6 << 2) | (g6 >> 4);
      rgba[i * 4 + 2] = (b5 << 3) | (b5 >> 2);
      rgba[i * 4 + 3] = 255;
    }
    return rgba;
  }
}

class _RawEntry {
  const _RawEntry({
    required this.typeId,
    required this.width,
    required this.picStart,
    required this.height,
    required this.x,
    required this.y,
    required this.animTime,
    required this.animCnt,
    required this.reserved,
  });

  final int typeId;
  final int width;
  final int picStart;
  final int height;
  final int x;
  final int y;
  final int animTime;
  final int animCnt;
  final Uint8List reserved;
}
