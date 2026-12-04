import 'dart:async';
import 'dart:io';
import 'dart:math' as math;
import 'dart:typed_data';
import 'dart:ui' as ui;

import 'package:flutter/cupertino.dart';
import 'package:flutter/material.dart';
import 'package:image_picker/image_picker.dart';

import '../../../data/repositories/watch_repository.dart';
import '../../../domain/models/watchface_item.dart';
import '../../../domain/watchface/watchface_binary_editor_engine.dart';
import '../../core/solis_motion.dart';
import '../../core/solis_theme.dart';
import '../../core/solis_widgets.dart';
import 'turbo_upload_sheet.dart';

/// Full-detail binary `.bin` watchface editor for SOLIS.
/// Unpacks ANY existing or newly added QCY Watch GTS watchface into editable hardware
/// sprite layers (position, resize, pivot, animation speed, pixel color grading, font/hand
/// regeneration, gallery photo replacement, frame-by-frame editor, header `snNo`),
/// compiles back to hardware RLE `cm=2`, and saves or pushes straight to the watch.
class BinaryWatchfaceEditorView extends StatefulWidget {
  const BinaryWatchfaceEditorView({
    super.key,
    required this.controller,
    required this.item,
  });

  final SolisWatchController controller;
  final WatchfaceItem item;

  static Future<WatchfaceItem?> open(
    BuildContext context,
    SolisWatchController controller,
    WatchfaceItem item,
  ) {
    return Navigator.of(context, rootNavigator: true).push<WatchfaceItem>(
      CupertinoPageRoute(
        fullscreenDialog: true,
        builder: (_) => BinaryWatchfaceEditorView(controller: controller, item: item),
      ),
    );
  }

  @override
  State<BinaryWatchfaceEditorView> createState() => _BinaryWatchfaceEditorViewState();
}

class _BinaryWatchfaceEditorViewState extends State<BinaryWatchfaceEditorView> {
  static const List<Color> _palette = [
    Color(0xFFFFFFFF),
    Color(0xFFFF5722),
    Color(0xFFFF9F0A),
    Color(0xFFFFD60A),
    Color(0xFF30D158),
    Color(0xFF38F8C6),
    Color(0xFF0A84FF),
    Color(0xFF5E5CE6),
    Color(0xFFBF5AF2),
    Color(0xFFFF375F),
    Color(0xFFE6C88C),
    Color(0xFF1A1C22),
  ];

  EditableWatchfaceDoc? _doc;
  String? _loadError;
  bool _isSaving = false;
  bool _isDirty = false;
  int _selectedLayerIdx = 0;
  int _activeTab = 0; // 0: Katmanlar, 1: Konum, 2: Görünüm, 3: Kareler & Binary

  ui.Image? _previewImage;
  bool _renderPending = false;
  bool _renderInFlight = false;
  int _estimatedBinBytes = 0;

  // Live canvas controls
  bool _showGuides = false;
  bool _isExpandedCanvas = false;
  bool _lockAspect = true;
  bool _isPlaying = false;
  Timer? _animTimer;
  int _simHour = 10;
  int _simMinute = 9;
  int _simSecond = 36;
  int _simMonth = 5;
  int _simDay = 8;
  int _simWeekday = 4;
  final int _simSteps = 10452;
  final int _simHr = 72;
  final int _simBattery = 88;
  int _animTick = 0;

  // Drag state on 240x280 canvas
  Offset? _dragStartLocal;
  int _dragOriginX = 0;
  int _dragOriginY = 0;

  // Undo snapshots
  final List<List<EditableWatchfaceLayer>> _undoStack = [];

  // Re-rasterizer state (Tab 2)
  BinaryFontStyle _fontStyle = BinaryFontStyle.grotesk;
  Color _glyphFill = Colors.white;
  final Color _glyphStroke = const Color(0xFF141418);
  double _glyphStrokeW = 0.0;
  double _glyphGlow = 0.0;
  double _glyphScale = 0.84;
  bool _glyphItalic = false;

  BinaryHandStyle _handStyle = BinaryHandStyle.dauphine;
  Color _handFill = Colors.white;
  Color _handAccent = const Color(0xFFFF5722);
  int _handLengthUp = 82;
  int _handTailDown = 18;
  int _handHalfW = 5;

  final ImagePicker _picker = ImagePicker();

  bool get _isTr => widget.controller.s.isTr;

  EditableWatchfaceLayer? get _selectedLayer {
    final doc = _doc;
    if (doc == null || doc.layers.isEmpty) return null;
    final i = _selectedLayerIdx.clamp(0, doc.layers.length - 1);
    return doc.layers[i];
  }

  @override
  void initState() {
    super.initState();
    _loadBinary();
  }

  @override
  void dispose() {
    _animTimer?.cancel();
    _previewImage?.dispose();
    super.dispose();
  }

  Future<void> _loadBinary() async {
    try {
      final bytes = await widget.controller.loadWatchfaceBinaryBytes(widget.item);
      final doc = EditableWatchfaceDoc.fromBinBytes(bytes, name: widget.item.name);
      if (!mounted) return;
      final firstWidgetIdx = doc.layers.indexWhere((l) => !l.isOpaqueBackground);
      setState(() {
        _doc = doc;
        _selectedLayerIdx = firstWidgetIdx >= 0 ? firstWidgetIdx : 0;
        _estimatedBinBytes = bytes.length;
        _syncHandToolFromSelected();
      });
      _scheduleRender();
    } catch (e) {
      if (!mounted) return;
      setState(() => _loadError = e.toString());
    }
  }

  void _pushUndoSnapshot() {
    final doc = _doc;
    if (doc == null) return;
    _undoStack.add([for (final l in doc.layers) l.deepCopy()]);
    if (_undoStack.length > 16) {
      _undoStack.removeAt(0);
    }
  }

  void _undo() {
    final doc = _doc;
    if (doc == null || _undoStack.isEmpty) return;
    final prev = _undoStack.removeLast();
    setState(() {
      doc.layers = prev;
      _selectedLayerIdx = _selectedLayerIdx.clamp(0, math.max(0, doc.layers.length - 1));
      _isDirty = true;
    });
    _scheduleRender();
  }

  void _markDirty({bool render = true}) {
    _isDirty = true;
    if (render) {
      _scheduleRender();
    }
  }

  void _syncHandToolFromSelected() {
    final l = _selectedLayer;
    if (l != null && l.isAnalogHand) {
      _handLengthUp = (l.pivotY - 3).clamp(16, 130);
      _handTailDown = (l.height - l.pivotY - 3).clamp(4, 48);
      _handHalfW = ((l.width ~/ 2) - 3).clamp(2, 16);
    }
  }

  void _togglePlayback() {
    if (_isPlaying) {
      _animTimer?.cancel();
      setState(() => _isPlaying = false);
    } else {
      setState(() => _isPlaying = true);
      _animTimer = Timer.periodic(const Duration(milliseconds: 500), (_) {
        if (!mounted) return;
        _animTick++;
        _simSecond = (_simSecond + 1) % 60;
        if (_simSecond == 0) {
          _simMinute = (_simMinute + 1) % 60;
        }
        _scheduleRender();
      });
    }
  }

  void _scheduleRender() {
    if (_renderInFlight) {
      _renderPending = true;
      return;
    }
    _renderNow();
  }

  Future<void> _renderNow() async {
    final doc = _doc;
    if (doc == null) return;
    _renderInFlight = true;
    _renderPending = false;
    try {
      final rgba = doc.renderCompositeRgba(
        hour: _simHour,
        minute: _simMinute,
        second: _simSecond,
        month: _simMonth,
        day: _simDay,
        weekday: _simWeekday,
        steps: _simSteps,
        heartRate: _simHr,
        battery: _simBattery,
        animTick: _animTick,
      );
      final completer = Completer<ui.Image>();
      ui.decodeImageFromPixels(rgba, 240, 280, ui.PixelFormat.rgba8888, completer.complete);
      final img = await completer.future;
      if (!mounted) {
        img.dispose();
        return;
      }
      final old = _previewImage;
      setState(() => _previewImage = img);
      old?.dispose();
    } finally {
      _renderInFlight = false;
      if (_renderPending && mounted) {
        _renderNow();
      }
    }
  }

  Future<WatchfaceItem?> _compileAndSave({required bool saveAsCopy, bool pushAfter = false}) async {
    final doc = _doc;
    if (doc == null || _isSaving) return null;
    setState(() => _isSaving = true);
    try {
      var targetSnNo = doc.snNo;
      if (saveAsCopy && targetSnNo == widget.item.snNo) {
        final nowMs = DateTime.now().millisecondsSinceEpoch;
        targetSnNo = 0x00F20000 | ((nowMs & 0xFFFE) + 1);
        doc.snNo = targetSnNo;
      }
      final compiled = doc.compileToBin();
      if (!compiled.validation.isValid) {
        _showToast(
          _isTr
              ? 'Derleme hatası: ${compiled.validation.errors.join(", ")}'
              : 'Compile error: ${compiled.validation.errors.join(", ")}',
          isError: true,
        );
        return null;
      }
      final saved = await widget.controller.saveEditedWatchface(
        original: widget.item,
        binBytes: compiled.binBytes,
        previewRgba: compiled.previewRgba,
        name: doc.name,
        snNo: doc.snNo,
        isAnimated: doc.hasAnimation,
        saveAsCopy: saveAsCopy,
      );
      if (!mounted) return saved;
      setState(() {
        _estimatedBinBytes = compiled.binBytes.length;
        _isDirty = false;
      });
      _showToast(
        _isTr
            ? (saveAsCopy ? 'Kopya kaydedildi (${saved.sizeKiB.toStringAsFixed(1)} KB)' : 'Kadran kaydedildi (${saved.sizeKiB.toStringAsFixed(1)} KB)')
            : (saveAsCopy ? 'Saved copy (${saved.sizeKiB.toStringAsFixed(1)} KB)' : 'Watchface saved (${saved.sizeKiB.toStringAsFixed(1)} KB)'),
      );
      if (pushAfter && mounted) {
        await showTurboUploadSheet(context, widget.controller, saved);
      }
      return saved;
    } catch (e) {
      if (mounted) {
        _showToast(e.toString(), isError: true);
      }
      return null;
    } finally {
      if (mounted) {
        setState(() => _isSaving = false);
      }
    }
  }

