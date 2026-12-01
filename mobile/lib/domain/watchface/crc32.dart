import 'dart:typed_data';

/// Standard IEEE 802.3 CRC32 (polynomial 0xEDB88320), bit-exact with Python `zlib.crc32`.
class Crc32 {
  static final Uint32List _table = _buildTable();

  static Uint32List _buildTable() {
    final table = Uint32List(256);
    for (var i = 0; i < 256; i++) {
      var c = i;
      for (var bit = 0; bit < 8; bit++) {
        if ((c & 1) != 0) {
          c = 0xEDB88320 ^ (c >>> 1);
        } else {
          c = c >>> 1;
        }
      }
      table[i] = c;
    }
    return table;
  }

  static int compute(Uint8List data, [int start = 0, int? end]) {
    final stop = end ?? data.length;
    var crc = 0xFFFFFFFF;
    for (var i = start; i < stop; i++) {
      crc = _table[(crc ^ data[i]) & 0xFF] ^ (crc >>> 8);
    }
    return (crc ^ 0xFFFFFFFF) & 0xFFFFFFFF;
  }
}
