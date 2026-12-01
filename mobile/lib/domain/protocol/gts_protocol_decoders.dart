import 'dart:typed_data';

/// Pure Dart decoders matching `tools/ble/watch_probe.py` and live `RH303LDV002985` captures.
class GtsProtocolDecoders {
  static Uint8List hexToBytes(String hex) {
    final cleaned = hex.replaceAll(RegExp(r'[^0-9a-fA-F]'), '');
    if (cleaned.length.isOdd) {
      throw FormatException('Odd hex string length: ${cleaned.length}');
    }
    final out = Uint8List(cleaned.length ~/ 2);
    for (var i = 0; i < out.length; i++) {
      out[i] = int.parse(cleaned.substring(i * 2, i * 2 + 2), radix: 16);
    }
    return out;
  }

  static const List<(String key, int listNum, int mask)> knownFeatureBits = [
    ('weather7Day', 1, 0x002000),
    ('unicodeTextPush', 1, 0x000004),
    ('newParameterSettings', 2, 0x000001),
    ('sedentaryReminder', 2, 0x000010),
    ('findPhone', 2, 0x000020),
    ('multipleSports', 3, 0x000001),
    ('queryLanguage', 3, 0x000020),
    ('alertMinHeart', 4, 0x000800),
    ('musicControl', 5, 0x000001),
    ('accountIdBind', 5, 0x000004),
    ('spo2Oxygen', 5, 0x000040),
    ('songInfoPush', 5, 0x001000),
    ('moodPressureFatigue', 6, 0x000020),
    ('customSmsReply', 6, 0x000200),
    ('bt3Calling', 6, 0x040000),
    ('sosContacts', 7, 0x000002),
  ];

  static FeatureBitmap33F1? decodeFeatureBitmap33F1(String? hex) {
    if (hex == null || hex.isEmpty) return null;
    final bytes = hexToBytes(hex);
    if (bytes.length != 20) return null;
    final upper = bytes
        .map((b) => b.toRadixString(16).toUpperCase().padLeft(2, '0'))
        .join();
    final words = <int, int>{
      1: int.parse(upper.substring(34, 40), radix: 16),
      2: int.parse(upper.substring(28, 34), radix: 16),
      3: int.parse(upper.substring(22, 28), radix: 16),
      4: int.parse(upper.substring(16, 22), radix: 16),
      5: int.parse(upper.substring(10, 16), radix: 16),
      6: int.parse(upper.substring(4, 10), radix: 16),
      7: int.parse(upper.substring(0, 4), radix: 16),
    };
    final caps = <String, bool>{
      for (final (key, listNum, mask) in knownFeatureBits)
        key: ((words[listNum]! & mask) == mask),
    };
    return FeatureBitmap33F1(rawHex: upper, words: words, capabilities: caps);
  }

  static Ble5Info34F1? decodeBle5Info34F1(String? hex) {
    if (hex == null || hex.isEmpty) return null;
    final bytes = hexToBytes(hex);
    if (bytes.length < 2) return null;
    final maxCommLen = (bytes[0] << 8) | bytes[1];
    return Ble5Info34F1(
      rawHex: hex,
      maxCommunicationLength: maxCommLen,
      recommendedChunkPayloadBytes: maxCommLen > 3 ? maxCommLen - 3 : 0,
    );
  }

  static DialConfig2601? decodeDialConfig2601(String? hex) {
    if (hex == null || hex.isEmpty) return null;
    final bytes = hexToBytes(hex);
    if (bytes.length < 17 || bytes[0] != 0x26 || bytes[1] != 0x01) return null;
    final view = ByteData.sublistView(bytes);
    return DialConfig2601(
      rawHex: hex,
      activeDialId: view.getUint32(2, Endian.big),
      width: view.getUint16(6, Endian.big),
      height: view.getUint16(8, Endian.big),
      screenType: bytes[10],
      maxDialDataSize: view.getUint32(11, Endian.big),
      compatLevel: bytes[15],
      slotCount: bytes[16],
    );
  }

  static DialSlot2605? decodeDialSlot2605(String? hex) {
    if (hex == null || hex.isEmpty) return null;
    final bytes = hexToBytes(hex);
    if (bytes.length < 7 || bytes[0] != 0x26 || bytes[1] != 0x05) return null;
    final view = ByteData.sublistView(bytes);
    return DialSlot2605(
      slot: bytes[2],
      dialId: view.getUint32(3, Endian.big),
    );
  }

  static int? decodeBatteryA2(String? hex) {
    if (hex == null || hex.isEmpty) return null;
    final bytes = hexToBytes(hex);
    if (bytes.length < 2 || bytes[0] != 0xA2) return null;
    return bytes[1].clamp(0, 100);
  }

  static int? decodeLanguageId(String? hex) {
    if (hex == null || hex.isEmpty) return null;
    final bytes = hexToBytes(hex);
    if (bytes.length < 3 || bytes[0] != 0xAF || bytes[1] != 0xAA) return null;
    return bytes[2];
  }

  static int? decodeSosCount(String? hex) {
    if (hex == null || hex.isEmpty) return null;
    final bytes = hexToBytes(hex);
    if (bytes.length < 3 || bytes[0] != 0x37 || bytes[1] != 0xAA) return null;
    return bytes[2];
  }

  static int? decodeSpo2Status(String? hex) {
    if (hex == null || hex.isEmpty) return null;
    final bytes = hexToBytes(hex);
    if (bytes.length < 3 || bytes[0] != 0x34 || bytes[1] != 0xAA) return null;
    return bytes[2];
  }
}

class FeatureBitmap33F1 {
  const FeatureBitmap33F1({
    required this.rawHex,
    required this.words,
    required this.capabilities,
  });

  final String rawHex;
  final Map<int, int> words;
  final Map<String, bool> capabilities;

  bool supports(String key) => capabilities[key] ?? false;
}

class Ble5Info34F1 {
  const Ble5Info34F1({
    required this.rawHex,
    required this.maxCommunicationLength,
    required this.recommendedChunkPayloadBytes,
  });

  final String rawHex;
  final int maxCommunicationLength;
  final int recommendedChunkPayloadBytes;
}

class DialConfig2601 {
  const DialConfig2601({
    required this.rawHex,
    required this.activeDialId,
    required this.width,
    required this.height,
    required this.screenType,
    required this.maxDialDataSize,
    required this.compatLevel,
    required this.slotCount,
  });

  final String rawHex;
  final int activeDialId;
  final int width;
  final int height;
  final int screenType;
  final int maxDialDataSize;
  final int compatLevel;
  final int slotCount;

  String get activeDialIdHex =>
      '0x${activeDialId.toRadixString(16).toUpperCase().padLeft(8, '0')}';
}

class DialSlot2605 {
  const DialSlot2605({required this.slot, required this.dialId});

  final int slot;
  final int dialId;

  String get dialIdHex =>
      '0x${dialId.toRadixString(16).toUpperCase().padLeft(8, '0')}';
}