  void _showToast(String msg, {bool isError = false}) {
    if (!mounted) return;
    ScaffoldMessenger.of(context).showSnackBar(
      SnackBar(
        content: Text(msg, style: const TextStyle(fontSize: 13, fontWeight: FontWeight.w600)),
        backgroundColor: isError ? SolisColors.signalCrimson : SolisColors.surfaceElevated,
        behavior: SnackBarBehavior.floating,
        duration: const Duration(seconds: 2),
      ),
    );
  }

  Future<void> _renameDialDialog() async {
    final doc = _doc;
    if (doc == null) return;
    final ctrl = TextEditingController(text: doc.name);
    final result = await showCupertinoDialog<String>(
      context: context,
      builder: (ctx) => CupertinoAlertDialog(
        title: Text(_isTr ? 'Kadran Adı' : 'Watchface Name'),
        content: Padding(
          padding: const EdgeInsets.only(top: 10),
          child: CupertinoTextField(
            controller: ctrl,
            autofocus: true,
            style: const TextStyle(color: SolisColors.inkPrimary),
            placeholder: _isTr ? 'Yeni kadran adı' : 'New watchface name',
          ),
        ),
        actions: [
          CupertinoDialogAction(
            onPressed: () => Navigator.of(ctx).pop(),
            child: Text(_isTr ? 'Vazgeç' : 'Cancel'),
          ),
          CupertinoDialogAction(
            isDefaultAction: true,
            onPressed: () => Navigator.of(ctx).pop(ctrl.text.trim()),
            child: Text(_isTr ? 'Tamam' : 'OK'),
          ),
        ],
      ),
    );
    if (result != null && result.isNotEmpty) {
      setState(() {
        doc.name = result;
        _isDirty = true;
      });
    }
  }

  Future<void> _editSnNoDialog() async {
    final doc = _doc;
    if (doc == null) return;
    final ctrl = TextEditingController(text: doc.snNoHex);
    final result = await showCupertinoDialog<String>(
      context: context,
      builder: (ctx) => CupertinoAlertDialog(
        title: Text(_isTr ? 'Seri Kimliği (Hex)' : 'Serial ID (snNo Hex)'),
        content: Padding(
          padding: const EdgeInsets.only(top: 10),
          child: CupertinoTextField(
            controller: ctrl,
            autofocus: true,
            style: SolisTheme.mono(color: SolisColors.inkPrimary, size: 14),
            placeholder: '0x00F20001',
          ),
        ),
        actions: [
          CupertinoDialogAction(
            onPressed: () => Navigator.of(ctx).pop(),
            child: Text(_isTr ? 'Vazgeç' : 'Cancel'),
          ),
          CupertinoDialogAction(
            isDefaultAction: true,
            onPressed: () => Navigator.of(ctx).pop(ctrl.text.trim()),
            child: Text(_isTr ? 'Uygula' : 'Apply'),
          ),
        ],
      ),
    );
    if (result != null && result.isNotEmpty) {
      final clean = result.replaceFirst(RegExp(r'^0[xX]'), '');
      final parsed = int.tryParse(clean, radix: 16);
      if (parsed != null && parsed > 0) {
        setState(() {
          doc.snNo = parsed;
          _isDirty = true;
        });
      } else {
        _showToast(_isTr ? 'Geçersiz hex değer' : 'Invalid hex value', isError: true);
      }
    }
  }

  Future<void> _replaceBackgroundFromGallery() async {
    final l = _selectedLayer;
    if (l == null) return;
    final picked = await _picker.pickImage(source: ImageSource.gallery);
    if (picked == null) return;
    final bytes = await File(picked.path).readAsBytes();
    final rgba = await EditableWatchfaceDoc.decodeCoverImageToRgba(
      bytes,
      targetW: l.width,
      targetH: l.height,
    );
    _pushUndoSnapshot();
    setState(() {
      l.rawFramesRgba = [rgba];
      l.grade = const LayerColorGrade();
      _markDirty();
    });
  }

  Future<void> _replaceSingleFrameFromGallery(int frameIdx) async {
    final l = _selectedLayer;
    if (l == null) return;
    final picked = await _picker.pickImage(source: ImageSource.gallery);
    if (picked == null) return;
    final bytes = await File(picked.path).readAsBytes();
    final rgba = await EditableWatchfaceDoc.decodeCoverImageToRgba(
      bytes,
      targetW: l.width,
      targetH: l.height,
    );
    _pushUndoSnapshot();
    setState(() {
      l.rawFramesRgba[frameIdx] = rgba;
      _markDirty();
    });
  }

  void _fillBackgroundSolidColor(Color color) {
    final l = _selectedLayer;
    if (l == null) return;
    _pushUndoSnapshot();
    final buf = Uint8List(l.width * l.height * 4);
    final r = (color.r * 255).round();
    final g = (color.g * 255).round();
    final b = (color.b * 255).round();
    for (var i = 0; i < buf.length; i += 4) {
      buf[i] = r;
      buf[i + 1] = g;
      buf[i + 2] = b;
      buf[i + 3] = 255;
    }
    setState(() {
      l.rawFramesRgba = [buf];
      l.grade = const LayerColorGrade();
      _markDirty();
    });
  }

  Future<void> _rerenderSelectedTextLayer() async {
    final l = _selectedLayer;
    if (l == null || l.isOpaqueBackground || l.isAnalogHand) return;
    _pushUndoSnapshot();
    final frames = await EditableWatchfaceDoc.rasterizeTextFrames(
      typeId: l.typeId,
      width: l.width,
      height: l.height,
      fillColor: _glyphFill,
      fontStyle: _fontStyle,
      fontScale: _glyphScale,
      strokeWidth: _glyphStrokeW,
      strokeColor: _glyphStroke,
      glowRadius: _glyphGlow,
      glowColor: _glyphFill,
      italic: _glyphItalic,
    );
    if (!mounted) return;
    setState(() {
      l.rawFramesRgba = frames;
      l.grade = const LayerColorGrade();
      _markDirty();
    });
  }

  Future<void> _rerenderSelectedHandLayer() async {
    final l = _selectedLayer;
    if (l == null || !l.isAnalogHand) return;
    _pushUndoSnapshot();
    final hand = await EditableWatchfaceDoc.rasterizeHandFrame(
      style: _handStyle,
      lengthUp: _handLengthUp,
      tailDown: _handTailDown,
      halfWidth: _handHalfW,
      fillColor: _handFill,
      accentColor: _handAccent,
    );
    if (!mounted) return;
    setState(() {
      l.width = hand.width;
      l.height = hand.height;
      l.pivotY = hand.pivotY;
      l.rawFramesRgba = [hand.rgba];
      l.grade = const LayerColorGrade();
      _markDirty();
    });
  }

