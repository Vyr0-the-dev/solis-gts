import 'dart:convert';
import 'dart:io';
import 'dart:typed_data';

import 'package:flutter_test/flutter_test.dart';
import 'package:solis_gts/domain/watchface/crc32.dart';
import 'package:solis_gts/domain/watchface/rle_codec.dart';
import 'package:solis_gts/domain/watchface/watchface_binary.dart';

void main() {
  group('Crc32 & RleCodec', () {
    test('CRC32 matches IEEE 802.3 check value 0xCBF43926', () {
      final bytes = Uint8List.fromList(utf8.encode('123456789'));
      expect(Crc32.compute(bytes), equals(0xCBF43926));
    });

    test('RLE encode/decode round-trip is bit-exact across synthetic gradient + solids', () {
      const w = 64;
      const h = 48;
      final raw = Uint8List(w * h * 2);
      for (var y = 0; y < h; y++) {
        for (var x = 0; x < w; x++) {
          final px = y < 16
              ? 0xF800 // Solid red scanline runs
              : y < 32
                  ? ((x ~/ 4).isEven ? 0x07E0 : 0x001F) // Equal-length alternating runs
                  : ((x * 37 + y * 13) & 0xFFFF); // Unique non-repeating pixels
          raw[(y * w + x) * 2] = (px >> 8) & 0xFF;
          raw[(y * w + x) * 2 + 1] = px & 0xFF;
        }
      }

      final encoded = RleCodec.encodeFrameRle(raw, w, h);
      expect(encoded.length, lessThan(raw.length));
      final decoded = RleCodec.decodeFrameRle(encoded, 0, w, h);
      expect(decoded.bytesConsumed, equals(encoded.length));
      expect(decoded.pixels, orderedEquals(raw));
    });

    test('isCompressedTypeId matches firmware RH303LDV002985 rules', () {
      // Analog hands (1..3), arc digits (35..46, 52..70) stay RAW
      for (final rawType in [1, 2, 3, 35, 46, 52, 57, 60, 70]) {
        expect(RleCodec.isCompressedTypeId(rawType), isFalse, reason: 'type $rawType');
      }
      // Standard widgets compress
      for (final compType in [4, 5, 6, 8, 10, 15, 17, 19, 25, 32, 33, 49]) {
        expect(RleCodec.isCompressedTypeId(compType), isTrue, reason: 'type $compType');
      }
    });
  });

  group('All bundled custom RLE watchfaces validate cleanly', () {
    final catalogFile = File('assets/watchfaces/catalog.json');
    final catalog = jsonDecode(catalogFile.readAsStringSync()) as Map<String, dynamic>;
    final watchfaces = catalog['watchfaces'] as List<dynamic>;

    test('Catalog contains all 212 verified custom dials with unique snNo', () {
      expect(watchfaces.length, equals(212));
      final snNos = watchfaces.map((e) => (e as Map<String, dynamic>)['snNo']).toSet();
      expect(snNos.length, equals(watchfaces.length));
    });

    for (final rawEntry in watchfaces) {
      final entry = rawEntry as Map<String, dynamic>;
      final name = entry['name'] as String;
      final binPath = entry['binAsset'] as String;
      final expectedSnNo = (entry['snNo'] as num).toInt();

      test('$name passes full header, CRC32, RLE frame, and Type 10 preview checks', () {
        final bytes = File(binPath).readAsBytesSync();
        final result = WatchfaceBinary.validate(bytes);
        expect(result.isValid, isTrue, reason: 'Errors for $name: ${result.errors}');
        expect(result.header!.snNo, equals(expectedSnNo));
        expect(result.header!.width, equals(240));
        expect(result.header!.height, equals(280));
        expect(result.header!.isCompressed, isTrue);

        final preview = WatchfaceBinary.extractPreviewRgba(bytes);
        expect(preview, isNotNull);
        expect(preview!.width, equals(240));
        expect(preview.height, equals(280));
        expect(preview.rgbaBytes.length, equals(240 * 280 * 4));

        // Hardware analog-hand invariant: every Type 1/2/3 must use pivot center (x, y) & valid pad[4..6].
        final view = ByteData.sublistView(bytes);
        var off = RleCodec.headerSize;
        var handCount = 0;
        while (off + RleCodec.entrySize <= bytes.length) {
          final tid = view.getUint16(off, Endian.little);
          if (tid == 0) break;
          if (tid == 1 || tid == 2 || tid == 3) {
            handCount++;
            final w = view.getUint16(off + 2, Endian.little);
            final h = view.getUint16(off + 8, Endian.little);
            final x = view.getUint16(off + 10, Endian.little);
            final y = view.getUint16(off + 12, Endian.little);
            final padH = bytes[off + 21];
            final padPiv = bytes[off + 22];
            final padW = bytes[off + 23];
            expect(x, inInclusiveRange(60, 180), reason: '$name type $tid bad pivot x=$x');
            expect(y, inInclusiveRange(80, 265), reason: '$name type $tid bad pivot y=$y');
            expect(padH, equals(h), reason: '$name type $tid pad[4] mismatch');
            expect(padW, equals(w), reason: '$name type $tid pad[6] mismatch');
            expect(padPiv, inInclusiveRange(1, h - 1), reason: '$name type $tid bad pad[5] pivot=$padPiv');
          }
          off += RleCodec.entrySize;
        }
        if (name == 'Orange Memory Hybrid') {
          expect(handCount, equals(3), reason: 'Orange Memory Hybrid must have live editable Types 1, 2, 3');
        }
      });
    }

    test('Validator rejects corrupted CRC32 cleanly', () {
      final first = watchfaces.first as Map<String, dynamic>;
      final corrupted = Uint8List.fromList(File(first['binAsset'] as String).readAsBytesSync());
      corrupted[corrupted.length - 1] ^= 0xFF;
      final result = WatchfaceBinary.validate(corrupted);
      expect(result.isValid, isFalse);
      expect(result.errors.any((e) => e.contains('CRC32 mismatch')), isTrue);
    });
  });
}
