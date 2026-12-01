import 'package:flutter_test/flutter_test.dart';
import 'package:solis_gts/domain/protocol/gts_protocol_decoders.dart';

void main() {
  group('GtsProtocolDecoders against live QCY Watch GTS-2810 captures', () {
    test('Decodes live 20-byte 33F1 capability bitmap accurately', () {
      const live33F1 = '08 0a 64 2a 21 24 39 47 75 6b ff fe d9 21 00 5f 78 5b a1 cc';
      final parsed = GtsProtocolDecoders.decodeFeatureBitmap33F1(live33F1);
      expect(parsed, isNotNull);
      expect(parsed!.words[1], equals(0x5BA1CC));
      expect(parsed.words[2], equals(0x005F78));
      expect(parsed.words[3], equals(0xFED921));
      expect(parsed.words[4], equals(0x756BFF));
      expect(parsed.words[5], equals(0x243947));
      expect(parsed.words[6], equals(0x642A21));
      expect(parsed.words[7], equals(0x080A));

      expect(parsed.supports('weather7Day'), isTrue);
      expect(parsed.supports('spo2Oxygen'), isTrue);
      expect(parsed.supports('moodPressureFatigue'), isTrue);
      expect(parsed.supports('bt3Calling'), isTrue);
      expect(parsed.supports('sosContacts'), isTrue);
      expect(parsed.supports('songInfoPush'), isTrue);
      expect(parsed.supports('customSmsReply'), isTrue);
      expect(parsed.supports('newParameterSettings'), isFalse);
    });

    test('Decodes live 34F1 maxCommunicationLength = 244 (241 B payload)', () {
      const live34F1 = '00 f4 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 04 00';
      final info = GtsProtocolDecoders.decodeBle5Info34F1(live34F1);
      expect(info, isNotNull);
      expect(info!.maxCommunicationLength, equals(244));
      expect(info.recommendedChunkPayloadBytes, equals(241));
    });

    test('Decodes live 26 01 dial config (Apple Flux 0x00F0000D, 240x280, 1 MiB)', () {
      const live2601 = '26 01 00 f0 00 0d 00 f0 01 18 01 00 10 00 00 02 01 00 00 00';
      final cfg = GtsProtocolDecoders.decodeDialConfig2601(live2601);
      expect(cfg, isNotNull);
      expect(cfg!.activeDialId, equals(0x00F0000D));
      expect(cfg.activeDialIdHex, equals('0x00F0000D'));
      expect(cfg.width, equals(240));
      expect(cfg.height, equals(280));
      expect(cfg.maxDialDataSize, equals(1048576));
      expect(cfg.slotCount, equals(1));
    });

    test('Decodes live A2 true battery, AF AA language, and 37 AA SOS count', () {
      expect(GtsProtocolDecoders.decodeBatteryA2('a2 23'), equals(35));
      expect(GtsProtocolDecoders.decodeBatteryA2('a2 ff'), equals(100));
      expect(GtsProtocolDecoders.decodeLanguageId('af aa 02 00 00'), equals(2));
      expect(GtsProtocolDecoders.decodeSosCount('37 aa 01'), equals(1));
      expect(GtsProtocolDecoders.decodeSpo2Status('34 aa ff'), equals(0xFF));
    });
  });
}