  Future<void> _openAddLayerSheet() async {
    final doc = _doc;
    if (doc == null) return;
    final existingTypes = {for (final l in doc.layers) l.typeId};
    final candidates = kGtsWidgetTypes.values
        .where((info) => info.typeId != 10 && info.typeId != 17 && !existingTypes.contains(info.typeId))
        .toList();

    final picked = await showModalBottomSheet<GtsWidgetTypeInfo>(
      context: context,
      backgroundColor: Colors.transparent,
      isScrollControlled: true,
      builder: (ctx) => SolisGlassSheetFrame(
        padding: const EdgeInsets.fromLTRB(18, 12, 18, 22),
        child: SizedBox(
          height: MediaQuery.of(ctx).size.height * 0.62,
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Center(
                child: Container(
                  width: 38,
                  height: 4.5,
                  decoration: BoxDecoration(
                    color: SolisColors.surfaceHighest,
                    borderRadius: BorderRadius.circular(999),
                  ),
                ),
              ),
              const SizedBox(height: 12),
              Text(
                _isTr ? 'Yeni Donanım Katmanı Ekle' : 'Add Hardware Layer',
                style: const TextStyle(
                  color: SolisColors.inkPrimary,
                  fontSize: 17,
                  fontWeight: FontWeight.w700,
                ),
              ),
              const SizedBox(height: 4),
              Text(
                _isTr
                    ? 'QCY Watch GTS donanımında canlı güncellenen yeni bir katman oluşturur.'
                    : 'Creates a live hardware-driven sprite layer for QCY Watch GTS.',
                style: const TextStyle(color: SolisColors.inkSecondary, fontSize: 12.5),
              ),
              const SizedBox(height: 12),
              Expanded(
                child: ListView.separated(
                  itemCount: candidates.length,
                  separatorBuilder: (_, _) => const SizedBox(height: 6),
                  itemBuilder: (ctx, i) {
                    final info = candidates[i];
                    return SolisBouncyTap(
                      pressedScale: 0.98,
                      onTap: () => Navigator.of(ctx).pop(info),
                      child: Container(
                        padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 11),
                        decoration: BoxDecoration(
                          color: SolisColors.surfaceShell,
                          borderRadius: BorderRadius.circular(14),
                          border: Border.all(color: SolisColors.border),
                        ),
                        child: Row(
                          children: [
                            Container(
                              padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 4),
                              decoration: BoxDecoration(
                                color: SolisColors.vermilionSoft,
                                borderRadius: BorderRadius.circular(8),
                              ),
                              child: Text(
                                'T${info.typeId}',
                                style: SolisTheme.mono(
                                  size: 11,
                                  weight: FontWeight.w700,
                                  color: SolisColors.vermilion,
                                ),
                              ),
                            ),
                            const SizedBox(width: 12),
                            Expanded(
                              child: Text(
                                _isTr ? info.nameTr : info.nameEn,
                                style: const TextStyle(
                                  color: SolisColors.inkPrimary,
                                  fontSize: 14,
                                  fontWeight: FontWeight.w600,
                                ),
                              ),
                            ),
                            const Icon(CupertinoIcons.plus_circle, color: SolisColors.inkSecondary, size: 18),
                          ],
                        ),
                      ),
                    );
                  },
                ),
              ),
            ],
          ),
        ),
      ),
    );
    if (picked == null || !mounted) return;
    await _addNewLayer(picked);
  }

  Future<void> _addNewLayer(GtsWidgetTypeInfo info) async {
    final doc = _doc;
    if (doc == null) return;
    _pushUndoSnapshot();

    EditableWatchfaceLayer newLayer;
    if (info.isAnalogHand) {
      final isHour = info.typeId == 1;
      final isSec = info.typeId == 3;
      final hand = await EditableWatchfaceDoc.rasterizeHandFrame(
        style: isSec ? BinaryHandStyle.needle : BinaryHandStyle.dauphine,
        lengthUp: isHour ? 62 : (isSec ? 96 : 88),
        tailDown: isSec ? 24 : 16,
        halfWidth: isHour ? 6 : (isSec ? 2 : 5),
        fillColor: isSec ? SolisColors.vermilion : Colors.white,
        accentColor: isSec ? SolisColors.vermilion : const Color(0xFFD8DCE6),
      );
      final pad7 = Uint8List(7);
      pad7[4] = hand.height.clamp(0, 255);
      pad7[5] = hand.pivotY.clamp(0, 255);
      pad7[6] = hand.width.clamp(0, 255);
      newLayer = EditableWatchfaceLayer(
        typeId: info.typeId,
        width: hand.width,
        height: hand.height,
        x: 120,
        y: 140,
        animationTime: 0,
        pad7: pad7,
        rawFramesRgba: [hand.rgba],
      );
    } else {
      final (w, h, x, y) = switch (info.typeId) {
        4 => (26, 48, 56, 48),
        5 => (26, 48, 132, 48),
        6 => (14, 24, 188, 70),
        15 => (58, 22, 91, 108),
        12 => (54, 22, 62, 108),
        16 => (34, 20, 184, 52),
        11 || 13 => (14, 24, 128, 108),
        25 => (12, 20, 88, 228),
        19 => (12, 20, 46, 228),
        33 => (12, 20, 168, 228),
        34 => (14, 20, 204, 228),
        _ => (18, 26, 100, 130),
      };
      final frames = await EditableWatchfaceDoc.rasterizeTextFrames(
        typeId: info.typeId,
        width: w,
        height: h,
        fillColor: Colors.white,
        fontStyle: BinaryFontStyle.grotesk,
        strokeWidth: 1.0,
      );
      newLayer = EditableWatchfaceLayer(
        typeId: info.typeId,
        width: w,
        height: h,
        x: x,
        y: y,
        animationTime: 0,
        pad7: Uint8List(7),
        rawFramesRgba: frames,
      );
    }
    if (!mounted) return;
    setState(() {
      doc.layers.add(newLayer);
      _selectedLayerIdx = doc.layers.length - 1;
      _syncHandToolFromSelected();
      _markDirty();
    });
  }

  void _onCanvasTap(TapDownDetails details, double scale) {
    final doc = _doc;
    if (doc == null) return;
    final px = details.localPosition.dx / scale;
    final py = details.localPosition.dy / scale;
    // Hit test top-most non-background layer first
    for (var i = doc.layers.length - 1; i >= 0; i--) {
      final l = doc.layers[i];
      if (!l.visible || l.isOpaqueBackground) continue;
      if (l.displayBounds().inflate(6).contains(Offset(px, py))) {
        setState(() {
          _selectedLayerIdx = i;
          _syncHandToolFromSelected();
        });
        return;
      }
    }
  }

  void _onCanvasDragStart(DragStartDetails details, double scale) {
    final l = _selectedLayer;
    if (l == null || l.isOpaqueBackground) return;
    _pushUndoSnapshot();
    _dragStartLocal = details.localPosition;
    _dragOriginX = l.x;
    _dragOriginY = l.y;
  }

  void _onCanvasDragUpdate(DragUpdateDetails details, double scale) {
    final l = _selectedLayer;
    if (l == null || l.isOpaqueBackground || _dragStartLocal == null) return;
    final delta = (details.localPosition - _dragStartLocal!) / scale;
    var nx = (_dragOriginX + delta.dx).round().clamp(0, 240);
    var ny = (_dragOriginY + delta.dy).round().clamp(0, 280);
    // Gentle center snap within 3px when guides are active
    if (_showGuides) {
      final bounds = l.displayBounds();
      final centerX = l.isAnalogHand ? nx : (nx + bounds.width / 2).round();
      if ((centerX - 120).abs() <= 3) {
        nx = l.isAnalogHand ? 120 : (120 - bounds.width / 2).round().clamp(0, 240);
      }
      final centerY = l.isAnalogHand ? ny : (ny + bounds.height / 2).round();
      if ((centerY - 140).abs() <= 3) {
        ny = l.isAnalogHand ? 140 : (140 - bounds.height / 2).round().clamp(0, 280);
      }
    }
    if (nx != l.x || ny != l.y) {
      setState(() {
        l.x = nx;
        l.y = ny;
        _markDirty();
      });
    }
  }

  Future<bool> _confirmLeaveIfDirty() async {
    if (!_isDirty) return true;
    final ok = await showCupertinoDialog<bool>(
      context: context,
      builder: (ctx) => CupertinoAlertDialog(
        title: Text(_isTr ? 'Kaydedilmemiş Değişiklikler' : 'Unsaved Changes'),
        content: Padding(
          padding: const EdgeInsets.only(top: 6),
          child: Text(
            _isTr
                ? 'Yaptığın düzenlemeler kaydedilmedi. Çıkmak istediğine emin misin?'
                : 'Your edits are not saved. Discard changes and exit?',
          ),
        ),
        actions: [
          CupertinoDialogAction(
            onPressed: () => Navigator.of(ctx).pop(false),
            child: Text(_isTr ? 'Düzenlemeye Dön' : 'Keep Editing'),
          ),
          CupertinoDialogAction(
            isDestructiveAction: true,
            onPressed: () => Navigator.of(ctx).pop(true),
            child: Text(_isTr ? 'Çık' : 'Discard'),
          ),
        ],
      ),
    );
    return ok == true;
  }

  @override
  Widget build(BuildContext context) {
    final doc = _doc;
    return PopScope(
      canPop: !_isDirty,
      onPopInvokedWithResult: (didPop, _) async {
        if (didPop) return;
        if (await _confirmLeaveIfDirty() && context.mounted) {
          Navigator.of(context).pop();
        }
      },
      child: Scaffold(
        backgroundColor: SolisColors.canvasBlack,
        body: SafeArea(
          child: _loadError != null
              ? _buildErrorState()
              : doc == null
                  ? const Center(child: SolisLoadingIndicator(radius: 14, color: SolisColors.vermilion))
                  : Column(
                      children: [
                        _buildTopBar(doc),
                        _buildCanvasStage(doc),
                        _buildSimulationBar(doc),
                        _buildInspectorTabs(),
                        Expanded(child: _buildInspectorBody(doc)),
                      ],
                    ),
        ),
      ),
    );
  }

  Widget _buildErrorState() {
    return Center(
      child: Padding(
        padding: const EdgeInsets.all(24),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            const Icon(CupertinoIcons.exclamationmark_triangle, color: SolisColors.signalCrimson, size: 36),
            const SizedBox(height: 12),
            Text(
              _isTr ? 'Kadran binary çözülemedi' : 'Could not unpack watchface binary',
              style: const TextStyle(color: SolisColors.inkPrimary, fontSize: 16, fontWeight: FontWeight.w700),
            ),
            const SizedBox(height: 8),
            Text(
              _loadError ?? '',
              textAlign: TextAlign.center,
              style: const TextStyle(color: SolisColors.inkSecondary, fontSize: 12.5),
            ),
            const SizedBox(height: 18),
            SolisPrimaryButton(
              label: _isTr ? 'Geri Dön' : 'Back',
              onPressed: () => Navigator.of(context).pop(),
            ),
          ],
        ),
      ),
    );
  }

  Widget _buildTopBar(EditableWatchfaceDoc doc) {
    return Padding(
      padding: const EdgeInsets.fromLTRB(12, 8, 12, 6),
      child: Row(
        children: [
          _IconPillButton(
            icon: CupertinoIcons.xmark,
            onTap: () async {
              if (await _confirmLeaveIfDirty() && mounted) {
                Navigator.of(context).pop();
              }
            },
          ),
          const SizedBox(width: 8),
          Expanded(
            child: GestureDetector(
              onTap: _renameDialDialog,
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Row(
                    children: [
                      Flexible(
                        child: Text(
                          doc.name,
                          maxLines: 1,
                          overflow: TextOverflow.ellipsis,
                          style: const TextStyle(
                            color: SolisColors.inkPrimary,
                            fontSize: 15,
                            fontWeight: FontWeight.w700,
                            letterSpacing: -0.2,
                          ),
                        ),
                      ),
                      const SizedBox(width: 4),
                      const Icon(CupertinoIcons.pencil, size: 12, color: SolisColors.inkMuted),
                    ],
                  ),
                  Text(
                    '${doc.snNoHex} · ${(_estimatedBinBytes / 1024).toStringAsFixed(1)} KB · ${doc.layers.length} ${_isTr ? "katman" : "layers"}',
                    style: SolisTheme.mono(size: 10, color: SolisColors.inkSecondary),
                  ),
                ],
              ),
            ),
          ),
          if (_undoStack.isNotEmpty) ...[
            _IconPillButton(icon: CupertinoIcons.arrow_uturn_left, onTap: _undo),
            const SizedBox(width: 6),
          ],
          _TextPillButton(
            label: _isTr ? 'Kopya' : 'Copy',
            onTap: _isSaving ? null : () => _compileAndSave(saveAsCopy: true),
          ),
          const SizedBox(width: 6),
          _TextPillButton(
            label: _isSaving ? '...' : (_isTr ? 'Kaydet' : 'Save'),
            accent: true,
            onTap: _isSaving ? null : () => _compileAndSave(saveAsCopy: false),
          ),
          const SizedBox(width: 6),
          _IconPillButton(
            icon: CupertinoIcons.arrow_up_circle_fill,
            accent: true,
            onTap: _isSaving ? null : () => _compileAndSave(saveAsCopy: false, pushAfter: true),
          ),
        ],
      ),
    );
  }

  Widget _buildCanvasStage(EditableWatchfaceDoc doc) {
    final screenSize = MediaQuery.of(context).size;
    // Generous, comfortable editing canvas by default (~224x261) + 1-tap expanded precision view (~282x329)
    final maxByHeight = screenSize.height * (_isExpandedCanvas ? 0.48 : 0.36);
    final maxByWidth = screenSize.width * (_isExpandedCanvas ? 0.78 : 0.62);
    final displayW = math.min(maxByWidth, maxByHeight * (240.0 / 280.0)).clamp(186.0, 312.0);
    final displayH = displayW * (280.0 / 240.0);
    final scale = displayW / 240.0;
    final screenRadius = displayW * (34.0 / 240.0);
    const outerPad = 4.0;
    const innerPad = 1.5;
    final selected = _selectedLayer;

    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 4),
      child: Center(
        child: AnimatedContainer(
          duration: const Duration(milliseconds: 220),
          curve: Curves.easeOutCubic,
          padding: const EdgeInsets.all(outerPad),
          decoration: BoxDecoration(
            borderRadius: BorderRadius.circular(screenRadius + outerPad + innerPad),
            gradient: const LinearGradient(
              begin: Alignment.topLeft,
              end: Alignment.bottomRight,
              colors: [Color(0xFF5A5F70), Color(0xFF1E2028)],
            ),
            boxShadow: const [
              BoxShadow(color: Color(0xAA000000), blurRadius: 20, offset: Offset(0, 8)),
            ],
          ),
          child: Container(
            padding: const EdgeInsets.all(innerPad),
            decoration: BoxDecoration(
              color: const Color(0xFF040406),
              borderRadius: BorderRadius.circular(screenRadius + innerPad),
            ),
            child: GestureDetector(
              onTapDown: (d) => _onCanvasTap(d, scale),
              onPanStart: (d) => _onCanvasDragStart(d, scale),
              onPanUpdate: (d) => _onCanvasDragUpdate(d, scale),
              onPanEnd: (_) => _dragStartLocal = null,
              child: ClipRRect(
                borderRadius: BorderRadius.circular(screenRadius),
                child: SizedBox(
                  width: displayW,
                  height: displayH,
                  child: CustomPaint(
                    painter: _WatchCanvasPainter(
                      image: _previewImage,
                      selectedLayer: selected,
                      showGuides: _showGuides,
                      scale: scale,
                    ),
                  ),
                ),
              ),
            ),
          ),
        ),
      ),
    );
  }

  Widget _buildSimulationBar(EditableWatchfaceDoc doc) {
    return Padding(
      padding: const EdgeInsets.fromLTRB(14, 4, 14, 6),
      child: Row(
        children: [
          _SmallToggleChip(
            icon: _isPlaying ? CupertinoIcons.pause_fill : CupertinoIcons.play_fill,
            label: _isPlaying ? (_isTr ? 'Durdur' : 'Pause') : (_isTr ? 'Canlı' : 'Play'),
            active: _isPlaying,
            onTap: _togglePlayback,
          ),
          const SizedBox(width: 6),
          _SmallToggleChip(
            icon: _isExpandedCanvas
                ? CupertinoIcons.arrow_down_right_arrow_up_left
                : CupertinoIcons.arrow_up_left_arrow_down_right,
            label: _isExpandedCanvas ? (_isTr ? 'Normal' : 'Fit') : (_isTr ? 'Büyüt' : 'Large'),
            active: _isExpandedCanvas,
            onTap: () => setState(() => _isExpandedCanvas = !_isExpandedCanvas),
          ),
          const SizedBox(width: 6),
          _SmallToggleChip(
            icon: CupertinoIcons.grid,
            label: _isTr ? 'Izgara' : 'Grid',
            active: _showGuides,
            onTap: () => setState(() => _showGuides = !_showGuides),
          ),
          const SizedBox(width: 6),
          Expanded(
            child: SingleChildScrollView(
              scrollDirection: Axis.horizontal,
              child: Row(
                children: [
                  _SmallToggleChip(
                    label: '10:09',
                    active: _simHour == 10 && _simMinute == 9,
                    onTap: () {
                      setState(() {
                        _simHour = 10;
                        _simMinute = 9;
                        _simSecond = 36;
                      });
                      _scheduleRender();
                    },
                  ),
                  const SizedBox(width: 5),
                  _SmallToggleChip(
                    label: '23:58',
                    active: _simHour == 23 && _simMinute == 58,
                    onTap: () {
                      setState(() {
                        _simHour = 23;
                        _simMinute = 58;
                        _simSecond = 45;
                      });
                      _scheduleRender();
                    },
                  ),
                  const SizedBox(width: 5),
                  _SmallToggleChip(
                    label: _isTr ? 'Şimdi' : 'Now',
                    active: false,
                    onTap: () {
                      final now = DateTime.now();
                      setState(() {
                        _simHour = now.hour;
                        _simMinute = now.minute;
                        _simSecond = now.second;
                        _simMonth = now.month;
                        _simDay = now.day;
                        _simWeekday = now.weekday % 7;
                      });
                      _scheduleRender();
                    },
                  ),
                ],
              ),
            ),
          ),
        ],
      ),
    );
  }

  Widget _buildInspectorTabs() {
    final labels = _isTr
        ? const ['Katmanlar', 'Konum', 'Görünüm', 'Kareler']
        : const ['Layers', 'Layout', 'Style', 'Frames'];
    return Padding(
      padding: const EdgeInsets.fromLTRB(14, 2, 14, 8),
      child: SolisSegmentedControl(
        selectedIndex: _activeTab,
        labels: labels,
        onChanged: (i) => setState(() => _activeTab = i),
      ),
    );
  }

  Widget _buildInspectorBody(EditableWatchfaceDoc doc) {
    return Container(
      decoration: const BoxDecoration(
        color: SolisColors.surfaceShell,
        borderRadius: BorderRadius.vertical(top: Radius.circular(22)),
        border: Border(top: BorderSide(color: SolisColors.border, width: 0.9)),
      ),
      child: switch (_activeTab) {
        0 => _buildLayersTab(doc),
        1 => _buildGeometryTab(),
        2 => _buildAppearanceTab(),
        _ => _buildFramesAndHeaderTab(doc),
      },
    );
  }

  // ---------------------------------------------------------------------------
  // TAB 0: LAYERS
  // ---------------------------------------------------------------------------
  Widget _buildLayersTab(EditableWatchfaceDoc doc) {
    return ListView(
      padding: const EdgeInsets.fromLTRB(14, 12, 14, 24),
      children: [
        Row(
          children: [
            Expanded(
              child: Text(
                _isTr
                    ? 'Donanım Katmanları (${doc.layers.length})'
                    : 'Hardware Layers (${doc.layers.length})',
                style: const TextStyle(color: SolisColors.inkSecondary, fontSize: 12, fontWeight: FontWeight.w600),
              ),
            ),
            SolisBouncyTap(
              pressedScale: 0.95,
              onTap: _openAddLayerSheet,
              child: Container(
                padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 5),
                decoration: BoxDecoration(
                  color: SolisColors.vermilionSoft,
                  borderRadius: BorderRadius.circular(999),
                  border: Border.all(color: SolisColors.vermilion.withValues(alpha: 0.45)),
                ),
                child: Row(
                  mainAxisSize: MainAxisSize.min,
                  children: [
                    const Icon(CupertinoIcons.plus, size: 13, color: SolisColors.vermilion),
                    const SizedBox(width: 4),
                    Text(
                      _isTr ? 'Katman Ekle' : 'Add Layer',
                      style: const TextStyle(
                        color: SolisColors.vermilion,
                        fontSize: 12,
                        fontWeight: FontWeight.w700,
                      ),
                    ),
                  ],
                ),
              ),
            ),
          ],
        ),
        const SizedBox(height: 10),
        for (var i = 0; i < doc.layers.length; i++) _buildLayerRow(doc, i),
      ],
    );
  }

  Widget _buildLayerRow(EditableWatchfaceDoc doc, int index) {
    final l = doc.layers[index];
    final isSelected = index == _selectedLayerIdx;
    return Padding(
      padding: const EdgeInsets.only(bottom: 8),
      child: GestureDetector(
        onTap: () => setState(() {
          _selectedLayerIdx = index;
          _syncHandToolFromSelected();
        }),
        child: Container(
          padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 10),
          decoration: BoxDecoration(
            color: isSelected ? SolisColors.surfaceElevated : SolisColors.surface,
            borderRadius: BorderRadius.circular(14),
            border: Border.all(
              color: isSelected ? SolisColors.vermilion.withValues(alpha: 0.65) : SolisColors.border,
              width: isSelected ? 1.2 : 0.85,
            ),
          ),
          child: Row(
            children: [
              Container(
                width: 34,
                height: 34,
                alignment: Alignment.center,
                decoration: BoxDecoration(
                  color: isSelected ? SolisColors.vermilionSoft : SolisColors.surfaceShell,
                  borderRadius: BorderRadius.circular(10),
                ),
                child: Text(
                  'T${l.typeId}',
                  style: SolisTheme.mono(
                    size: 11,
                    weight: FontWeight.w700,
                    color: isSelected ? SolisColors.vermilion : SolisColors.inkSecondary,
                  ),
                ),
              ),
              const SizedBox(width: 10),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      _isTr ? l.info.nameTr : l.info.nameEn,
                      maxLines: 1,
                      overflow: TextOverflow.ellipsis,
                      style: TextStyle(
                        color: l.visible ? SolisColors.inkPrimary : SolisColors.inkMuted,
                        fontSize: 13.5,
                        fontWeight: FontWeight.w600,
                      ),
                    ),
                    const SizedBox(height: 2),
                    Text(
                      '${l.width}×${l.height} · (${l.x}, ${l.y}) · ${l.frameCount}f${l.isAnalogHand ? " · piv ${l.pivotY}" : ""}',
                      style: SolisTheme.mono(size: 10.5, color: SolisColors.inkMuted),
                    ),
                  ],
                ),
              ),
              IconButton(
                visualDensity: VisualDensity.compact,
                icon: Icon(
                  l.visible ? CupertinoIcons.eye : CupertinoIcons.eye_slash,
                  size: 17,
                  color: l.visible ? SolisColors.inkSecondary : SolisColors.inkMuted,
                ),
                onPressed: () {
                  _pushUndoSnapshot();
                  setState(() {
                    l.visible = !l.visible;
                    _markDirty();
                  });
                },
              ),
              if (!l.isOpaqueBackground)
                IconButton(
                  visualDensity: VisualDensity.compact,
                  icon: const Icon(CupertinoIcons.trash, size: 16, color: SolisColors.signalCrimson),
                  onPressed: () {
                    _pushUndoSnapshot();
                    setState(() {
                      doc.layers.removeAt(index);
                      _selectedLayerIdx = _selectedLayerIdx.clamp(0, math.max(0, doc.layers.length - 1));
                      _markDirty();
                    });
                  },
                ),
            ],
          ),
        ),
      ),
    );
  }

  // ---------------------------------------------------------------------------
  // TAB 1: GEOMETRY & PHYSICS
  // ---------------------------------------------------------------------------
  Widget _buildGeometryTab() {
    final l = _selectedLayer;
    if (l == null) return const SizedBox.shrink();

    return ListView(
      padding: const EdgeInsets.fromLTRB(14, 12, 14, 28),
      children: [
        _SelectedLayerBanner(layer: l, isTr: _isTr),
        const SizedBox(height: 10),
        if (!l.isOpaqueBackground) ...[
          _NudgeSliderRow(
            label: 'X ${_isTr ? "(Yatay)" : "(Horizontal)"}',
            value: l.x.toDouble(),
            min: 0,
            max: 240,
            unit: 'px',
            onChanged: (v) => setState(() {
              l.x = v.round().clamp(0, 240);
              _markDirty();
            }),
          ),
          _NudgeSliderRow(
            label: 'Y ${_isTr ? "(Dikey)" : "(Vertical)"}',
            value: l.y.toDouble(),
            min: 0,
            max: 280,
            unit: 'px',
            onChanged: (v) => setState(() {
              l.y = v.round().clamp(0, 280);
              _markDirty();
            }),
          ),
          Row(
            children: [
              Expanded(
                child: _ActionOutlineButton(
                  label: _isTr ? 'Yatay Ortala' : 'Center X',
                  icon: CupertinoIcons.arrow_left_right,
                  onTap: () {
                    _pushUndoSnapshot();
                    setState(() {
                      final bw = l.isAnalogHand ? 0 : l.displayBounds().width.round();
                      l.x = (l.isAnalogHand ? 120 : (240 - bw) ~/ 2).clamp(0, 240);
                      _markDirty();
                    });
                  },
                ),
              ),
              const SizedBox(width: 8),
              Expanded(
                child: _ActionOutlineButton(
                  label: _isTr ? 'Dikey Ortala' : 'Center Y',
                  icon: CupertinoIcons.arrow_up_down,
                  onTap: () {
                    _pushUndoSnapshot();
                    setState(() {
                      final bh = l.isAnalogHand ? 0 : l.height;
                      l.y = (l.isAnalogHand ? 140 : (280 - bh) ~/ 2).clamp(0, 280);
                      _markDirty();
                    });
                  },
                ),
              ),
            ],
          ),
          const SizedBox(height: 12),
          Row(
            children: [
              Text(
                _isTr ? 'Boyutlandırma (Sprite W × H)' : 'Resize Sprite (W × H)',
                style: const TextStyle(color: SolisColors.inkSecondary, fontSize: 12, fontWeight: FontWeight.w600),
              ),
              const Spacer(),
              _SmallToggleChip(
                label: _isTr ? 'Oranı Koru' : 'Lock Ratio',
                active: _lockAspect,
                onTap: () => setState(() => _lockAspect = !_lockAspect),
              ),
            ],
          ),
          const SizedBox(height: 6),
          _NudgeSliderRow(
            label: _isTr ? 'Genişlik (W)' : 'Width (W)',
            value: l.width.toDouble(),
            min: 4,
            max: 240,
            unit: 'px',
            onChanged: (v) {
              final nw = v.round().clamp(4, 240);
              final nh = _lockAspect && l.width > 0 ? (l.height * nw / l.width).round().clamp(4, 280) : l.height;
              setState(() {
                l.resizeFrames(nw, nh);
                _markDirty();
              });
            },
          ),
          _NudgeSliderRow(
            label: _isTr ? 'Yükseklik (H)' : 'Height (H)',
            value: l.height.toDouble(),
            min: 4,
            max: 280,
            unit: 'px',
            onChanged: (v) {
              final nh = v.round().clamp(4, 280);
              final nw = _lockAspect && l.height > 0 ? (l.width * nh / l.height).round().clamp(4, 240) : l.width;
              setState(() {
                l.resizeFrames(nw, nh);
                _markDirty();
              });
            },
          ),
        ],
        if (l.isAnalogHand) ...[
          const SizedBox(height: 6),
          _NudgeSliderRow(
            label: _isTr ? 'Dönüş Ekseni (Y)' : 'Rotation Pivot Y',
            value: l.pivotY.toDouble(),
            min: 2,
            max: math.max(4, l.height - 2).toDouble(),
            unit: 'px',
            onChanged: (v) => setState(() {
              l.pivotY = v.round();
              _markDirty();
            }),
          ),
        ],
        if (l.frameCount > 1 && (l.typeId == 17 || l.typeId == 24 || l.typeId == 29 || l.typeId == 51)) ...[
          const SizedBox(height: 6),
          _NudgeSliderRow(
            label: _isTr ? 'Animasyon Aralığı' : 'Animation Interval',
            value: (l.animationTime == 0 ? 500 : l.animationTime).toDouble().clamp(100, 2000),
            min: 100,
            max: 2000,
            step: 50,
            unit: 'ms',
            onChanged: (v) => setState(() {
              l.animationTime = v.round();
              _markDirty(render: false);
            }),
          ),
        ],
        const SizedBox(height: 10),
        Row(
          children: [
            Expanded(
              child: _ActionOutlineButton(
                label: _isTr ? 'Yatay Çevir' : 'Flip H',
                icon: CupertinoIcons.arrow_right_arrow_left,
                active: l.flipH,
                onTap: () {
                  _pushUndoSnapshot();
                  setState(() {
                    l.flipH = !l.flipH;
                    _markDirty();
                  });
                },
              ),
            ),
            const SizedBox(width: 8),
            Expanded(
              child: _ActionOutlineButton(
                label: _isTr ? 'Dikey Çevir' : 'Flip V',
                icon: CupertinoIcons.arrow_up_arrow_down,
                active: l.flipV,
                onTap: () {
                  _pushUndoSnapshot();
                  setState(() {
                    l.flipV = !l.flipV;
                    _markDirty();
                  });
                },
              ),
            ),
          ],
        ),
      ],
    );
  }

  // ---------------------------------------------------------------------------
  // TAB 2: APPEARANCE, COLOR GRADING, FONTS, HANDS & BG PHOTO
  // ---------------------------------------------------------------------------
  Widget _buildAppearanceTab() {
    final l = _selectedLayer;
    if (l == null) return const SizedBox.shrink();
    final g = l.grade;

    return ListView(
      padding: const EdgeInsets.fromLTRB(14, 12, 14, 28),
      children: [
        _SelectedLayerBanner(layer: l, isTr: _isTr),
        const SizedBox(height: 10),

        // Background photo / solid fill controls
        if (l.isOpaqueBackground) ...[
          Row(
            children: [
              Expanded(
                child: _ActionOutlineButton(
                  label: _isTr ? 'Galeriden Fotoğraf Seç' : 'Replace Photo',
                  icon: CupertinoIcons.photo,
                  onTap: _replaceBackgroundFromGallery,
                ),
              ),
              const SizedBox(width: 8),
              Expanded(
                child: _ActionOutlineButton(
                  label: _isTr ? 'AMOLED Siyah' : 'AMOLED Black',
                  icon: CupertinoIcons.moon_fill,
                  onTap: () => _fillBackgroundSolidColor(Colors.black),
                ),
              ),
            ],
          ),
          const SizedBox(height: 12),
        ],

        // Recolor tint swatches (works on ANY layer!)
        Row(
          children: [
            Text(
              _isTr ? 'Renk Boyama (Tonlama)' : 'Recolor Tint',
              style: const TextStyle(color: SolisColors.inkSecondary, fontSize: 12, fontWeight: FontWeight.w600),
            ),
            const Spacer(),
            if (!g.isIdentity)
              GestureDetector(
                onTap: () => setState(() {
                  l.grade = const LayerColorGrade();
                  _markDirty();
                }),
                child: Text(
                  _isTr ? 'Sıfırla' : 'Reset',
                  style: const TextStyle(color: SolisColors.vermilion, fontSize: 12, fontWeight: FontWeight.w700),
                ),
              ),
          ],
        ),
        const SizedBox(height: 8),
        _ColorSwatchBar(
          colors: _palette,
          selected: g.tintColor,
          allowClear: true,
          onSelected: (c) => setState(() {
            if (c == null) {
              l.grade = g.copyWith(clearTint: true);
            } else {
              l.grade = g.copyWith(
                tintColor: c,
                tintStrength: g.tintStrength < 0.15 ? 0.85 : g.tintStrength,
              );
            }
            _markDirty();
          }),
        ),
        if (g.tintColor != null) ...[
          const SizedBox(height: 6),
          _NudgeSliderRow(
            label: _isTr ? 'Boyama Gücü' : 'Tint Strength',
            value: g.tintStrength * 100,
            min: 0,
            max: 100,
            step: 5,
            unit: '%',
            onChanged: (v) => setState(() {
              l.grade = g.copyWith(tintStrength: v / 100.0);
              _markDirty();
            }),
          ),
        ],
        const SizedBox(height: 6),
        _NudgeSliderRow(
          label: _isTr ? 'Parlaklık' : 'Brightness',
          value: g.brightness * 100,
          min: -60,
          max: 60,
          step: 5,
          unit: '%',
          onChanged: (v) => setState(() {
            l.grade = g.copyWith(brightness: v / 100.0);
            _markDirty();
          }),
        ),
        _NudgeSliderRow(
          label: _isTr ? 'Kontrast' : 'Contrast',
          value: g.contrast * 100,
          min: 40,
          max: 200,
          step: 5,
          unit: '%',
          onChanged: (v) => setState(() {
            l.grade = g.copyWith(contrast: v / 100.0);
            _markDirty();
          }),
        ),
        _NudgeSliderRow(
          label: _isTr ? 'Doygunluk' : 'Saturation',
          value: g.saturation * 100,
          min: 0,
          max: 200,
          step: 5,
          unit: '%',
          onChanged: (v) => setState(() {
            l.grade = g.copyWith(saturation: v / 100.0);
            _markDirty();
          }),
        ),
        _NudgeSliderRow(
          label: _isTr ? 'Renk Kaydırma (Hue)' : 'Hue Shift',
          value: g.hueShift,
          min: -180,
          max: 180,
          step: 5,
          unit: '°',
          onChanged: (v) => setState(() {
            l.grade = g.copyWith(hueShift: v);
            _markDirty();
          }),
        ),
        if (l.isOpaqueBackground) ...[
          _NudgeSliderRow(
            label: _isTr ? 'Arka Plan Karartma' : 'Darken Overlay',
            value: g.darkenOverlay * 100,
            min: 0,
            max: 85,
            step: 5,
            unit: '%',
            onChanged: (v) => setState(() {
              l.grade = g.copyWith(darkenOverlay: v / 100.0);
              _markDirty();
            }),
          ),
          _NudgeSliderRow(
            label: _isTr ? 'Vinyet (Kenar Gölgesi)' : 'Vignette',
            value: g.vignette * 100,
            min: 0,
            max: 85,
            step: 5,
            unit: '%',
            onChanged: (v) => setState(() {
              l.grade = g.copyWith(vignette: v / 100.0);
              _markDirty();
            }),
          ),
        ],

        // Context-aware Sprite Re-generator: Analog Hands
        if (l.isAnalogHand) ...[
          const SizedBox(height: 14),
          _SectionDividerTitle(title: _isTr ? 'İbreyi Baştan Tasarla' : 'Redesign Analog Hand'),
          const SizedBox(height: 8),
          Wrap(
            spacing: 6,
            runSpacing: 6,
            children: [
              for (final st in BinaryHandStyle.values)
                _SmallToggleChip(
                  label: st.name.toUpperCase(),
                  active: _handStyle == st,
                  onTap: () => setState(() => _handStyle = st),
                ),
            ],
          ),
          const SizedBox(height: 8),
          _NudgeSliderRow(
            label: _isTr ? 'İbre Uzunluğu' : 'Blade Length',
            value: _handLengthUp.toDouble(),
            min: 24,
            max: 120,
            unit: 'px',
            onChanged: (v) => setState(() => _handLengthUp = v.round()),
          ),
          _NudgeSliderRow(
            label: _isTr ? 'Kuyruk Uzunluğu' : 'Counterweight Tail',
            value: _handTailDown.toDouble(),
            min: 4,
            max: 42,
            unit: 'px',
            onChanged: (v) => setState(() => _handTailDown = v.round()),
          ),
          _NudgeSliderRow(
            label: _isTr ? 'Kalınlık (Yarı Genişlik)' : 'Half Width',
            value: _handHalfW.toDouble(),
            min: 2,
            max: 14,
            unit: 'px',
            onChanged: (v) => setState(() => _handHalfW = v.round()),
          ),
          Text(_isTr ? 'Ana Renk' : 'Primary Color', style: const TextStyle(color: SolisColors.inkMuted, fontSize: 11)),
          const SizedBox(height: 6),
          _ColorSwatchBar(
            colors: _palette,
            selected: _handFill,
            onSelected: (c) {
              if (c != null) setState(() => _handFill = c);
            },
          ),
          const SizedBox(height: 8),
          Text(_isTr ? 'Vurgu / Fosfor Rengi' : 'Accent / Lume Color', style: const TextStyle(color: SolisColors.inkMuted, fontSize: 11)),
          const SizedBox(height: 6),
          _ColorSwatchBar(
            colors: _palette,
            selected: _handAccent,
            onSelected: (c) {
              if (c != null) setState(() => _handAccent = c);
            },
          ),
          const SizedBox(height: 12),
          SolisPrimaryButton(
            label: _isTr ? 'İbreyi Yeniden Oluştur' : 'Regenerate Hand',
            icon: CupertinoIcons.wand_stars,
            onPressed: _rerenderSelectedHandLayer,
          ),
        ],

        // Context-aware Sprite Re-generator: Digits / Weekday / Month / AM-PM / %
        if (!l.isOpaqueBackground && !l.isAnalogHand && (l.info.isNumeric14 || l.typeId == 15 || l.typeId == 12 || l.typeId == 16 || l.typeId == 34)) ...[
          const SizedBox(height: 14),
          _SectionDividerTitle(title: _isTr ? 'Yazı Tipini & Rakamları Yeniden Çiz' : 'Regenerate Typography'),
          const SizedBox(height: 8),
          Wrap(
            spacing: 6,
            runSpacing: 6,
            children: [
              for (final fs in BinaryFontStyle.values)
                _SmallToggleChip(
                  label: fs.name.toUpperCase(),
                  active: _fontStyle == fs,
                  onTap: () => setState(() => _fontStyle = fs),
                ),
              _SmallToggleChip(
                label: _isTr ? 'Eğik Yazı' : 'Italic',
                active: _glyphItalic,
                onTap: () => setState(() => _glyphItalic = !_glyphItalic),
              ),
            ],
          ),
          const SizedBox(height: 8),
          Text(_isTr ? 'Yazı Rengi' : 'Fill Color', style: const TextStyle(color: SolisColors.inkMuted, fontSize: 11)),
          const SizedBox(height: 6),
          _ColorSwatchBar(
            colors: _palette,
            selected: _glyphFill,
            onSelected: (c) {
              if (c != null) setState(() => _glyphFill = c);
            },
          ),
          const SizedBox(height: 8),
          _NudgeSliderRow(
            label: _isTr ? 'Dış Çizgi' : 'Stroke Outline',
            value: _glyphStrokeW,
            min: 0,
            max: 4,
            step: 0.5,
            unit: 'px',
            onChanged: (v) => setState(() => _glyphStrokeW = v),
          ),
          _NudgeSliderRow(
            label: _isTr ? 'Neon Parlama' : 'Neon Glow',
            value: _glyphGlow,
            min: 0,
            max: 6,
            step: 0.5,
            unit: 'px',
            onChanged: (v) => setState(() => _glyphGlow = v),
          ),
          _NudgeSliderRow(
            label: _isTr ? 'Harf Ölçeği' : 'Glyph Scale',
            value: _glyphScale * 100,
            min: 55,
            max: 105,
            step: 5,
            unit: '%',
            onChanged: (v) => setState(() => _glyphScale = v / 100.0),
          ),
          const SizedBox(height: 8),
          SolisPrimaryButton(
            label: _isTr ? 'Tüm Kareleri Yeniden Çiz (${l.frameCount}f)' : 'Regenerate All Frames (${l.frameCount}f)',
            icon: CupertinoIcons.textformat,
            onPressed: _rerenderSelectedTextLayer,
          ),
        ],
      ],
    );
  }

  // ---------------------------------------------------------------------------
  // TAB 3: FRAMES & BINARY HEADER INSPECTOR
  // ---------------------------------------------------------------------------
  Widget _buildFramesAndHeaderTab(EditableWatchfaceDoc doc) {
    final l = _selectedLayer;
    if (l == null) return const SizedBox.shrink();

    return ListView(
      padding: const EdgeInsets.fromLTRB(14, 12, 14, 28),
      children: [
        _SelectedLayerBanner(layer: l, isTr: _isTr),
        const SizedBox(height: 10),
        Text(
          _isTr
              ? 'Kare Müfettişi (${l.frameCount} kare · ${l.width}×${l.height} px)'
              : 'Frame Inspector (${l.frameCount} frames · ${l.width}×${l.height} px)',
          style: const TextStyle(color: SolisColors.inkSecondary, fontSize: 12, fontWeight: FontWeight.w600),
        ),
        const SizedBox(height: 8),
        SizedBox(
          height: 112,
          child: ListView.separated(
            scrollDirection: Axis.horizontal,
            itemCount: l.frameCount,
            separatorBuilder: (_, _) => const SizedBox(width: 8),
            itemBuilder: (ctx, fi) {
              return Container(
                width: 82,
                padding: const EdgeInsets.all(6),
                decoration: BoxDecoration(
                  color: SolisColors.surface,
                  borderRadius: BorderRadius.circular(12),
                  border: Border.all(color: SolisColors.border),
                ),
                child: Column(
                  children: [
                    Expanded(
                      child: _RgbaFrameThumbnail(
                        rgba: l.renderedFrameRgba(fi),
                        width: l.width,
                        height: l.height,
                      ),
                    ),
                    const SizedBox(height: 4),
                    Row(
                      mainAxisAlignment: MainAxisAlignment.spaceBetween,
                      children: [
                        Text('#$fi', style: SolisTheme.mono(size: 10, color: SolisColors.inkSecondary)),
                        GestureDetector(
                          onTap: () => _replaceSingleFrameFromGallery(fi),
                          child: const Icon(CupertinoIcons.photo, size: 13, color: SolisColors.vermilion),
                        ),
                        if (l.frameCount > 1)
                          GestureDetector(
                            onTap: () {
                              _pushUndoSnapshot();
                              setState(() {
                                l.rawFramesRgba.removeAt(fi);
                                _markDirty();
                              });
                            },
                            child: const Icon(CupertinoIcons.trash, size: 13, color: SolisColors.signalCrimson),
                          ),
                      ],
                    ),
                  ],
                ),
              );
            },
          ),
        ),
        const SizedBox(height: 16),
        _SectionDividerTitle(title: _isTr ? 'Kadran Başlığı & Donanım Bilgisi' : 'Binary Header & Specs'),
        const SizedBox(height: 8),
        Container(
          padding: const EdgeInsets.all(12),
          decoration: BoxDecoration(
            color: SolisColors.surface,
            borderRadius: BorderRadius.circular(14),
            border: Border.all(color: SolisColors.border),
          ),
          child: Column(
            children: [
              _HeaderSpecRow(
                label: _isTr ? 'Seri Kimliği (snNo)' : 'Serial ID (snNo)',
                value: doc.snNoHex,
                onTap: _editSnNoDialog,
              ),
              const Divider(color: SolisColors.border, height: 14),
              _HeaderSpecRow(
                label: _isTr ? 'Sıkıştırma' : 'Compression',
                value: _isTr ? 'Donanım RLE (RGB565)' : 'RLE cm=2 (Hardware RGB565-BE)',
              ),
              const Divider(color: SolisColors.border, height: 14),
              _HeaderSpecRow(
                label: _isTr ? 'Ekran / Katman' : 'Resolution / Layers',
                value: '240×280 · ${doc.layers.where((e) => e.visible).length} ${_isTr ? "aktif" : "active"}',
              ),
              const Divider(color: SolisColors.border, height: 14),
              _HeaderSpecRow(
                label: _isTr ? 'Toplam Kare' : 'Total Sprite Frames',
                value: '${doc.layers.fold<int>(0, (sum, e) => sum + e.frameCount)}',
              ),
            ],
          ),
        ),
      ],
    );
  }
}

