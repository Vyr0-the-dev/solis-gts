import 'dart:io';
import 'dart:typed_data';
import 'dart:ui';

import 'package:flutter_test/flutter_test.dart';
import 'package:solis_gts/domain/watchface/watchface_binary.dart';
import 'package:solis_gts/domain/watchface/watchface_binary_editor_engine.dart';

void main() {
  test('EditableWatchfaceDoc unpacks real RLE .bin, edits layers, and recompiles valid RLE .bin', () {
    final bins = Directory('assets/watchfaces')
        .listSync()
        .whereType<File>()
        .where((f) => f.path.endsWith('.bin'))
        .toList();
    expect(bins, isNotEmpty);
    final sample = bins.first;
    final raw = Uint8List.fromList(sample.readAsBytesSync());

    final doc = EditableWatchfaceDoc.fromBinBytes(raw, name: 'Bauhaus Edited');
    expect(doc.layers.length, greaterThanOrEqualTo(3));
    expect(doc.layers.any((l) => l.typeId == 17), isTrue);

    final bg = doc.layers.firstWhere((l) => l.typeId == 17);
    bg.grade = const LayerColorGrade(brightness: -0.1, contrast: 1.15, vignette: 0.25);

    final widgetLayer = doc.layers.firstWhere((l) => !l.isOpaqueBackground);
    final origX = widgetLayer.x;
    widgetLayer.x = (origX + 4).clamp(0, 220);
    widgetLayer.grade = const LayerColorGrade(tintColor: Color(0xFFFF5722), tintStrength: 0.8);

    doc.snNo = 0x00F20099;
    final compiled = doc.compileToBin();
    expect(compiled.validation.isValid, isTrue, reason: compiled.validation.errors.join('; '));
    expect(compiled.previewRgba.length, 240 * 280 * 4);

    final reUnpacked = EditableWatchfaceDoc.fromBinBytes(compiled.binBytes, name: 'Re-unpacked');
    expect(reUnpacked.snNo, 0x00F20099);
    final reloadedWidget = reUnpacked.layers.firstWhere((l) => l.typeId == widgetLayer.typeId);
    expect(reloadedWidget.x, widgetLayer.x);
    expect(WatchfaceBinary.validate(compiled.binBytes).header?.isCompressed, isTrue);
  });
}