// -----------------------------------------------------------------------------
// CANVAS PAINTER & SMALL REUSABLE CONTROLS
// -----------------------------------------------------------------------------

class _WatchCanvasPainter extends CustomPainter {
  _WatchCanvasPainter({
    required this.image,
    required this.selectedLayer,
    required this.showGuides,
    required this.scale,
  });

  final ui.Image? image;
  final EditableWatchfaceLayer? selectedLayer;
  final bool showGuides;
  final double scale;

  @override
  void paint(Canvas canvas, Size size) {
    canvas.drawRect(Offset.zero & size, Paint()..color = Colors.black);
    if (image != null) {
      canvas.drawImageRect(
        image!,
        const Rect.fromLTWH(0, 0, 240, 280),
        Offset.zero & size,
        Paint()..filterQuality = FilterQuality.medium,
      );
    }

    if (showGuides) {
      final guidePaint = Paint()
        ..color = const Color(0x55FFFFFF)
        ..strokeWidth = 0.8
        ..style = PaintingStyle.stroke;
      // Center crosshairs
      canvas.drawLine(Offset(size.width / 2, 0), Offset(size.width / 2, size.height), guidePaint);
      canvas.drawLine(Offset(0, size.height / 2), Offset(size.width, size.height / 2), guidePaint);
      // 38px corner bezel safe zone
      canvas.drawRRect(
        RRect.fromRectAndRadius(
          Rect.fromLTWH(8 * scale, 8 * scale, 224 * scale, 264 * scale),
          Radius.circular(36 * scale),
        ),
        Paint()
          ..color = const Color(0x6638F8C6)
          ..strokeWidth = 0.9
          ..style = PaintingStyle.stroke,
      );
    }

    final sel = selectedLayer;
    if (sel != null && !sel.isOpaqueBackground && sel.visible) {
      final b = sel.displayBounds();
      final r = Rect.fromLTWH(b.left * scale, b.top * scale, b.width * scale, b.height * scale);
      canvas.drawRect(
        r,
        Paint()
          ..color = SolisColors.vermilion
          ..strokeWidth = 1.4
          ..style = PaintingStyle.stroke,
      );
      if (sel.isAnalogHand) {
        final pivot = Offset(sel.x * scale, sel.y * scale);
        canvas.drawCircle(pivot, 3.5, Paint()..color = SolisColors.vermilion);
      }
    }
  }

  @override
  bool shouldRepaint(covariant _WatchCanvasPainter oldDelegate) =>
      oldDelegate.image != image ||
      oldDelegate.selectedLayer != selectedLayer ||
      oldDelegate.showGuides != showGuides;
}

class _RgbaFrameThumbnail extends StatefulWidget {
  const _RgbaFrameThumbnail({
    required this.rgba,
    required this.width,
    required this.height,
  });

  final Uint8List rgba;
  final int width;
  final int height;

  @override
  State<_RgbaFrameThumbnail> createState() => _RgbaFrameThumbnailState();
}

class _RgbaFrameThumbnailState extends State<_RgbaFrameThumbnail> {
  ui.Image? _img;

  @override
  void initState() {
    super.initState();
    _decode();
  }

  @override
  void didUpdateWidget(covariant _RgbaFrameThumbnail oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (oldWidget.rgba != widget.rgba || oldWidget.width != widget.width || oldWidget.height != widget.height) {
      _decode();
    }
  }

  @override
  void dispose() {
    _img?.dispose();
    super.dispose();
  }

  void _decode() {
    final c = Completer<ui.Image>();
    ui.decodeImageFromPixels(widget.rgba, widget.width, widget.height, ui.PixelFormat.rgba8888, c.complete);
    c.future.then((img) {
      if (!mounted) {
        img.dispose();
        return;
      }
      final old = _img;
      setState(() => _img = img);
      old?.dispose();
    });
  }

  @override
  Widget build(BuildContext context) {
    return Container(
      width: double.infinity,
      decoration: BoxDecoration(
        color: const Color(0xFF14161D),
        borderRadius: BorderRadius.circular(8),
      ),
      child: _img == null
          ? const SizedBox.shrink()
          : RawImage(image: _img, fit: BoxFit.contain),
    );
  }
}

class _SelectedLayerBanner extends StatelessWidget {
  const _SelectedLayerBanner({required this.layer, required this.isTr});

  final EditableWatchfaceLayer layer;
  final bool isTr;

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 8),
      decoration: BoxDecoration(
        color: SolisColors.surface,
        borderRadius: BorderRadius.circular(12),
        border: Border.all(color: SolisColors.vermilion.withValues(alpha: 0.35)),
      ),
      child: Row(
        children: [
          Text(
            'T${layer.typeId}',
            style: SolisTheme.mono(size: 11, weight: FontWeight.w700, color: SolisColors.vermilion),
          ),
          const SizedBox(width: 8),
          Expanded(
            child: Text(
              isTr ? layer.info.nameTr : layer.info.nameEn,
              style: const TextStyle(color: SolisColors.inkPrimary, fontSize: 13, fontWeight: FontWeight.w700),
            ),
          ),
          Text(
            '${layer.width}×${layer.height}',
            style: SolisTheme.mono(size: 11, color: SolisColors.inkSecondary),
          ),
        ],
      ),
    );
  }
}

class _NudgeSliderRow extends StatelessWidget {
  const _NudgeSliderRow({
    required this.label,
    required this.value,
    required this.min,
    required this.max,
    required this.onChanged,
    this.step = 1,
    this.unit = '',
  });

  final String label;
  final double value;
  final double min;
  final double max;
  final double step;
  final String unit;
  final ValueChanged<double> onChanged;

  @override
  Widget build(BuildContext context) {
    final clamped = value.clamp(min, max);
    final display = step < 1 ? clamped.toStringAsFixed(1) : clamped.round().toString();
    return Padding(
      padding: const EdgeInsets.only(bottom: 6),
      child: Column(
        children: [
          Row(
            children: [
              Text(label, style: const TextStyle(color: SolisColors.inkSecondary, fontSize: 12, fontWeight: FontWeight.w600)),
              const Spacer(),
              _TinyStepBtn(
                label: '−',
                onTap: () => onChanged((clamped - step).clamp(min, max)),
              ),
              const SizedBox(width: 6),
              SizedBox(
                width: 56,
                child: Text(
                  '$display$unit',
                  textAlign: TextAlign.center,
                  style: SolisTheme.mono(size: 11.5, weight: FontWeight.w700, color: SolisColors.inkPrimary),
                ),
              ),
              const SizedBox(width: 6),
              _TinyStepBtn(
                label: '+',
                onTap: () => onChanged((clamped + step).clamp(min, max)),
              ),
            ],
          ),
          SliderTheme(
            data: SliderTheme.of(context).copyWith(
              activeTrackColor: SolisColors.vermilion,
              inactiveTrackColor: SolisColors.surfaceHighest,
              thumbColor: Colors.white,
              trackHeight: 3,
              thumbShape: const RoundSliderThumbShape(enabledThumbRadius: 7),
              overlayShape: const RoundSliderOverlayShape(overlayRadius: 14),
            ),
            child: Slider(
              value: clamped,
              min: min,
              max: max,
              onChanged: onChanged,
            ),
          ),
        ],
      ),
    );
  }
}

class _TinyStepBtn extends StatelessWidget {
  const _TinyStepBtn({required this.label, required this.onTap});

  final String label;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    return GestureDetector(
      onTap: onTap,
      child: Container(
        width: 24,
        height: 22,
        alignment: Alignment.center,
        decoration: BoxDecoration(
          color: SolisColors.surfaceElevated,
          borderRadius: BorderRadius.circular(6),
          border: Border.all(color: SolisColors.border),
        ),
        child: Text(label, style: const TextStyle(color: SolisColors.inkPrimary, fontSize: 13, fontWeight: FontWeight.w700)),
      ),
    );
  }
}

class _ColorSwatchBar extends StatelessWidget {
  const _ColorSwatchBar({
    required this.colors,
    required this.selected,
    required this.onSelected,
    this.allowClear = false,
  });

  final List<Color> colors;
  final Color? selected;
  final ValueChanged<Color?> onSelected;
  final bool allowClear;

  @override
  Widget build(BuildContext context) {
    return SingleChildScrollView(
      scrollDirection: Axis.horizontal,
      child: Row(
        children: [
          if (allowClear)
            Padding(
              padding: const EdgeInsets.only(right: 8),
              child: GestureDetector(
                onTap: () => onSelected(null),
                child: Container(
                  width: 28,
                  height: 28,
                  alignment: Alignment.center,
                  decoration: BoxDecoration(
                    shape: BoxShape.circle,
                    color: SolisColors.surface,
                    border: Border.all(
                      color: selected == null ? SolisColors.vermilion : SolisColors.borderStrong,
                      width: selected == null ? 2 : 1,
                    ),
                  ),
                  child: const Icon(CupertinoIcons.nosign, size: 13, color: SolisColors.inkSecondary),
                ),
              ),
            ),
          for (final c in colors)
            Padding(
              padding: const EdgeInsets.only(right: 8),
              child: GestureDetector(
                onTap: () => onSelected(c),
                child: Container(
                  width: 28,
                  height: 28,
                  decoration: BoxDecoration(
                    shape: BoxShape.circle,
                    color: c,
                    border: Border.all(
                      color: selected?.toARGB32() == c.toARGB32() ? SolisColors.vermilion : const Color(0x44FFFFFF),
                      width: selected?.toARGB32() == c.toARGB32() ? 2.4 : 1,
                    ),
                  ),
                ),
              ),
            ),
        ],
      ),
    );
  }
}

class _ActionOutlineButton extends StatelessWidget {
  const _ActionOutlineButton({
    required this.label,
    required this.icon,
    required this.onTap,
    this.active = false,
  });

  final String label;
  final IconData icon;
  final VoidCallback onTap;
  final bool active;

  @override
  Widget build(BuildContext context) {
    return SolisBouncyTap(
      pressedScale: 0.97,
      onTap: onTap,
      child: Container(
        padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 9),
        decoration: BoxDecoration(
          color: active ? SolisColors.vermilionSoft : SolisColors.surface,
          borderRadius: BorderRadius.circular(12),
          border: Border.all(color: active ? SolisColors.vermilion : SolisColors.border),
        ),
        child: Row(
          mainAxisAlignment: MainAxisAlignment.center,
          children: [
            Icon(icon, size: 14, color: active ? SolisColors.vermilion : SolisColors.inkSecondary),
            const SizedBox(width: 6),
            Flexible(
              child: Text(
                label,
                maxLines: 1,
                overflow: TextOverflow.ellipsis,
                style: TextStyle(
                  color: active ? SolisColors.vermilion : SolisColors.inkPrimary,
                  fontSize: 12,
                  fontWeight: FontWeight.w600,
                ),
              ),
            ),
          ],
        ),
      ),
    );
  }
}

class _SmallToggleChip extends StatelessWidget {
  const _SmallToggleChip({
    required this.label,
    required this.active,
    required this.onTap,
    this.icon,
  });

  final String label;
  final bool active;
  final VoidCallback onTap;
  final IconData? icon;

  @override
  Widget build(BuildContext context) {
    return GestureDetector(
      onTap: onTap,
      child: Container(
        padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 5),
        decoration: BoxDecoration(
          color: active ? SolisColors.vermilionSoft : SolisColors.surface,
          borderRadius: BorderRadius.circular(999),
          border: Border.all(color: active ? SolisColors.vermilion : SolisColors.border),
        ),
        child: Row(
          mainAxisSize: MainAxisSize.min,
          children: [
            if (icon != null) ...[
              Icon(icon, size: 12, color: active ? SolisColors.vermilion : SolisColors.inkSecondary),
              const SizedBox(width: 4),
            ],
            Text(
              label,
              style: TextStyle(
                color: active ? SolisColors.vermilion : SolisColors.inkSecondary,
                fontSize: 11.5,
                fontWeight: FontWeight.w600,
              ),
            ),
          ],
        ),
      ),
    );
  }
}

class _IconPillButton extends StatelessWidget {
  const _IconPillButton({
    required this.icon,
    required this.onTap,
    this.accent = false,
  });

  final IconData icon;
  final VoidCallback? onTap;
  final bool accent;

  @override
  Widget build(BuildContext context) {
    return SolisBouncyTap(
      pressedScale: 0.92,
      onTap: onTap,
      child: Container(
        width: 34,
        height: 34,
        decoration: BoxDecoration(
          color: accent ? SolisColors.vermilion : SolisColors.surfaceElevated,
          shape: BoxShape.circle,
        ),
        child: Icon(icon, size: 17, color: accent ? Colors.white : SolisColors.inkSecondary),
      ),
    );
  }
}

class _TextPillButton extends StatelessWidget {
  const _TextPillButton({
    required this.label,
    required this.onTap,
    this.accent = false,
  });

  final String label;
  final VoidCallback? onTap;
  final bool accent;

  @override
  Widget build(BuildContext context) {
    return SolisBouncyTap(
      pressedScale: 0.94,
      onTap: onTap,
      child: Container(
        padding: const EdgeInsets.symmetric(horizontal: 11, vertical: 7),
        decoration: BoxDecoration(
          color: accent ? SolisColors.vermilionSoft : SolisColors.surfaceElevated,
          borderRadius: BorderRadius.circular(999),
          border: Border.all(color: accent ? SolisColors.vermilion.withValues(alpha: 0.55) : SolisColors.border),
        ),
        child: Text(
          label,
          style: TextStyle(
            color: accent ? SolisColors.vermilion : SolisColors.inkPrimary,
            fontSize: 12,
            fontWeight: FontWeight.w700,
          ),
        ),
      ),
    );
  }
}

class _SectionDividerTitle extends StatelessWidget {
  const _SectionDividerTitle({required this.title});

  final String title;

  @override
  Widget build(BuildContext context) {
    return Text(
      title,
      style: const TextStyle(
        color: SolisColors.inkPrimary,
        fontSize: 13.5,
        fontWeight: FontWeight.w700,
        letterSpacing: -0.2,
      ),
    );
  }
}

class _HeaderSpecRow extends StatelessWidget {
  const _HeaderSpecRow({
    required this.label,
    required this.value,
    this.onTap,
  });

  final String label;
  final String value;
  final VoidCallback? onTap;

  @override
  Widget build(BuildContext context) {
    return GestureDetector(
      onTap: onTap,
      child: Row(
        children: [
          Text(label, style: const TextStyle(color: SolisColors.inkSecondary, fontSize: 12.5)),
          const Spacer(),
          Text(
            value,
            style: SolisTheme.mono(
              size: 12,
              weight: FontWeight.w600,
              color: onTap != null ? SolisColors.vermilion : SolisColors.inkPrimary,
            ),
          ),
          if (onTap != null) ...[
            const SizedBox(width: 4),
            const Icon(CupertinoIcons.pencil, size: 12, color: SolisColors.vermilion),
          ],
        ],
      ),
    );
  }
}
