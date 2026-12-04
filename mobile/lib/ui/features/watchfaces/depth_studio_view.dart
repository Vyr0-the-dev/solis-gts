import 'dart:async';
import 'dart:io';
import 'dart:math' as math;
import 'dart:ui' as ui;

import 'package:file_picker/file_picker.dart';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:image_picker/image_picker.dart';

import '../../../data/repositories/watch_repository.dart';
import '../../../data/services/native_studio_service.dart';
import '../../../domain/watchface/depth_watchface_compiler.dart';
import '../../core/solis_motion.dart';
import '../../core/solis_theme.dart';
import '../../core/solis_widgets.dart';
import '../../core/watchface_preview_image.dart';
import 'studio_canvas_editor_view.dart';
import 'turbo_upload_sheet.dart';

/// PRO Layer-Centric Watchface Studio v3.0 (`Kadran Stüdyosu`):
/// - Tap ANY element on the Watch Preview (or choose from the Layer Dropdown) to inspect ONLY
///   that element's dedicated options (`Saat`, `Saniye`, `Tarih`, `Zemin & Kasa`, or any of the
///   `10 Donanım Telemetri Bileşeni`!).
/// - Clean Dropdown Selectors (`SolisDropdownField`) with live visual icons/specimens instead of
///   cluttered pill walls.
/// - Enable up to ALL 10 verified QCY Watch GTS hardware telemetry & progress widgets at once,
///   each with independent layout mode, custom vector icon variant, container style, font, color,
///   scale, and `(X, Y)` position!
class DepthStudioView extends StatefulWidget {
  const DepthStudioView({super.key, required this.controller});

  final SolisWatchController controller;

  @override
  State<DepthStudioView> createState() => _DepthStudioViewState();
}

class _DepthStudioViewState extends State<DepthStudioView> {
  final ImagePicker _picker = ImagePicker();
  final TextEditingController _nameController = TextEditingController();
  final math.Random _rng = math.Random();

  // Active selected layer driving the entire contextual inspector!
  StudioLayerTarget _selectedLayer = const StudioLayerTarget.clock();
  bool _expandedPreview = false;

  // 30-step Undo / Redo stack
  final List<DepthStudioConfig> _undoStack = [];
  final List<DepthStudioConfig> _redoStack = [];
  DepthStudioConfig? _gestureBeforeConfig;

  // Direct watch drag state
  double _dragAccumX = 0.0;
  double _dragAccumY = 0.0;
  bool _snapX = false;
  bool _snapY = false;

  SegmentedPhotoResult? _segmented;
  List<Uint8List>? _rawGifFrames;
  List<ui.Image> _filteredGifImages = const [];
  ui.Image? _bgImage;
  ui.Image? _fgImage;
  ui.Image? _fgTintImage;
  bool _showMaskOverlay = false;
  double _liveMaskCoverage = 0.0;

  bool _maskRebuildInFlight = false;
  int? _queuedMaskThreshold;
  bool _bgRebuildInFlight = false;
  bool _bgRebuildQueued = false;

  Timer? _animTimer;
  int _animTick = 0;
  bool _isPreviewPlaying = true;

  DepthStudioConfig _config = const DepthStudioConfig(
    name: '',
    backgroundPreset: StudioBackgroundPreset.emeraldFume,
    bezelStyle: StudioBezelStyle.hairlineRim,
    layout: StudioClockLayout.stacked,
    analogStyle: StudioAnalogStyle.sword,
    fontStyle: DepthFontStyle.grotesk,
    digitTreatment: StudioDigitTreatment.softGlow,
    clockSize: StudioClockSize.medium,
    clockColor: Color(0xFFF5F6F8),
    accentColor: Color(0xFFF0442C),
    enableDepthLayer: true,
    clockTopY: 48,
    maskThreshold: 140,
    bgDimming: 0.14,
    showDate: true,
    showLiveSeconds: true,
    secondsContainerStyle: StudioComplicationStyle.glassPill,
    complications: [
      StudioComplication.battery,
      StudioComplication.steps,
      StudioComplication.heartRate,
    ],
    complicationStyle: StudioComplicationStyle.glassPill,
  );

  bool _isSegmenting = false;
  bool _isCompiling = false;
  String? _error;

  @override
  void initState() {
    super.initState();
    _scheduleBackgroundPreviewRebuild();
    _syncPreviewTimer();
  }

  @override
  void dispose() {
    _animTimer?.cancel();
    _bgImage?.dispose();
    _fgImage?.dispose();
    _fgTintImage?.dispose();
    _disposeGifImages(_filteredGifImages);
    _nameController.dispose();
    super.dispose();
  }

  void _disposeGifImages(List<ui.Image> list) {
    for (final img in list) {
      img.dispose();
    }
  }

  void _pushHistory(DepthStudioConfig prev) {
    if (_undoStack.isNotEmpty && identical(_undoStack.last, prev)) return;
    _undoStack.add(prev);
    if (_undoStack.length > 30) _undoStack.removeAt(0);
    _redoStack.clear();
  }

  void _setConfig(
    DepthStudioConfig next, {
    bool recordHistory = true,
    bool rebuildBg = false,
  }) {
    if (recordHistory) _pushHistory(_config);
    setState(() {
      _error = null;
      _config = next;
    });
    if (rebuildBg) _scheduleBackgroundPreviewRebuild();
    _syncPreviewTimer();
  }

  void _updateCompSpec(StudioComplication comp, StudioComplicationSpec updated) {
    final map = Map<StudioComplication, StudioComplicationSpec>.from(_config.complicationSpecs);
    map[comp] = updated;
    _setConfig(_config.copyWith(complicationSpecs: map));
  }

  void _copySpecStyleToAllComplications(StudioComplication source) {
    HapticFeedback.mediumImpact();
    final src = _config.specFor(source);
    final map = Map<StudioComplication, StudioComplicationSpec>.from(_config.complicationSpecs);
    for (final c in StudioComplication.values) {
      map[c] = (map[c] ?? const StudioComplicationSpec()).copyWith(
        layoutMode: src.layoutMode,
        containerStyle: src.containerStyle ?? _config.complicationStyle,
        fontStyle: src.fontStyle,
        valueColor: src.valueColor,
        accentColor: src.accentColor,
      );
    }
    _setConfig(
      _config.copyWith(
        complicationStyle: src.containerStyle ?? _config.complicationStyle,
        complicationSpecs: map,
      ),
    );
  }

  void _undo() {
    if (_undoStack.isEmpty) return;
    HapticFeedback.lightImpact();
    final prev = _undoStack.removeLast();
    _redoStack.add(_config);
    setState(() => _config = prev);
    _scheduleBackgroundPreviewRebuild();
    _syncPreviewTimer();
  }

  void _redo() {
    if (_redoStack.isEmpty) return;
    HapticFeedback.lightImpact();
    final next = _redoStack.removeLast();
    _undoStack.add(_config);
    setState(() => _config = next);
    _scheduleBackgroundPreviewRebuild();
    _syncPreviewTimer();
  }

  bool get _hasAnimatedLoop =>
      (_rawGifFrames != null &&
          _rawGifFrames!.length > 1 &&
          _config.backgroundPreset == StudioBackgroundPreset.photo) ||
      _config.ambientEffect != StudioAmbientEffect.none;

  void _syncPreviewTimer() {
    final shouldTick = _isPreviewPlaying && (_hasAnimatedLoop || _config.showLiveSeconds);
    if (shouldTick && _animTimer == null) {
      _animTimer = Timer.periodic(const Duration(milliseconds: 500), (_) {
        if (mounted) setState(() => _animTick++);
      });
    } else if (!shouldTick && _animTimer != null) {
      _animTimer?.cancel();
      _animTimer = null;
    }
  }

  // ── Layer Hierarchy & Direct Canvas Hit-Test / Drag ──────────────────────

  List<StudioLayerTarget> get _inspectorLayers {
    final list = <StudioLayerTarget>[
      const StudioLayerTarget.backdrop(),
      const StudioLayerTarget.clock(),
      if (_config.layout != StudioClockLayout.analog) const StudioLayerTarget.seconds(),
      const StudioLayerTarget.date(),
    ];
    for (final c in _config.effectiveComplications) {
      list.add(StudioLayerTarget.complication(c));
    }
    return list;
  }

  StudioLayerTarget _hitTestWatchCanvas(Offset localPos, double watchRenderW) {
    final s = watchRenderW / DepthWatchfaceCompiler.screenW;
    final pt = Offset(localPos.dx / s, localPos.dy / s);

    final hitOrder = <StudioLayerTarget>[
      for (final c in _config.effectiveComplications) StudioLayerTarget.complication(c),
      if (_config.showDate) const StudioLayerTarget.date(),
      if (_config.showLiveSeconds && _config.layout != StudioClockLayout.analog)
        const StudioLayerTarget.seconds(),
      const StudioLayerTarget.clock(),
    ];

    for (final layer in hitOrder) {
      final rect = LiveStudioWatchCanvas.resolveLayerRectWatchPx(_config, layer);
      if (rect != null && rect.inflate(7.0).contains(pt)) {
        return layer;
      }
    }
    return const StudioLayerTarget.backdrop();
  }

  void _onWatchTapDown(TapDownDetails details, double watchRenderW) {
    final hit = _hitTestWatchCanvas(details.localPosition, watchRenderW);
    if (_selectedLayer != hit) {
      HapticFeedback.selectionClick();
      setState(() => _selectedLayer = hit);
    }
  }

  void _onWatchPanStart(DragStartDetails details, double watchRenderW) {
    _gestureBeforeConfig = _config;
    _dragAccumX = 0.0;
    _dragAccumY = 0.0;
    final hit = _hitTestWatchCanvas(details.localPosition, watchRenderW);
    if (hit.kind != 'backdrop') {
      setState(() => _selectedLayer = hit);
    }
  }

  (int cx, int ty, double scale, double minS, double maxS) _metricsForLayer(
    StudioLayerTarget target,
  ) {
    if (target.kind == 'clock') {
      final b = DepthWatchfaceCompiler.resolveClockBox(_config);
      return (b.isAnalog ? b.analogCx : b.centerX, b.isAnalog ? b.analogCy : b.bandY, b.scale, 0.55, 1.45);
    }
    if (target.kind == 'seconds') {
      final b = DepthWatchfaceCompiler.resolveSecondsBox(_config);
      return (b.centerX, b.y, b.scale, 0.60, 1.75);
    }
    if (target.kind == 'date') {
      final b = DepthWatchfaceCompiler.resolveDateBox(_config);
      return (b.centerX, b.y, b.scale, 0.65, 1.50);
    }
    if (target.kind == 'comp' && target.complication != null) {
      final comps = _config.effectiveComplications;
      final idx = comps.indexOf(target.complication!).clamp(0, math.max<int>(0, comps.length - 1));
      final b = DepthWatchfaceCompiler.resolveComplicationBox(_config, target.complication!, idx, math.max<int>(1, comps.length));
      return (b.centerX, b.topY, b.scale, 0.65, 1.55);
    }
    return (120, 140, 1.0, 0.75, 2.50);
  }

  void _updateLayerPlacement(
    StudioLayerTarget target, {
    int? centerX,
    int? topY,
    double? scale,
    bool recordHistory = false,
  }) {
    if (target.kind == 'backdrop') return;
    final (curX, curY, curS, minS, maxS) = _metricsForLayer(target);
    final nextX = (centerX ?? curX).clamp(14, DepthWatchfaceCompiler.screenW - 14);
    final nextY = (topY ?? curY).clamp(4, DepthWatchfaceCompiler.screenH - 14);
    final nextS = (scale ?? curS).clamp(minS, maxS);

    DepthStudioConfig nextCfg = _config;
    if (target.kind == 'clock') {
      nextCfg = _config.layout == StudioClockLayout.analog
          ? _config.copyWith(clockCenterX: nextX, analogCenterY: nextY.clamp(66, 214), clockScale: nextS)
          : _config.copyWith(clockCenterX: nextX, clockTopY: nextY.clamp(6, 232), clockScale: nextS);
    } else if (target.kind == 'seconds') {
      nextCfg = _config.copyWith(
        secondsPlacement: StudioElementPlacement(centerX: nextX, topY: nextY, scale: nextS),
      );
    } else if (target.kind == 'date') {
      nextCfg = _config.copyWith(
        datePlacement: StudioElementPlacement(centerX: nextX, topY: nextY, scale: nextS),
      );
    } else if (target.kind == 'comp' && target.complication != null) {
      final map = Map<StudioComplication, StudioElementPlacement>.from(_config.complicationPlacements);
      map[target.complication!] = StudioElementPlacement(centerX: nextX, topY: nextY, scale: nextS);
      nextCfg = _config.copyWith(complicationPlacements: map);
    }
    _setConfig(nextCfg, recordHistory: recordHistory);
  }

  void _onWatchPanUpdate(DragUpdateDetails details, double watchRenderW) {
    if (_selectedLayer.kind == 'backdrop') return;
    final pxScale = watchRenderW / DepthWatchfaceCompiler.screenW;
    _dragAccumX += details.delta.dx / pxScale;
    _dragAccumY += details.delta.dy / pxScale;
    final stepX = _dragAccumX.truncate();
    final stepY = _dragAccumY.truncate();
    if (stepX == 0 && stepY == 0) return;
    _dragAccumX -= stepX;
    _dragAccumY -= stepY;

    final (curX, curY, _, _, _) = _metricsForLayer(_selectedLayer);
    var nextX = curX + stepX;
    final nextY = curY + stepY;

    final nearCx = (nextX - 120).abs() <= 4;
    if (nearCx) {
      if (!_snapX) HapticFeedback.selectionClick();
      nextX = 120;
      _snapX = true;
    } else {
      _snapX = false;
    }
    _snapY = false;

    _updateLayerPlacement(_selectedLayer, centerX: nextX, topY: nextY);
  }

  void _onWatchPanEnd(DragEndDetails details) {
    if (_gestureBeforeConfig != null && !identical(_gestureBeforeConfig, _config)) {
      _pushHistory(_gestureBeforeConfig!);
    }
    _gestureBeforeConfig = null;
    if (_snapX || _snapY) {
      setState(() {
        _snapX = false;
        _snapY = false;
      });
    }
  }

  // ── Background & Mask Pipeline ───────────────────────────────────────────

  void _scheduleBackgroundPreviewRebuild() {
    if (_bgRebuildInFlight) {
      _bgRebuildQueued = true;
      return;
    }
    _drainBackgroundPreviewRebuild();
  }

  Future<void> _drainBackgroundPreviewRebuild() async {
    _bgRebuildInFlight = true;
    try {
      do {
        _bgRebuildQueued = false;
        final cfg = _config;
        if (cfg.backgroundPreset == StudioBackgroundPreset.photo) {
          if (_rawGifFrames != null && _rawGifFrames!.isNotEmpty) {
            final nextFrames = <ui.Image>[];
            for (final raw in _rawGifFrames!) {
              final filtered = DepthWatchfaceCompiler.applyImageFilter(
                raw,
                cfg.imageFilter,
                contrast: cfg.bgContrast,
              );
              nextFrames.add(
                await _decodeRgba(filtered, DepthWatchfaceCompiler.screenW, DepthWatchfaceCompiler.screenH),
              );
            }
            if (!mounted) {
              _disposeGifImages(nextFrames);
              return;
            }
            final prev = _filteredGifImages;
            setState(() => _filteredGifImages = nextFrames);
            _disposeGifImages(prev);
            continue;
          }

          final seg = _segmented;
          if (seg == null) continue;
          final filteredBg = DepthWatchfaceCompiler.applyImageFilter(
            seg.bgRgba,
            cfg.imageFilter,
            contrast: cfg.bgContrast,
          );
          final bgImg = await _decodeRgba(filteredBg, seg.width, seg.height);
          final (fgImg, tintImg, coverage) = await _buildMaskImages(
            filteredBg,
            seg.fgMask,
            seg.width,
            seg.height,
            cfg.maskThreshold,
          );
          if (!mounted) {
            bgImg.dispose();
            fgImg.dispose();
            tintImg.dispose();
            return;
          }
          _bgImage?.dispose();
          _fgImage?.dispose();
          _fgTintImage?.dispose();
          setState(() {
            _bgImage = bgImg;
            _fgImage = fgImg;
            _fgTintImage = tintImg;
            _liveMaskCoverage = coverage;
          });
          continue;
        }

        final baseRgba = DepthWatchfaceCompiler.generatePresetBackgroundRgba(cfg.backgroundPreset);
        final filteredPreset = DepthWatchfaceCompiler.applyImageFilter(
          baseRgba,
          cfg.imageFilter,
          contrast: cfg.bgContrast,
        );
        final bgImg = await _decodeRgba(
          filteredPreset,
          DepthWatchfaceCompiler.screenW,
          DepthWatchfaceCompiler.screenH,
        );
        if (!mounted) {
          bgImg.dispose();
          return;
        }
        _bgImage?.dispose();
        setState(() => _bgImage = bgImg);
      } while (_bgRebuildQueued && mounted);
    } finally {
      _bgRebuildInFlight = false;
    }
  }

  Future<void> _pickPhoto(ImageSource source) async {
    setState(() {
      _error = null;
      _isSegmenting = true;
    });
    try {
      final picked = await _picker.pickImage(source: source, maxWidth: 1600, maxHeight: 1600);
      if (picked == null) {
        if (mounted) setState(() => _isSegmenting = false);
        return;
      }

      final seg = await widget.controller.segmentPhotoForStudio(picked.path);
      final filteredBg = DepthWatchfaceCompiler.applyImageFilter(
        seg.bgRgba,
        _config.imageFilter,
        contrast: _config.bgContrast,
      );
      final bgImg = await _decodeRgba(filteredBg, seg.width, seg.height);
      final (fgImg, tintImg, coverage) = await _buildMaskImages(
        filteredBg,
        seg.fgMask,
        seg.width,
        seg.height,
        _config.maskThreshold,
      );

      if (!mounted) {
        bgImg.dispose();
        fgImg.dispose();
        tintImg.dispose();
        return;
      }
      _pushHistory(_config);
      _bgImage?.dispose();
      _fgImage?.dispose();
      _fgTintImage?.dispose();
      _disposeGifImages(_filteredGifImages);
      setState(() {
        _rawGifFrames = null;
        _filteredGifImages = const [];
        _segmented = seg;
        _bgImage = bgImg;
        _fgImage = fgImg;
        _fgTintImage = tintImg;
        _liveMaskCoverage = coverage;
        _error = seg.maskWarning;
        _selectedLayer = const StudioLayerTarget.backdrop();
        _config = _config.copyWith(
          backgroundPreset: StudioBackgroundPreset.photo,
          enableDepthLayer: coverage >= 0.015,
          photoZoom: 1.0,
          photoOffsetX: 0.0,
          photoOffsetY: 0.0,
        );
        _isSegmenting = false;
      });
      _syncPreviewTimer();
    } catch (e) {
      if (mounted) {
        setState(() {
          _error = e.toString();
          _isSegmenting = false;
        });
      }
    }
  }

  Future<void> _pickAnimatedGif() async {
    setState(() {
      _error = null;
      _isSegmenting = true;
    });
    try {
      final result = await FilePicker.platform.pickFiles(
        type: FileType.custom,
        allowedExtensions: const ['gif', 'webp'],
        withData: true,
      );
      if (result == null || result.files.isEmpty) {
        if (mounted) setState(() => _isSegmenting = false);
        return;
      }
      final file = result.files.single;
      Uint8List? bytes = file.bytes;
      if (bytes == null && file.path != null) {
        bytes = await File(file.path!).readAsBytes();
      }
      if (bytes == null || bytes.isEmpty) {
        throw StateError(widget.controller.s.isTr ? 'GIF dosyası okunamadı.' : 'Failed to read GIF.');
      }

      final decodedFrames = await DepthWatchfaceCompiler.decodeAnimatedFramesRgba(bytes, maxFrames: 8);
      if (decodedFrames.isEmpty) {
        throw StateError(widget.controller.s.isTr ? 'GIF kareleri çözülemedi.' : 'Could not decode GIF.');
      }

      final uiFrames = <ui.Image>[];
      for (final raw in decodedFrames) {
        final filtered = DepthWatchfaceCompiler.applyImageFilter(
          raw,
          _config.imageFilter,
          contrast: _config.bgContrast,
        );
        uiFrames.add(
          await _decodeRgba(filtered, DepthWatchfaceCompiler.screenW, DepthWatchfaceCompiler.screenH),
        );
      }

      if (!mounted) {
        _disposeGifImages(uiFrames);
        return;
      }
      _pushHistory(_config);
      _fgImage?.dispose();
      _fgTintImage?.dispose();
      final prevGif = _filteredGifImages;
      setState(() {
        _segmented = null;
        _fgImage = null;
        _fgTintImage = null;
        _liveMaskCoverage = 0.0;
        _rawGifFrames = decodedFrames;
        _filteredGifImages = uiFrames;
        _isPreviewPlaying = true;
        _selectedLayer = const StudioLayerTarget.backdrop();
        _config = _config.copyWith(
          backgroundPreset: StudioBackgroundPreset.photo,
          enableDepthLayer: false,
          photoZoom: 1.0,
          photoOffsetX: 0.0,
          photoOffsetY: 0.0,
        );
        _isSegmenting = false;
      });
      _disposeGifImages(prevGif);
      _syncPreviewTimer();
    } catch (e) {
      if (mounted) {
        setState(() {
          _error = e.toString();
          _isSegmenting = false;
        });
      }
    }
  }

  Future<(ui.Image, ui.Image, double)> _buildMaskImages(
    Uint8List bgRgba,
    Uint8List fgMask,
    int width,
    int height,
    int threshold,
  ) async {
    final fgRgba = DepthWatchfaceCompiler.buildForegroundCutoutRgba(
      bgRgba: bgRgba,
      fgMask: fgMask,
      threshold: threshold,
    );
    final tintRgba = Uint8List(fgRgba.length);
    final totalPixels = width * height;
    var subjectPixels = 0;
    for (var i = 0; i < totalPixels; i++) {
      final o = i * 4;
      final a = fgRgba[o + 3];
      if (a == 0) continue;
      subjectPixels++;
      tintRgba[o] = 255;
      tintRgba[o + 1] = 59;
      tintRgba[o + 2] = 31;
      tintRgba[o + 3] = (a * 0.42).round();
    }
    final fgImg = await _decodeRgba(fgRgba, width, height);
    final tintImg = await _decodeRgba(tintRgba, width, height);
    final coverage = totalPixels > 0 ? subjectPixels / totalPixels : 0.0;
    return (fgImg, tintImg, coverage);
  }

  void _scheduleLiveMaskRebuild(int threshold) {
    if (_segmented == null) return;
    _queuedMaskThreshold = threshold;
    if (_maskRebuildInFlight) return;
    _drainMaskRebuildQueue();
  }

  Future<void> _drainMaskRebuildQueue() async {
    _maskRebuildInFlight = true;
    try {
      while (_queuedMaskThreshold != null && mounted) {
        final target = _queuedMaskThreshold!;
        _queuedMaskThreshold = null;
        final seg = _segmented;
        if (seg == null) break;
        final filteredBg = DepthWatchfaceCompiler.applyImageFilter(
          seg.bgRgba,
          _config.imageFilter,
          contrast: _config.bgContrast,
        );
        final (fgImg, tintImg, coverage) = await _buildMaskImages(
          filteredBg,
          seg.fgMask,
          seg.width,
          seg.height,
          target,
        );
        if (!mounted) {
          fgImg.dispose();
          tintImg.dispose();
          break;
        }
        _fgImage?.dispose();
        _fgTintImage?.dispose();
        setState(() {
          _fgImage = fgImg;
          _fgTintImage = tintImg;
          _liveMaskCoverage = coverage;
        });
      }
    } finally {
      _maskRebuildInFlight = false;
    }
  }

  Future<ui.Image> _decodeRgba(Uint8List rgba, int w, int h) {
    final completer = Completer<ui.Image>();
    ui.decodeImageFromPixels(rgba, w, h, ui.PixelFormat.rgba8888, completer.complete);
    return completer.future;
  }

  void _generateSmartInspiration() {
    HapticFeedback.mediumImpact();
    const bgPool = [
      StudioBackgroundPreset.amoledBlack,
      StudioBackgroundPreset.emeraldFume,
      StudioBackgroundPreset.midnightIndigo,
      StudioBackgroundPreset.crimsonEmber,
      StudioBackgroundPreset.carbonWeave,
      StudioBackgroundPreset.sunburstSlate,
      StudioBackgroundPreset.cyberGrid,
      StudioBackgroundPreset.sakuraNight,
      StudioBackgroundPreset.washiPaper,
    ];
    final bg = bgPool[_rng.nextInt(bgPool.length)];
    final isLight = bg == StudioBackgroundPreset.washiPaper;
    final layout = StudioClockLayout.values[_rng.nextInt(StudioClockLayout.values.length)];
    final font = DepthFontStyle.values[_rng.nextInt(DepthFontStyle.values.length)];
    final bezel = StudioBezelStyle.values[_rng.nextInt(StudioBezelStyle.values.length)];
    final ambient = _rng.nextBool()
        ? StudioAmbientEffect.values[1 + _rng.nextInt(StudioAmbientEffect.values.length - 1)]
        : StudioAmbientEffect.none;
    final accent = DepthWatchfaceCompiler.accentSwatches[
        _rng.nextInt(DepthWatchfaceCompiler.accentSwatches.length)];
    final primary = isLight
        ? const Color(0xFF193773)
        : DepthWatchfaceCompiler.paletteSwatches[_rng.nextInt(7)];
    final minute = DepthWatchfaceCompiler.paletteSwatches[
        _rng.nextInt(DepthWatchfaceCompiler.paletteSwatches.length)];

    final next = DepthStudioConfig(
      name: 'SOLIS Custom #${10 + _rng.nextInt(89)}',
      backgroundPreset: bg,
      imageFilter: font == DepthFontStyle.pixelArt
          ? StudioImageFilter.pixelArt16Bit
          : StudioImageFilter.natural,
      ambientEffect: ambient,
      bezelStyle: bezel,
      layout: layout,
      analogStyle: StudioAnalogStyle.values[_rng.nextInt(StudioAnalogStyle.values.length)],
      dialNumerals: StudioDialNumerals.values[_rng.nextInt(4)],
      fontStyle: font,
      digitTreatment: StudioDigitTreatment.values[_rng.nextInt(StudioDigitTreatment.values.length)],
      clockSize: StudioClockSize.medium,
      clockColor: primary,
      minuteColor: minute,
      accentColor: accent,
      enableDepthLayer: false,
      clockTopY: 48,
      maskThreshold: 140,
      showDate: true,
      showLiveSeconds: layout != StudioClockLayout.analog,
      complications: const [
        StudioComplication.battery,
        StudioComplication.steps,
        StudioComplication.heartRate,
        StudioComplication.weather,
      ],
      complicationStyle:
          StudioComplicationStyle.values[_rng.nextInt(StudioComplicationStyle.values.length)],
    );
    _nameController.text = next.name;
    _setConfig(next, rebuildBg: true);
  }

  void _toggleComplication(StudioComplication comp) {
    final current = List<StudioComplication>.from(_config.effectiveComplications);
    final adding = !current.contains(comp);
    if (adding) {
      current.add(comp);
    } else {
      current.remove(comp);
    }
    _setConfig(_config.copyWith(complications: current, showBattery: current.isNotEmpty));
    if (adding) {
      setState(() => _selectedLayer = StudioLayerTarget.complication(comp));
    } else if (_selectedLayer == StudioLayerTarget.complication(comp)) {
      setState(() => _selectedLayer = const StudioLayerTarget.clock());
    }
  }

  // ── Telemetry Component Manager Sheet (All 10 Hardware Widgets!) ─────────

  Future<void> _openTelemetryManagerSheet() async {
    final isTr = widget.controller.s.isTr;
    HapticFeedback.selectionClick();

    final allDefs = <(StudioComplication, String, String)>[
      (
        StudioComplication.battery,
        StudioLayerTarget.complicationTitle(StudioComplication.battery, isTr),
        isTr ? 'Canlı pil % sayısı' : 'Type 33 + 34 · Live battery %',
      ),
      (
        StudioComplication.batteryBar,
        StudioLayerTarget.complicationTitle(StudioComplication.batteryBar, isTr),
        isTr ? '5 kademeli canlı pil çubuğu' : 'Type 8 · 5-bar battery gauge',
      ),
      (
        StudioComplication.steps,
        StudioLayerTarget.complicationTitle(StudioComplication.steps, isTr),
        isTr ? 'Günlük canlı adım sayacı' : 'Type 25 · Daily step counter',
      ),
      (
        StudioComplication.stepGoalGauge,
        StudioLayerTarget.complicationTitle(StudioComplication.stepGoalGauge, isTr),
        isTr ? '11 kademeli (%0–100) adım hedef halkası' : 'Type 32 · 11-step goal gauge',
      ),
      (
        StudioComplication.heartRate,
        StudioLayerTarget.complicationTitle(StudioComplication.heartRate, isTr),
        isTr ? 'Canlı nabız (BPM) ve sensör ikonu' : 'Type 19 · Live heart rate BPM',
      ),
      (
        StudioComplication.calories,
        StudioLayerTarget.complicationTitle(StudioComplication.calories, isTr),
        isTr ? 'Aktif yakılan kalori (KCAL)' : 'Type 30 · Active calories',
      ),
      (
        StudioComplication.distance,
        StudioLayerTarget.complicationTitle(StudioComplication.distance, isTr),
        isTr ? 'Mesafe ve otomatik KM/MI birimi' : 'Type 47 + 48 · Distance KM/MI',
      ),
      (
        StudioComplication.weather,
        StudioLayerTarget.complicationTitle(StudioComplication.weather, isTr),
        isTr ? '16 canlı hava durumu ikonu ve °C/°F' : 'Type 20 + 21 + 22 · Weather',
      ),
      (
        StudioComplication.bluetooth,
        StudioLayerTarget.complicationTitle(StudioComplication.bluetooth, isTr),
        isTr ? 'Canlı Bluetooth bağlantı göstergesi' : 'Type 9 · Live Bluetooth icon',
      ),
      (
        StudioComplication.amPm,
        StudioLayerTarget.complicationTitle(StudioComplication.amPm, isTr),
        isTr ? '12 saat modunda canlı ÖÖ / ÖS rozeti' : 'Type 16 · 12h AM/PM badge',
      ),
    ];

    await showModalBottomSheet<void>(
      context: context,
      useRootNavigator: true,
      isScrollControlled: true,
      backgroundColor: Colors.transparent,
      builder: (ctx) => StatefulBuilder(
        builder: (ctx, setSheet) {
          final active = _config.effectiveComplications;
          final maxH = MediaQuery.of(ctx).size.height * 0.74;
          return SolisGlassSheetFrame(
            padding: EdgeInsets.fromLTRB(
              18,
              12,
              18,
              MediaQuery.of(ctx).padding.bottom + 18,
            ),
            child: ConstrainedBox(
              constraints: BoxConstraints(maxHeight: maxH),
              child: Column(
                mainAxisSize: MainAxisSize.min,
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
                  Row(
                    children: [
                      Expanded(
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Text(
                              isTr ? 'Telemetri & Donanım Bileşenleri' : 'Telemetry & Hardware Widgets',
                              style: Theme.of(ctx).textTheme.titleMedium,
                            ),
                            Text(
                              isTr
                                  ? '10 bileşenin tamamını aynı anda ekleyip bağımsız özelleştirebilirsin (${active.length}/10 aktif)'
                                  : 'Enable any or all 10 hardware widgets simultaneously (${active.length}/10 active)',
                              style: const TextStyle(color: SolisColors.inkSecondary, fontSize: 11.5),
                            ),
                          ],
                        ),
                      ),
                      TextButton(
                        onPressed: () {
                          HapticFeedback.mediumImpact();
                          final nextList = active.length == StudioComplication.values.length
                              ? <StudioComplication>[StudioComplication.battery, StudioComplication.steps]
                              : List<StudioComplication>.from(StudioComplication.values);
                          _setConfig(_config.copyWith(complications: nextList, complicationPlacements: const {}));
                          setSheet(() {});
                        },
                        child: Text(
                          active.length == StudioComplication.values.length
                              ? (isTr ? 'Sadeleştir' : 'Minimal')
                              : (isTr ? 'Tümünü Ekle' : 'Add All'),
                          style: const TextStyle(
                            color: SolisColors.vermilionBright,
                            fontSize: 12,
                            fontWeight: FontWeight.w700,
                          ),
                        ),
                      ),
                    ],
                  ),
                  const SizedBox(height: 10),
                  Flexible(
                    child: ListView.separated(
                      shrinkWrap: true,
                      itemCount: allDefs.length,
                      separatorBuilder: (_, _) => const SizedBox(height: 6),
                      itemBuilder: (ctx, idx) {
                        final (comp, title, sub) = allDefs[idx];
                        final enabled = active.contains(comp);
                        final spec = _config.specFor(comp);
                        return GestureDetector(
                          behavior: HitTestBehavior.opaque,
                          onTap: () {
                            HapticFeedback.selectionClick();
                            _toggleComplication(comp);
                            setSheet(() {});
                          },
                          child: Container(
                            padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 9),
                            decoration: BoxDecoration(
                              color: enabled
                                  ? SolisColors.selectionSurface
                                  : SolisColors.surfaceElevated,
                              borderRadius: BorderRadius.circular(13),
                              border: Border.all(
                                color: enabled ? SolisColors.vermilion : SolisColors.borderStrong,
                                width: enabled ? 1.3 : 1.0,
                              ),
                            ),
                            child: Row(
                              children: [
                                Container(
                                  width: 32,
                                  height: 32,
                                  decoration: BoxDecoration(
                                    color: SolisColors.surfaceShell,
                                    borderRadius: BorderRadius.circular(9),
                                  ),
                                  child: Center(
                                    child: TelemetryMiniIcon(
                                      complication: comp,
                                      variant: spec.iconVariant,
                                      color: enabled
                                          ? (spec.accentColor ?? _config.accentColor)
                                          : SolisColors.inkSecondary,
                                      size: 18,
                                    ),
                                  ),
                                ),
                                const SizedBox(width: 11),
                                Expanded(
                                  child: Column(
                                    crossAxisAlignment: CrossAxisAlignment.start,
                                    children: [
                                      Text(
                                        title,
                                        style: TextStyle(
                                          color: enabled ? Colors.white : SolisColors.inkPrimary,
                                          fontSize: 12.8,
                                          fontWeight: FontWeight.w700,
                                        ),
                                      ),
                                      Text(
                                        sub,
                                        style: const TextStyle(
                                          color: SolisColors.inkSecondary,
                                          fontSize: 10.8,
                                        ),
                                      ),
                                    ],
                                  ),
                                ),
                                if (enabled)
                                  TextButton(
                                    style: TextButton.styleFrom(
                                      minimumSize: const Size(0, 30),
                                      padding: const EdgeInsets.symmetric(horizontal: 8),
                                    ),
                                    onPressed: () {
                                      setState(() => _selectedLayer = StudioLayerTarget.complication(comp));
                                      Navigator.pop(ctx);
                                    },
                                    child: Text(
                                      isTr ? 'Özelleştir ›' : 'Edit ›',
                                      style: const TextStyle(
                                        color: Colors.white,
                                        fontSize: 11.5,
                                        fontWeight: FontWeight.w700,
                                      ),
                                    ),
                                  )
                                else
                                  const Icon(Icons.add_circle_outline_rounded,
                                      size: 20, color: SolisColors.inkSecondary),
                              ],
                            ),
                          ),
                        );
                      },
                    ),
                  ),
                  const SizedBox(height: 12),
                  SolisPrimaryButton(
                    label: isTr ? 'Tamam' : 'Done',
                    icon: Icons.check_rounded,
                    onPressed: () => Navigator.pop(ctx),
                  ),
                ],
              ),
            ),
          );
        },
      ),
    );
  }

  Future<void> _openCanvasEditor() async {
    final isTr = widget.controller.s.isTr;
    final isGifMode =
        _config.backgroundPreset == StudioBackgroundPreset.photo && _filteredGifImages.isNotEmpty;
    final updated = await Navigator.of(context).push<DepthStudioConfig>(
      MaterialPageRoute(
        fullscreenDialog: true,
        builder: (_) => StudioCanvasEditorView(
          initialConfig: _config,
          bgImage: isGifMode ? _filteredGifImages.first : _bgImage,
          gifFrames: isGifMode ? _filteredGifImages : null,
          fgImage: _fgImage,
          fgTintImage: _fgTintImage,
          hasDepthSubject: _segmented != null && _liveMaskCoverage >= 0.015,
          isTr: isTr,
          initialLayer: _selectedLayer,
        ),
      ),
    );
    if (updated != null && mounted) {
      _setConfig(updated, rebuildBg: true);
    }
  }

  Future<void> _showCustomColorSheet({
    required String title,
    required Color initialColor,
    required ValueChanged<Color> onSelected,
  }) async {
    final isTr = widget.controller.s.isTr;
    var hsv = HSVColor.fromColor(initialColor);
    final hexController = TextEditingController(
      text: initialColor.toARGB32().toRadixString(16).padLeft(8, '0').substring(2).toUpperCase(),
    );

    void syncHex(HSVColor current) {
      final hex = current
          .toColor()
          .toARGB32()
          .toRadixString(16)
          .padLeft(8, '0')
          .substring(2)
          .toUpperCase();
      if (hexController.text != hex) hexController.text = hex;
    }

    await showModalBottomSheet<void>(
      context: context,
      useRootNavigator: true,
      isScrollControlled: true,
      backgroundColor: Colors.transparent,
      builder: (ctx) => StatefulBuilder(
        builder: (ctx, setSheet) {
          final liveColor = hsv.toColor();
          return SolisGlassSheetFrame(
            padding: EdgeInsets.fromLTRB(
              20,
              12,
              20,
              MediaQuery.of(ctx).viewInsets.bottom + 24,
            ),
            child: Column(
              mainAxisSize: MainAxisSize.min,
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
                const SizedBox(height: 14),
                Row(
                  children: [
                    Container(
                      width: 38,
                      height: 38,
                      decoration: BoxDecoration(
                        color: liveColor,
                        borderRadius: BorderRadius.circular(12),
                        border: Border.all(color: Colors.white.withValues(alpha: 0.35), width: 1.4),
                      ),
                    ),
                    const SizedBox(width: 12),
                    Expanded(
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Text(title, style: Theme.of(ctx).textTheme.titleMedium),
                          Text(
                            isTr ? 'Tam RGB / HSV renk spektrumu' : 'Full RGB / HSV spectrum',
                            style: const TextStyle(color: SolisColors.inkSecondary, fontSize: 12),
                          ),
                        ],
                      ),
                    ),
                    SizedBox(
                      width: 108,
                      child: TextField(
                        controller: hexController,
                        maxLength: 6,
                        style: SolisTheme.mono(size: 13.5, color: Colors.white),
                        decoration: InputDecoration(
                          prefixText: '#',
                          prefixStyle: SolisTheme.mono(size: 13.5, color: SolisColors.vermilion),
                          counterText: '',
                          isDense: true,
                          filled: true,
                          fillColor: SolisColors.surfaceElevated,
                          contentPadding: const EdgeInsets.symmetric(horizontal: 10, vertical: 9),
                          border: OutlineInputBorder(
                            borderRadius: BorderRadius.circular(10),
                            borderSide: const BorderSide(color: SolisColors.borderStrong),
                          ),
                        ),
                        onChanged: (val) {
                          final cleaned = val.trim().replaceAll('#', '');
                          if (cleaned.length == 6) {
                            final parsed = int.tryParse('FF$cleaned', radix: 16);
                            if (parsed != null) {
                              setSheet(() => hsv = HSVColor.fromColor(Color(parsed)));
                            }
                          }
                        },
                      ),
                    ),
                  ],
                ),
                const SizedBox(height: 18),
                _HsvGradientSlider(
                  label: isTr ? 'Renk Tonu (Hue)' : 'Hue',
                  valueText: '${hsv.hue.round()}°',
                  value: hsv.hue,
                  min: 0,
                  max: 360,
                  gradientColors: const [
                    Color(0xFFFF0000),
                    Color(0xFFFFFF00),
                    Color(0xFF00FF00),
                    Color(0xFF00FFFF),
                    Color(0xFF0000FF),
                    Color(0xFFFF00FF),
                    Color(0xFFFF0000),
                  ],
                  onChanged: (v) => setSheet(() {
                    hsv = hsv.withHue(v);
                    syncHex(hsv);
                  }),
                ),
                const SizedBox(height: 10),
                _HsvGradientSlider(
                  label: isTr ? 'Doygunluk (Saturation)' : 'Saturation',
                  valueText: '%${(hsv.saturation * 100).round()}',
                  value: hsv.saturation,
                  min: 0,
                  max: 1,
                  gradientColors: [hsv.withSaturation(0.0).toColor(), hsv.withSaturation(1.0).toColor()],
                  onChanged: (v) => setSheet(() {
                    hsv = hsv.withSaturation(v);
                    syncHex(hsv);
                  }),
                ),
                const SizedBox(height: 10),
                _HsvGradientSlider(
                  label: isTr ? 'Parlaklık (Brightness)' : 'Brightness',
                  valueText: '%${(hsv.value * 100).round()}',
                  value: hsv.value.clamp(0.12, 1.0),
                  min: 0.12,
                  max: 1.0,
                  gradientColors: [hsv.withValue(0.12).toColor(), hsv.withValue(1.0).toColor()],
                  onChanged: (v) => setSheet(() {
                    hsv = hsv.withValue(v);
                    syncHex(hsv);
                  }),
                ),
                const SizedBox(height: 18),
                SolisPrimaryButton(
                  label: isTr ? 'Rengi Uygula' : 'Apply Color',
                  icon: Icons.check_rounded,
                  onPressed: () {
                    onSelected(hsv.toColor());
                    Navigator.pop(ctx);
                  },
                ),
              ],
            ),
          );
        },
      ),
    );
  }

  Future<void> _compileAndUpload() async {
    if (_isCompiling) return;
    final hasPhotoOrGif = _segmented != null || (_rawGifFrames != null && _rawGifFrames!.isNotEmpty);
    if (_config.backgroundPreset == StudioBackgroundPreset.photo && !hasPhotoOrGif) {
      setState(() => _error = widget.controller.s.isTr
          ? 'Medya modu için bir Fotoğraf/GIF seç veya Zemin Dokusu kullan.'
          : 'Pick a Photo/GIF or choose a Studio backdrop.');
      return;
    }
    setState(() {
      _isCompiling = true;
      _error = null;
    });
    try {
      final finalConfig = _config.copyWith(name: _nameController.text);
      final saved = await widget.controller.compileAndSaveStudioWatchface(
        bgRgba: _segmented?.bgRgba,
        bgFramesRgba: _rawGifFrames,
        fgMask: _segmented?.fgMask,
        config: finalConfig,
      );
      if (!mounted) return;
      setState(() => _isCompiling = false);
      await showTurboUploadSheet(context, widget.controller, saved);
    } catch (e) {
      if (mounted) {
        setState(() {
          _error = e.toString();
          _isCompiling = false;
        });
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    final isTr = widget.controller.s.isTr;
    final seg = _segmented;
    final isPhotoMode = _config.backgroundPreset == StudioBackgroundPreset.photo;
    final isGifLoaded = isPhotoMode && _filteredGifImages.isNotEmpty;
    final canUseDepth =
        isPhotoMode && !isGifLoaded && seg != null && _config.layout != StudioClockLayout.analog;
    final activePreviewBg =
        isGifLoaded ? _filteredGifImages[_animTick % _filteredGifImages.length] : _bgImage;
    final watchStageWidth = _expandedPreview ? 210.0 : 160.0;

    final layers = _inspectorLayers;
    if (!layers.contains(_selectedLayer)) {
      _selectedLayer = const StudioLayerTarget.clock();
    }

    return Scaffold(
      backgroundColor: SolisColors.canvasBlack,
      appBar: AppBar(
        titleSpacing: 0,
        title: Text(isTr ? 'Kadran Stüdyosu' : 'Watchface Studio'),
        actions: [
          IconButton(
            tooltip: isTr ? 'Akıllı Tasarım Üret' : 'Smart Inspiration',
            onPressed: _generateSmartInspiration,
            visualDensity: VisualDensity.compact,
            icon: const Icon(Icons.casino_outlined, size: 20, color: SolisColors.inkPrimary),
          ),
          IconButton(
            tooltip: isTr ? 'Geri Al' : 'Undo',
            onPressed: _undoStack.isEmpty ? null : _undo,
            visualDensity: VisualDensity.compact,
            icon: Icon(
              Icons.undo_rounded,
              size: 20,
              color: _undoStack.isEmpty ? SolisColors.inkMuted : SolisColors.inkPrimary,
            ),
          ),
          IconButton(
            tooltip: isTr ? 'İleri Al' : 'Redo',
            onPressed: _redoStack.isEmpty ? null : _redo,
            visualDensity: VisualDensity.compact,
            icon: Icon(
              Icons.redo_rounded,
              size: 20,
              color: _redoStack.isEmpty ? SolisColors.inkMuted : SolisColors.inkPrimary,
            ),
          ),
          IconButton(
            tooltip: isTr ? 'Önizlemeyi Büyüt/Küçült' : 'Zoom Preview',
            onPressed: () {
              HapticFeedback.selectionClick();
              setState(() => _expandedPreview = !_expandedPreview);
            },
            visualDensity: VisualDensity.compact,
            icon: Icon(
              _expandedPreview ? Icons.zoom_in_map_rounded : Icons.zoom_out_map_rounded,
              size: 20,
              color: _expandedPreview ? SolisColors.vermilionBright : SolisColors.inkSecondary,
            ),
          ),
          IconButton(
            tooltip: isTr ? 'Hassas Çalışma Tezgâhı' : 'Precision Workbench',
            onPressed: _isSegmenting ? null : _openCanvasEditor,
            visualDensity: VisualDensity.compact,
            icon: const Icon(Icons.open_in_full_rounded, size: 19, color: SolisColors.vermilion),
          ),
          const SizedBox(width: 4),
        ],
      ),
      body: Column(
        children: [
          // ── 1. Interactive Watch Stage (Tap ANY element on watch to inspect it!) ──
          Padding(
            padding: const EdgeInsets.fromLTRB(16, 0, 16, 6),
            child: Column(
              children: [
                AnimatedContainer(
                  duration: const Duration(milliseconds: 220),
                  curve: Curves.easeOutCubic,
                  width: watchStageWidth,
                  child: GestureDetector(
                    onTapDown: _isSegmenting
                        ? null
                        : (d) => _onWatchTapDown(d, watchStageWidth - 16),
                    onDoubleTap: _isSegmenting ? null : _openCanvasEditor,
                    onPanStart: _isSegmenting
                        ? null
                        : (d) => _onWatchPanStart(d, watchStageWidth - 16),
                    onPanUpdate: _isSegmenting
                        ? null
                        : (d) => _onWatchPanUpdate(d, watchStageWidth - 16),
                    onPanEnd: _isSegmenting ? null : _onWatchPanEnd,
                    child: WatchSilhouetteFrame(
                      item: null,
                      width: watchStageWidth,
                      customScreen: LiveStudioWatchCanvas(
                        bgImage: activePreviewBg,
                        fgImage: (isPhotoMode && !isGifLoaded) ? _fgImage : null,
                        fgTintImage: (isPhotoMode && !isGifLoaded && _showMaskOverlay)
                            ? _fgTintImage
                            : null,
                        config: _config,
                        isSegmenting: _isSegmenting,
                        isTr: isTr,
                        animTick: _animTick,
                        selectedLayer:
                            _selectedLayer.kind == 'backdrop' ? null : _selectedLayer,
                        snapXActive: _snapX,
                        snapYActive: _snapY,
                      ),
                    ),
                  ),
                ),
                const SizedBox(height: 6),

                // Compact Status Strip under Watch
                SingleChildScrollView(
                  scrollDirection: Axis.horizontal,
                  child: Row(
                    mainAxisAlignment: MainAxisAlignment.center,
                    children: [
                      _QuickTogglePill(
                        icon: Icons.open_with_rounded,
                        label: isTr ? 'Tam Ekran Tezgâh' : 'Workbench',
                        active: false,
                        onTap: _openCanvasEditor,
                      ),
                      const SizedBox(width: 6),
                      _QuickTogglePill(
                        icon: Icons.wallpaper_rounded,
                        label: isTr ? 'Zemin & Kasa' : 'Backdrop',
                        active: _selectedLayer.kind == 'backdrop',
                        onTap: () => setState(
                          () => _selectedLayer = const StudioLayerTarget.backdrop(),
                        ),
                      ),
                      if (_hasAnimatedLoop) ...[
                        const SizedBox(width: 6),
                        _QuickTogglePill(
                          icon: _isPreviewPlaying
                              ? Icons.pause_circle_filled_rounded
                              : Icons.play_circle_fill_rounded,
                          label: isGifLoaded
                              ? 'GIF · ${_filteredGifImages.length}F · 2 HZ'
                              : '2 HZ CANLI',
                          active: _isPreviewPlaying,
                          emerald: _isPreviewPlaying,
                          onTap: () {
                            setState(() => _isPreviewPlaying = !_isPreviewPlaying);
                            _syncPreviewTimer();
                          },
                        ),
                      ],
                      if (canUseDepth) ...[
                        const SizedBox(width: 6),
                        _QuickTogglePill(
                          icon: Icons.layers_rounded,
                          label: _config.enableDepthLayer
                              ? 'Derinlik %${(_liveMaskCoverage * 100).round()}'
                              : 'Derinlik Kapalı',
                          active: _config.enableDepthLayer,
                          emerald: _config.enableDepthLayer && _liveMaskCoverage >= 0.015,
                          onTap: () => _setConfig(
                            _config.copyWith(enableDepthLayer: !_config.enableDepthLayer),
                          ),
                        ),
                        const SizedBox(width: 6),
                        _QuickTogglePill(
                          icon: Icons.visibility_rounded,
                          label: isTr ? 'Maske' : 'Mask',
                          active: _showMaskOverlay,
                          onTap: () => setState(() => _showMaskOverlay = !_showMaskOverlay),
                        ),
                      ],
                    ],
                  ),
                ),
              ],
            ),
          ),

          if (_error != null)
            Padding(
              padding: const EdgeInsets.fromLTRB(16, 0, 16, 6),
              child: SolisGlassCard(
                accentGlow: true,
                padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 8),
                borderRadius: 12,
                child: Text(_error!, style: const TextStyle(fontSize: 12)),
              ),
            ),

          // ── 2. Active Element Selector Dropdown + "+ Bileşenler (X/10)" Button ──
          Padding(
            padding: const EdgeInsets.symmetric(horizontal: 16),
            child: Row(
              crossAxisAlignment: CrossAxisAlignment.end,
              children: [
                Expanded(
                  child: SolisDropdownField<StudioLayerTarget>(
                    label: isTr
                        ? 'Düzenlenen Katman (Saatten de dokunup seçebilirsin)'
                        : 'Selected Layer (Or tap directly on watch)',
                    sheetTitle: isTr ? 'Düzenlenecek Katmanı Seç' : 'Select Layer to Customize',
                    value: _selectedLayer,
                    items: layers
                        .map((l) => SolisDropdownItem<StudioLayerTarget>(
                              value: l,
                              label: l.label(isTr),
                              icon: l.icon,
                            ))
                        .toList(),
                    onChanged: (next) => setState(() => _selectedLayer = next),
                  ),
                ),
                const SizedBox(width: 8),
                GestureDetector(
                  onTap: _openTelemetryManagerSheet,
                  child: Container(
                    height: 44,
                    padding: const EdgeInsets.symmetric(horizontal: 12),
                    decoration: BoxDecoration(
                      color: SolisColors.selectionSurface,
                      borderRadius: BorderRadius.circular(12),
                      border: Border.all(color: SolisColors.vermilion, width: 1.2),
                    ),
                    child: Row(
                      mainAxisSize: MainAxisSize.min,
                      children: [
                        const Icon(Icons.dashboard_customize_rounded,
                            size: 16, color: SolisColors.vermilionBright),
                        const SizedBox(width: 6),
                        Text(
                          isTr
                              ? 'Veri (${_config.effectiveComplications.length}/10)'
                              : 'Widgets (${_config.effectiveComplications.length}/10)',
                          style: const TextStyle(
                            color: Colors.white,
                            fontSize: 12.2,
                            fontWeight: FontWeight.w700,
                          ),
                        ),
                      ],
                    ),
                  ),
                ),
              ],
            ),
          ),
          const SizedBox(height: 8),

          // ── 3. Contextual Per-Element Dropdown Inspector ───────────────────
          Expanded(
            child: SingleChildScrollView(
              padding: const EdgeInsets.fromLTRB(16, 2, 16, 14),
              child: SolisGlassCard(
                padding: const EdgeInsets.all(14),
                borderRadius: 22,
                child: switch (_selectedLayer.kind) {
                  'backdrop' => _buildBackdropAndBezelInspector(isTr, seg, isPhotoMode, isGifLoaded),
                  'clock' => _buildClockInspector(isTr),
                  'seconds' => _buildSecondsInspector(isTr),
                  'date' => _buildDateInspector(isTr),
                  'comp' => _buildComplicationInspector(isTr, _selectedLayer.complication!),
                  _ => _buildClockInspector(isTr),
                },
              ),
            ),
          ),

          // ── 4. Sticky Bottom Compile & Upload Dock ─────────────────────────
          Container(
            decoration: const BoxDecoration(
              color: SolisColors.surfaceShell,
              border: Border(top: BorderSide(color: SolisColors.borderStrong, width: 0.8)),
            ),
            child: SafeArea(
              top: false,
              child: Padding(
                padding: const EdgeInsets.fromLTRB(14, 9, 14, 10),
                child: Row(
                  children: [
                    Expanded(
                      flex: 5,
                      child: SizedBox(
                        height: 44,
                        child: TextField(
                          controller: _nameController,
                          style: const TextStyle(color: SolisColors.inkPrimary, fontSize: 13),
                          decoration: InputDecoration(
                            hintText: isTr ? 'Kadran adı…' : 'Dial name…',
                            hintStyle: const TextStyle(color: SolisColors.inkMuted, fontSize: 12.5),
                            filled: true,
                            fillColor: SolisColors.surfaceElevated,
                            contentPadding: const EdgeInsets.symmetric(horizontal: 12, vertical: 10),
                            border: OutlineInputBorder(
                              borderRadius: BorderRadius.circular(13),
                              borderSide: const BorderSide(color: SolisColors.borderStrong),
                            ),
                            enabledBorder: OutlineInputBorder(
                              borderRadius: BorderRadius.circular(13),
                              borderSide: const BorderSide(color: SolisColors.borderStrong),
                            ),
                            focusedBorder: OutlineInputBorder(
                              borderRadius: BorderRadius.circular(13),
                              borderSide: const BorderSide(color: SolisColors.vermilion),
                            ),
                          ),
                        ),
                      ),
                    ),
                    const SizedBox(width: 9),
                    Expanded(
                      flex: 6,
                      child: SizedBox(
                        height: 44,
                        child: FilledButton.icon(
                          style: FilledButton.styleFrom(
                            backgroundColor: SolisColors.vermilion,
                            foregroundColor: Colors.white,
                            shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(13)),
                            padding: const EdgeInsets.symmetric(horizontal: 12),
                          ),
                          onPressed: _isCompiling ? null : _compileAndUpload,
                          icon: _isCompiling
                              ? const SolisLoadingIndicator(radius: 7, color: Colors.white)
                              : const Icon(Icons.bolt_rounded, size: 18),
                          label: Text(
                            _hasAnimatedLoop
                                ? (isTr ? '2 Hz Derle & Yükle' : 'Compile 2Hz')
                                : (isTr ? 'Derle & Yükle' : 'Compile & Push'),
                            maxLines: 1,
                            overflow: TextOverflow.ellipsis,
                            style: const TextStyle(
                              fontSize: 13,
                              fontWeight: FontWeight.w700,
                              letterSpacing: -0.2,
                            ),
                          ),
                        ),
                      ),
                    ),
                  ],
                ),
              ),
            ),
          ),
        ],
      ),
    );
  }

  // ══════════════════════════════════════════════════════════════════════════
  // 1) ZEMİN & ÇERÇEVE INSPECTOR (Dropdowns + Media + Sliders)
  // ══════════════════════════════════════════════════════════════════════════

  Widget _buildBackdropAndBezelInspector(
    bool isTr,
    SegmentedPhotoResult? seg,
    bool isPhotoMode,
    bool isGifLoaded,
  ) {
    final presetItems = <SolisDropdownItem<StudioBackgroundPreset>>[
      for (final p in [
        (StudioBackgroundPreset.amoledBlack, isTr ? 'Saf AMOLED Siyah' : 'Pure AMOLED', const Color(0xFF060608)),
        (StudioBackgroundPreset.emeraldFume, isTr ? 'Zümrüt Fumé' : 'Emerald Fumé', const Color(0xFF1A5E5A)),
        (StudioBackgroundPreset.midnightIndigo, isTr ? 'Gece İndigo' : 'Midnight Indigo', const Color(0xFF213885)),
        (StudioBackgroundPreset.crimsonEmber, isTr ? 'Kızıl Kor' : 'Crimson Ember', const Color(0xFF7D1B17)),
        (StudioBackgroundPreset.sakuraNight, isTr ? 'Gece Sakura' : 'Sakura Sky', const Color(0xFF4C255E)),
        (StudioBackgroundPreset.carbonWeave, isTr ? 'Karbon Dokulu' : 'Carbon Weave', const Color(0xFF262A34)),
        (StudioBackgroundPreset.sunburstSlate, isTr ? 'Güneş Işını Çelik' : 'Sunburst Slate', const Color(0xFF3E4A5C)),
        (StudioBackgroundPreset.cyberGrid, isTr ? 'Siber Izgara' : 'Cyber Grid', const Color(0xFF123B63)),
        (StudioBackgroundPreset.brushedTitanium, isTr ? 'Fırçalanmış Titanyum' : 'Brushed Titanium', const Color(0xFF3B404C)),
        (StudioBackgroundPreset.washiPaper, isTr ? 'Japon Washi Kağıt' : 'Washi Ivory', const Color(0xFFE0D9C8)),
        (StudioBackgroundPreset.photo, isTr ? 'Özel Medya (Fotoğraf / GIF)' : 'Custom Media (Photo/GIF)', SolisColors.vermilion),
      ])
        SolisDropdownItem(
          value: p.$1,
          label: p.$2,
          leading: _SmallSwatchCircle(color: p.$3),
        ),
    ];

    final filterItems = [
      SolisDropdownItem(value: StudioImageFilter.natural, label: isTr ? 'Doğal Görünüm' : 'Natural', icon: Icons.auto_fix_off_rounded),
      SolisDropdownItem(value: StudioImageFilter.pixelArt16Bit, label: '16-Bit Pixel Art (2×2 Bayer)', icon: Icons.grid_on_rounded),
      SolisDropdownItem(value: StudioImageFilter.editorialNoir, label: isTr ? 'Yüksek Kontrast Noir S/B' : 'Editorial Noir B&W', icon: Icons.contrast_rounded),
      SolisDropdownItem(value: StudioImageFilter.cyberpunkNeon, label: isTr ? 'Siber Gece Tonlama' : 'Cyber Neon Grade', icon: Icons.nightlight_round),
      SolisDropdownItem(value: StudioImageFilter.warmCinema, label: isTr ? 'Sinematik Kehribar' : 'Warm Cinema', icon: Icons.movie_filter_rounded),
    ];

    final bezelItems = [
      SolisDropdownItem(
        value: StudioBezelStyle.none,
        label: isTr ? 'Çerçevesiz (Tam Ekran)' : 'Frameless',
        subtitle: isTr ? 'Açık kadran kompozisyonu' : 'Open full-bleed dial',
        icon: Icons.crop_free_rounded,
      ),
      SolisDropdownItem(
        value: StudioBezelStyle.hairlineRim,
        label: isTr ? 'İnce Çift Çizgi (R=38)' : 'Double Hairline (R=38)',
        subtitle: isTr ? 'Saatin kavisli camına eşmerkezli hat' : 'Concentric Doppelrand rim',
        icon: Icons.check_box_outline_blank_rounded,
      ),
      SolisDropdownItem(
        value: StudioBezelStyle.santosScrews,
        label: isTr ? 'Santos 8-Vida Çelik' : 'Santos 8-Screw Steel',
        subtitle: isTr ? 'Fırçalanmış metalik çerçeve ve 8 vida' : 'Brushed bezel with 8 screws',
        icon: Icons.watch_outlined,
      ),
      SolisDropdownItem(
        value: StudioBezelStyle.minuteTrack,
        label: isTr ? 'Kronograf 60-Dakika Rayı' : '60-Minute Railway Track',
        subtitle: isTr ? 'Kare kavis boyunca 60 dakika taksimatı' : 'Squircle minute railway',
        icon: Icons.av_timer_rounded,
      ),
      SolisDropdownItem(
        value: StudioBezelStyle.tacticalBrackets,
        label: isTr ? 'Taktik Köşe Nişangâh' : 'Tactical Corner Brackets',
        subtitle: isTr ? '4 köşe R=38 yay ve eksen çentikleri' : 'Corner arcs & reticles',
        icon: Icons.center_focus_strong_rounded,
      ),
    ];

    final fxItems = [
      SolisDropdownItem(value: StudioAmbientEffect.none, label: isTr ? 'Statik (Efekt Yok)' : 'Static (None)', icon: Icons.block_rounded),
      SolisDropdownItem(value: StudioAmbientEffect.sakuraPetals, label: isTr ? 'Sakura Yaprakları · 2 Hz' : 'Sakura Petals · 2 Hz', icon: Icons.spa_rounded),
      SolisDropdownItem(value: StudioAmbientEffect.campfireEmbers, label: isTr ? 'Köz & Kıvılcım · 2 Hz' : 'Embers & Sparks · 2 Hz', icon: Icons.local_fire_department_rounded),
      SolisDropdownItem(value: StudioAmbientEffect.starfieldTwinkle, label: isTr ? 'Yıldız Parıltısı · 2 Hz' : 'Starfield · 2 Hz', icon: Icons.auto_awesome_rounded),
      SolisDropdownItem(value: StudioAmbientEffect.cyberScanSweep, label: isTr ? 'CRT Tarama Çizgisi · 2 Hz' : 'CRT Scanline · 2 Hz', icon: Icons.radar_rounded),
    ];

    final tplItems = [
      SolisDropdownItem(value: StudioQuickTemplate.editorialDepth, label: 'Editorial Studio', icon: Icons.auto_awesome_mosaic_rounded),
      SolisDropdownItem(value: StudioQuickTemplate.pixelCampfire, label: isTr ? '16-Bit Kor RPG (2 Hz)' : '16-Bit Ember (2 Hz)', icon: Icons.grid_view_rounded),
      SolisDropdownItem(value: StudioQuickTemplate.santosLuxury, label: isTr ? 'Santos Çelik Horology' : 'Santos Horology', icon: Icons.watch_rounded),
      SolisDropdownItem(value: StudioQuickTemplate.nothingCyber, label: 'Monolith Telemetry', icon: Icons.blur_on_rounded),
      SolisDropdownItem(value: StudioQuickTemplate.hollowNeon, label: isTr ? 'Siber Kontur (2 Hz)' : 'Cyber Hollow (2 Hz)', icon: Icons.radar_rounded),
      SolisDropdownItem(value: StudioQuickTemplate.sakuraRonin, label: isTr ? 'Sakura Gecesi (2 Hz)' : 'Sakura Night (2 Hz)', icon: Icons.spa_rounded),
    ];

    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        // Media Import Bar
        Row(
          children: [
            Expanded(
              child: _StudioMediaButton(
                icon: Icons.photo_library_rounded,
                label: isTr ? 'Fotoğraf' : 'Photo',
                selected: isPhotoMode && !isGifLoaded && seg != null,
                onTap: _isSegmenting ? null : () => _pickPhoto(ImageSource.gallery),
              ),
            ),
            const SizedBox(width: 7),
            Expanded(
              child: _StudioMediaButton(
                icon: Icons.gif_box_rounded,
                label: 'GIF (2 Hz)',
                selected: isGifLoaded,
                onTap: _isSegmenting ? null : _pickAnimatedGif,
              ),
            ),
            const SizedBox(width: 7),
            _StudioMediaButton(
              icon: Icons.photo_camera_rounded,
              label: isTr ? 'Çek' : 'Snap',
              selected: false,
              compact: true,
              onTap: _isSegmenting ? null : () => _pickPhoto(ImageSource.camera),
            ),
          ],
        ),
        const SizedBox(height: 12),

        // Quick Template Loader Dropdown
        SolisDropdownField<StudioQuickTemplate>(
          label: isTr ? 'Hazır Başlangıç Şablonu Yükle' : 'Load Starter Template',
          sheetTitle: isTr ? 'Başlangıç Şablonu Seç' : 'Select Starter Template',
          value: StudioQuickTemplate.editorialDepth,
          items: tplItems,
          onChanged: (tpl) {
            final next = DepthStudioConfig.fromQuickTemplate(tpl);
            _nameController.text = next.name;
            _setConfig(next, rebuildBg: true);
          },
        ),
        const SizedBox(height: 10),

        Row(
          children: [
            Expanded(
              child: SolisDropdownField<StudioBackgroundPreset>(
                label: isTr ? 'Zemin Dokusu' : 'Backdrop',
                sheetTitle: isTr ? 'Zemin Dokusu Seç' : 'Select Backdrop',
                value: _config.backgroundPreset,
                items: presetItems,
                onChanged: (preset) => _setConfig(
                  _config.copyWith(
                    backgroundPreset: preset,
                    clockColor: preset == StudioBackgroundPreset.washiPaper
                        ? const Color(0xFF181C24)
                        : (_config.clockColor.toARGB32() == 0xFF181C24
                            ? const Color(0xFFF5F6F8)
                            : _config.clockColor),
                  ),
                  rebuildBg: true,
                ),
              ),
            ),
            const SizedBox(width: 8),
            Expanded(
              child: SolisDropdownField<StudioImageFilter>(
                label: isTr ? 'Görsel Filtre' : 'Image Filter',
                sheetTitle: isTr ? 'Görsel Filtre & Pixel-Art' : 'Select Visual Filter',
                value: _config.imageFilter,
                items: filterItems,
                onChanged: (f) => _setConfig(_config.copyWith(imageFilter: f), rebuildBg: true),
              ),
            ),
          ],
        ),
        const SizedBox(height: 10),

        Row(
          children: [
            Expanded(
              child: SolisDropdownField<StudioBezelStyle>(
                label: isTr ? 'Kasa Çerçevesi (R=38)' : 'Bezel Frame (R=38)',
                sheetTitle: isTr ? 'Kasa Çerçevesi Seç (R=38px)' : 'Select Bezel Frame',
                value: _config.bezelStyle,
                items: bezelItems,
                onChanged: (bz) => _setConfig(_config.copyWith(bezelStyle: bz)),
              ),
            ),
            const SizedBox(width: 8),
            Expanded(
              child: SolisDropdownField<StudioAmbientEffect>(
                label: isTr ? '2 Hz Canlı Efekt' : '2 Hz Ambient FX',
                sheetTitle: isTr ? 'Canlı 2 Hz Ortam Efekti' : 'Select 2 Hz Motion FX',
                value: _config.ambientEffect,
                items: fxItems,
                onChanged: (fx) {
                  if (fx != StudioAmbientEffect.none) _isPreviewPlaying = true;
                  _setConfig(_config.copyWith(ambientEffect: fx));
                },
              ),
            ),
          ],
        ),
        const SizedBox(height: 12),

        if (isPhotoMode)
          _CompactScrubberSlider(
            label: isTr ? 'Karartma' : 'Dimming',
            valueText: '%${(_config.bgDimming * 100).round()}',
            value: _config.bgDimming,
            min: 0.0,
            max: 0.70,
            onChanged: (v) => setState(() => _config = _config.copyWith(bgDimming: v)),
          ),

        _CompactScrubberSlider(
          label: isTr ? 'Kontrast' : 'Contrast',
          valueText: '%${(_config.bgContrast * 100).round()}',
          value: _config.bgContrast.clamp(0.80, 1.45),
          min: 0.80,
          max: 1.45,
          onChanged: (v) {
            setState(() => _config = _config.copyWith(bgContrast: v));
            _scheduleBackgroundPreviewRebuild();
          },
        ),

        _CompactScrubberSlider(
          label: isTr ? 'Kenar Vinyet' : 'Vignette',
          valueText: '%${(_config.bgVignette * 100).round()}',
          value: _config.bgVignette.clamp(0.0, 0.85),
          min: 0.0,
          max: 0.85,
          onChanged: (v) => setState(() => _config = _config.copyWith(bgVignette: v)),
        ),

        if (isPhotoMode && !isGifLoaded && _config.layout != StudioClockLayout.analog && seg != null)
          _CompactScrubberSlider(
            label: isTr ? 'Derinlik Maskesi' : 'Depth Mask',
            valueText: '${_config.maskThreshold}',
            value: _config.maskThreshold.toDouble(),
            min: 50,
            max: 235,
            onChanged: (v) {
              final t = v.round();
              setState(() => _config = _config.copyWith(maskThreshold: t, enableDepthLayer: true));
              _scheduleLiveMaskRebuild(t);
            },
          ),
      ],
    );
  }

  // ══════════════════════════════════════════════════════════════════════════
  // 2) SAAT (MAIN CLOCK) DEDICATED INSPECTOR
  // ══════════════════════════════════════════════════════════════════════════

  Widget _buildClockInspector(bool isTr) {
    final layoutItems = [
      SolisDropdownItem(value: StudioClockLayout.sideBySide, label: isTr ? 'Yan Yana (10:24)' : 'Wide (10:24)', icon: Icons.view_week_rounded),
      SolisDropdownItem(value: StudioClockLayout.stacked, label: isTr ? 'Üst Üste (10 / 24)' : 'Stacked (10 / 24)', icon: Icons.view_agenda_rounded),
      SolisDropdownItem(value: StudioClockLayout.editorialLeft, label: isTr ? 'Sol Hizalı Modern' : 'Editorial Left', icon: Icons.format_align_left_rounded),
      SolisDropdownItem(value: StudioClockLayout.analog, label: isTr ? 'Analog Saat (İbreler)' : 'Analog Hands', icon: Icons.watch_later_outlined),
    ];

    final fontItems = _fontDropdownItems(isTr);

    final treatmentItems = [
      SolisDropdownItem(value: StudioDigitTreatment.solid, label: isTr ? 'Dolu Klasik' : 'Solid', icon: Icons.title_rounded),
      SolisDropdownItem(value: StudioDigitTreatment.outline, label: isTr ? 'İçi Boş Kontur' : 'Hollow Outline', icon: Icons.check_box_outline_blank_rounded),
      SolisDropdownItem(value: StudioDigitTreatment.splitTone, label: isTr ? 'Çift Ton (Saat / Dakika Ayrı)' : 'Split Tone (HH / MM)', icon: Icons.contrast_rounded),
      SolisDropdownItem(value: StudioDigitTreatment.softGlow, label: isTr ? 'Derin Gölge & Kontur' : 'Drop Shadow', icon: Icons.deblur_rounded),
    ];

    final colonItems = [
      SolisDropdownItem(value: StudioColonStyle.colon, label: isTr ? 'İki Nokta (:)' : 'Colon (:)', icon: Icons.more_vert_rounded),
      SolisDropdownItem(value: StudioColonStyle.centerDot, label: isTr ? 'Orta Nokta (·)' : 'Center Dot (·)', icon: Icons.lens_rounded),
      SolisDropdownItem(value: StudioColonStyle.verticalBar, label: isTr ? 'Dikey Çizgi (|)' : 'Vertical Bar (|)', icon: Icons.horizontal_rule_rounded),
      SolisDropdownItem(value: StudioColonStyle.hidden, label: isTr ? 'Gizli (Boşluk)' : 'Hidden', icon: Icons.visibility_off_outlined),
    ];

    final handItems = [
      for (final h in [
        (StudioAnalogStyle.sword, isTr ? 'Kılıç (Santos / Dauphine)' : 'Sword (Dauphine)', isTr ? '3B fasetli geniş elmas bıçak' : '3D faceted diamond blade'),
        (StudioAnalogStyle.baton, isTr ? 'Fosforlu Çubuk İbre' : 'Baton Lume', isTr ? 'Düz omuzlu iç fosfor şeritli' : 'Recessed luminous insert'),
        (StudioAnalogStyle.skeleton, isTr ? 'İskelet (Açık Kesim)' : 'Skeleton Hollow', isTr ? 'İçi açık şeffaf pencere kesim' : 'True hollow cutout window'),
        (StudioAnalogStyle.breguet, isTr ? 'Breguet (Klasik Halka)' : 'Breguet Pomme', isTr ? 'Eksantrik içi boş ay halkası' : 'Eccentric moon-ring'),
        (StudioAnalogStyle.pilot, isTr ? 'Pilot (Havacılık Katedral)' : 'Pilot Cathedral', isTr ? 'Havacılık bölmeli fosfor bıçak' : 'Segmented aviation lozenge'),
        (StudioAnalogStyle.diver, isTr ? 'Dalgıç (Geniş Ok Uç)' : 'Diver Broad-Arrow', isTr ? 'Dalgıç madalyon ve geniş ok uç' : 'Medallion + broad arrow tip'),
        (StudioAnalogStyle.minimal, isTr ? 'Minimal (İnce İğne)' : 'Minimal Bauhaus', isTr ? 'Ultra ince silindirik tel' : 'Slender Bauhaus wire'),
      ])
        SolisDropdownItem(
          value: h.$1,
          label: h.$2,
          subtitle: h.$3,
          leading: HorologicalHandMiniIcon(
            style: h.$1,
            color: _config.clockColor,
            accentColor: _config.accentColor,
            size: 26,
          ),
        ),
    ];

    final numeralItems = [
      SolisDropdownItem(value: StudioDialNumerals.ticks, label: isTr ? '60 Dakika + Saat Çizgisi' : '60-Min & Hour Ticks', icon: Icons.av_timer_rounded),
      SolisDropdownItem(value: StudioDialNumerals.roman, label: isTr ? 'Romen Rakamları (XII·III·VI·IX)' : 'Roman (XII·III·VI·IX)', icon: Icons.account_balance_rounded),
      SolisDropdownItem(value: StudioDialNumerals.arabic, label: isTr ? 'Arap Rakamları (12·3·6·9)' : 'Arabic (12·3·6·9)', icon: Icons.pin_rounded),
      SolisDropdownItem(value: StudioDialNumerals.hoursOnly, label: isTr ? 'Sadece 12 Saat Çizgisi' : '12 Hour Markers Only', icon: Icons.flare_rounded),
      SolisDropdownItem(value: StudioDialNumerals.none, label: isTr ? 'Sade (İndekssiz)' : 'Clean (No Indices)', icon: Icons.circle_outlined),
    ];

    final (cx, ty, scale, minS, maxS) = _metricsForLayer(const StudioLayerTarget.clock());

    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        SolisDropdownField<StudioClockLayout>(
          label: isTr ? 'Saat Tipi & Düzeni' : 'Clock Layout',
          sheetTitle: isTr ? 'Saat Düzenini Seç' : 'Select Clock Layout',
          value: _config.layout,
          items: layoutItems,
          onChanged: (l) => _setConfig(
            _config.copyWith(layout: l, clearClockCenterX: true, clearSecondsPlacement: true),
          ),
        ),
        const SizedBox(height: 10),

        if (_config.layout == StudioClockLayout.analog) ...[
          Row(
            children: [
              Expanded(
                child: SolisDropdownField<StudioAnalogStyle>(
                  label: isTr ? 'İbre Bıçak Profili' : 'Hand Profile',
                  sheetTitle: isTr ? 'Saatçilik İbre Profili Seç (7 Tip)' : 'Select Hand Profile',
                  value: _config.analogStyle,
                  items: handItems,
                  onChanged: (st) => _setConfig(_config.copyWith(analogStyle: st)),
                ),
              ),
              const SizedBox(width: 8),
              Expanded(
                child: SolisDropdownField<StudioDialNumerals>(
                  label: isTr ? 'Kadran İndeksleri' : 'Dial Indices',
                  sheetTitle: isTr ? 'Kadran İndeks & Rakam Stili' : 'Select Dial Indices',
                  value: _config.showAnalogTicks ? _config.dialNumerals : StudioDialNumerals.none,
                  items: numeralItems,
                  onChanged: (numStyle) => _setConfig(
                    _config.copyWith(
                      showAnalogTicks: numStyle != StudioDialNumerals.none,
                      dialNumerals: numStyle,
                    ),
                  ),
                ),
              ),
            ],
          ),
          const SizedBox(height: 12),
          _CompactColorStripRow(
            label: isTr ? 'Akrep Rengi (Saat İbresi)' : 'Hour Hand Color',
            swatches: DepthWatchfaceCompiler.paletteSwatches,
            activeColor: _config.clockColor,
            onSelectSwatch: (c) => _setConfig(_config.copyWith(clockColor: c)),
            onOpenCustom: () => _showCustomColorSheet(
              title: isTr ? 'Akrep Rengi' : 'Hour Hand Color',
              initialColor: _config.clockColor,
              onSelected: (c) => _setConfig(_config.copyWith(clockColor: c)),
            ),
          ),
          const SizedBox(height: 10),
          _CompactColorStripRow(
            label: isTr ? 'Yelkovan Rengi (Dakika İbresi)' : 'Minute Hand Color',
            swatches: DepthWatchfaceCompiler.paletteSwatches,
            activeColor: _config.minuteColor ?? _config.clockColor,
            onSelectSwatch: (c) => _setConfig(_config.copyWith(minuteColor: c)),
            onOpenCustom: () => _showCustomColorSheet(
              title: isTr ? 'Yelkovan Rengi' : 'Minute Hand Color',
              initialColor: _config.minuteColor ?? _config.clockColor,
              onSelected: (c) => _setConfig(_config.copyWith(minuteColor: c)),
            ),
          ),
          const SizedBox(height: 10),
          _CompactColorStripRow(
            label: isTr ? 'Saniye İbresi & Vurgu Rengi' : 'Second Hand & Accent Color',
            swatches: DepthWatchfaceCompiler.accentSwatches,
            activeColor: _config.effectiveSecondHandColor,
            onSelectSwatch: (c) =>
                _setConfig(_config.copyWith(secondHandColor: c, accentColor: c)),
            onOpenCustom: () => _showCustomColorSheet(
              title: isTr ? 'Saniye İbresi Rengi' : 'Second Hand Color',
              initialColor: _config.effectiveSecondHandColor,
              onSelected: (c) => _setConfig(_config.copyWith(secondHandColor: c, accentColor: c)),
            ),
          ),
        ] else ...[
          Row(
            children: [
              Expanded(
                child: SolisDropdownField<DepthFontStyle>(
                  label: isTr ? 'Saat Yazı Fontu' : 'Clock Font',
                  sheetTitle: isTr ? 'Saat Tipografisi Seç' : 'Select Clock Font',
                  value: _config.fontStyle,
                  items: fontItems,
                  onChanged: (f) => _setConfig(_config.copyWith(fontStyle: f)),
                ),
              ),
              const SizedBox(width: 8),
              Expanded(
                child: SolisDropdownField<StudioDigitTreatment>(
                  label: isTr ? 'Rakam İşleme Stili' : 'Digit Style',
                  sheetTitle: isTr ? 'Rakam Görünüm Stili' : 'Select Digit Style',
                  value: _config.digitTreatment,
                  items: treatmentItems,
                  onChanged: (t) => _setConfig(_config.copyWith(digitTreatment: t)),
                ),
              ),
            ],
          ),
          if (_config.layout == StudioClockLayout.sideBySide) ...[
            const SizedBox(height: 10),
            SolisDropdownField<StudioColonStyle>(
              label: isTr ? 'Saat-Dakika Ayraç Sembolü' : 'Separator Style',
              sheetTitle: isTr ? 'Saat Ayraç Sembolü Seç' : 'Select Separator',
              value: _config.colonStyle,
              items: colonItems,
              onChanged: (cs) => _setConfig(_config.copyWith(colonStyle: cs)),
            ),
          ],
          const SizedBox(height: 12),
          _CompactColorStripRow(
            label: _config.digitTreatment == StudioDigitTreatment.splitTone
                ? (isTr ? 'Saat Rakam Rengi (HH)' : 'Hour Color (HH)')
                : (isTr ? 'Saat Rakam Rengi' : 'Clock Color'),
            swatches: DepthWatchfaceCompiler.paletteSwatches,
            activeColor: _config.clockColor,
            onSelectSwatch: (c) => _setConfig(_config.copyWith(clockColor: c)),
            onOpenCustom: () => _showCustomColorSheet(
              title: isTr ? 'Saat Rengi' : 'Clock Color',
              initialColor: _config.clockColor,
              onSelected: (c) => _setConfig(_config.copyWith(clockColor: c)),
            ),
          ),
          if (_config.digitTreatment == StudioDigitTreatment.splitTone) ...[
            const SizedBox(height: 10),
            _CompactColorStripRow(
              label: isTr ? 'Dakika Rakam Rengi (MM)' : 'Minute Color (MM)',
              swatches: DepthWatchfaceCompiler.paletteSwatches,
              activeColor: _config.effectiveMinuteColor,
              onSelectSwatch: (c) => _setConfig(_config.copyWith(minuteColor: c)),
              onOpenCustom: () => _showCustomColorSheet(
                title: isTr ? 'Dakika Rengi (MM)' : 'Minute Color (MM)',
                initialColor: _config.effectiveMinuteColor,
                onSelected: (c) => _setConfig(_config.copyWith(minuteColor: c)),
              ),
            ),
          ],
          const SizedBox(height: 10),
          _CompactColorStripRow(
            label: isTr ? 'Genel Vurgu Rengi (Ayraç / Çerçeve)' : 'Global Accent Color',
            swatches: DepthWatchfaceCompiler.accentSwatches,
            activeColor: _config.accentColor,
            onSelectSwatch: (c) => _setConfig(_config.copyWith(accentColor: c)),
            onOpenCustom: () => _showCustomColorSheet(
              title: isTr ? 'Vurgu Rengi' : 'Accent Color',
              initialColor: _config.accentColor,
              onSelected: (c) => _setConfig(_config.copyWith(accentColor: c)),
            ),
          ),
        ],

        const SizedBox(height: 12),
        _LayerTransformControls(
          isTr: isTr,
          cx: cx,
          ty: ty,
          scale: scale,
          minScale: minS,
          maxScale: maxS,
          onScaleChanged: (s) => _updateLayerPlacement(const StudioLayerTarget.clock(), scale: s),
          onCenterX: () => _updateLayerPlacement(
            const StudioLayerTarget.clock(),
            centerX: 120,
            recordHistory: true,
          ),
          onReset: () => _setConfig(
            _config.copyWith(clearClockCenterX: true, clearClockScale: true, clockTopY: 48, analogCenterY: 140),
          ),
          onNudge: (dx, dy) => _updateLayerPlacement(
            const StudioLayerTarget.clock(),
            centerX: cx + dx,
            topY: ty + dy,
            recordHistory: true,
          ),
        ),
      ],
    );
  }

  // ══════════════════════════════════════════════════════════════════════════
  // 3) SANİYE (LIVE SECONDS — TYPE 6) DEDICATED INSPECTOR
  // ══════════════════════════════════════════════════════════════════════════

  Widget _buildSecondsInspector(bool isTr) {
    final (cx, ty, scale, minS, maxS) = _metricsForLayer(const StudioLayerTarget.seconds());

    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        _StudioSwitchRow(
          title: isTr ? 'Canlı Akan Saniye (Donanım Type 6)' : 'Live Ticking Seconds (Type 6)',
          subtitle: isTr ? '500 ms donanım zamanlayıcıyla canlı akar' : 'Ticks live via 500 ms timer',
          value: _config.showLiveSeconds,
          onChanged: (v) => _setConfig(_config.copyWith(showLiveSeconds: v)),
        ),
        if (_config.showLiveSeconds) ...[
          const SizedBox(height: 12),
          Row(
            children: [
              Expanded(
                child: SolisDropdownField<DepthFontStyle>(
                  label: isTr ? 'Saniye Fontu' : 'Seconds Font',
                  sheetTitle: isTr ? 'Saniye Yazı Fontu Seç' : 'Select Seconds Font',
                  value: _config.effectiveSecondsFont,
                  items: _fontDropdownItems(isTr),
                  onChanged: (f) => _setConfig(_config.copyWith(secondsFontStyle: f)),
                ),
              ),
              const SizedBox(width: 8),
              Expanded(
                child: SolisDropdownField<StudioComplicationStyle>(
                  label: isTr ? 'Saniye Çerçevesi' : 'Seconds Frame',
                  sheetTitle: isTr ? 'Saniye Çerçeve Stili Seç' : 'Select Seconds Frame',
                  value: _config.secondsContainerStyle,
                  items: _containerDropdownItems(isTr),
                  onChanged: (st) => _setConfig(_config.copyWith(secondsContainerStyle: st)),
                ),
              ),
            ],
          ),
          const SizedBox(height: 12),
          _CompactColorStripRow(
            label: isTr ? 'Saniye Özel Rengi' : 'Seconds Color',
            swatches: DepthWatchfaceCompiler.accentSwatches,
            activeColor: _config.effectiveSecondsColor,
            onSelectSwatch: (c) => _setConfig(_config.copyWith(secondsColor: c)),
            onOpenCustom: () => _showCustomColorSheet(
              title: isTr ? 'Saniye Rengi' : 'Seconds Color',
              initialColor: _config.effectiveSecondsColor,
              onSelected: (c) => _setConfig(_config.copyWith(secondsColor: c)),
            ),
          ),
          const SizedBox(height: 12),
          _LayerTransformControls(
            isTr: isTr,
            cx: cx,
            ty: ty,
            scale: scale,
            minScale: minS,
            maxScale: maxS,
            onScaleChanged: (s) =>
                _updateLayerPlacement(const StudioLayerTarget.seconds(), scale: s),
            onCenterX: () => _updateLayerPlacement(
              const StudioLayerTarget.seconds(),
              centerX: 120,
              recordHistory: true,
            ),
            onReset: () => _setConfig(_config.copyWith(clearSecondsPlacement: true)),
            onNudge: (dx, dy) => _updateLayerPlacement(
              const StudioLayerTarget.seconds(),
              centerX: cx + dx,
              topY: ty + dy,
              recordHistory: true,
            ),
          ),
        ],
      ],
    );
  }

  // ══════════════════════════════════════════════════════════════════════════
  // 4) TARİH (MULTI-FORMAT DATE) DEDICATED INSPECTOR
  // ══════════════════════════════════════════════════════════════════════════

  Widget _buildDateInspector(bool isTr) {
    final formatItems = [
      SolisDropdownItem(
        value: StudioDateFormat.weekdayDayMonth,
        label: isTr ? 'Tam Tarih (SUN · 22 NOV)' : 'Full (SUN · 22 NOV)',
        subtitle: 'Type 15 + Type 13 + Type 12',
        icon: Icons.calendar_month_rounded,
      ),
      SolisDropdownItem(
        value: StudioDateFormat.dayMonth,
        label: isTr ? 'Gün & Ay (22 · NOV)' : 'Day & Month (22 · NOV)',
        subtitle: 'Type 13 + Type 12',
        icon: Icons.event_rounded,
      ),
      SolisDropdownItem(
        value: StudioDateFormat.weekdayDay,
        label: isTr ? 'Haftanın Günü & Gün (SUN · 22)' : 'Weekday & Day (SUN · 22)',
        subtitle: 'Type 15 + Type 13',
        icon: Icons.today_rounded,
      ),
      SolisDropdownItem(
        value: StudioDateFormat.numericSlash,
        label: isTr ? 'Sayısal Tarih (11 / 22)' : 'Numeric (11 / 22)',
        subtitle: 'Type 11 + Type 14 + Type 13',
        icon: Icons.pin_rounded,
      ),
      SolisDropdownItem(
        value: StudioDateFormat.dayOnlyWindow,
        label: isTr ? 'Sadece Gün Penceresi (22)' : 'Date Aperture (22)',
        subtitle: isTr ? 'Klasik mekanik saat takvim penceresi (Type 13)' : 'Horological date window',
        icon: Icons.crop_square_rounded,
      ),
    ];

    final (cx, ty, scale, minS, maxS) = _metricsForLayer(const StudioLayerTarget.date());
    final effDateColor = _config.dateColor ?? const Color(0xFFF5F6F8);

    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        _StudioSwitchRow(
          title: isTr ? 'Tarih & Takvim Katmanı' : 'Date & Calendar Layer',
          subtitle: isTr ? 'Saat üstünde istediğin konuma sürükleyebilirsin' : 'Drag anywhere on watch',
          value: _config.showDate,
          onChanged: (v) => _setConfig(_config.copyWith(showDate: v)),
        ),
        if (_config.showDate) ...[
          const SizedBox(height: 12),
          SolisDropdownField<StudioDateFormat>(
            label: isTr ? 'Tarih Gösterim Formatı' : 'Date Format',
            sheetTitle: isTr ? 'Tarih Formatı Seç (5 Tip)' : 'Select Date Format',
            value: _config.dateFormat,
            items: formatItems,
            onChanged: (fmt) => _setConfig(_config.copyWith(dateFormat: fmt)),
          ),
          const SizedBox(height: 10),
          Row(
            children: [
              Expanded(
                child: SolisDropdownField<DepthFontStyle>(
                  label: isTr ? 'Tarih Fontu' : 'Date Font',
                  sheetTitle: isTr ? 'Tarih Yazı Fontu Seç' : 'Select Date Font',
                  value: _config.dateFontStyle,
                  items: _fontDropdownItems(isTr),
                  onChanged: (f) => _setConfig(_config.copyWith(dateFontStyle: f)),
                ),
              ),
              const SizedBox(width: 8),
              Expanded(
                child: SolisDropdownField<StudioComplicationStyle>(
                  label: isTr ? 'Takvim Çerçevesi' : 'Date Frame',
                  sheetTitle: isTr ? 'Tarih Kutu / Pencere Stili' : 'Select Date Frame',
                  value: _config.dateContainerStyle,
                  items: _containerDropdownItems(isTr),
                  onChanged: (st) => _setConfig(_config.copyWith(dateContainerStyle: st)),
                ),
              ),
            ],
          ),
          const SizedBox(height: 12),
          _CompactColorStripRow(
            label: isTr ? 'Tarih Yazı Rengi' : 'Date Text Color',
            swatches: DepthWatchfaceCompiler.paletteSwatches,
            activeColor: effDateColor,
            onSelectSwatch: (c) => _setConfig(_config.copyWith(dateColor: c)),
            onOpenCustom: () => _showCustomColorSheet(
              title: isTr ? 'Tarih Yazı Rengi' : 'Date Text Color',
              initialColor: effDateColor,
              onSelected: (c) => _setConfig(_config.copyWith(dateColor: c)),
            ),
          ),
          const SizedBox(height: 12),
          _LayerTransformControls(
            isTr: isTr,
            cx: cx,
            ty: ty,
            scale: scale,
            minScale: minS,
            maxScale: maxS,
            onScaleChanged: (s) => _updateLayerPlacement(const StudioLayerTarget.date(), scale: s),
            onCenterX: () => _updateLayerPlacement(
              const StudioLayerTarget.date(),
              centerX: 120,
              recordHistory: true,
            ),
            onReset: () => _setConfig(
              _config.copyWith(
                datePlacement: const StudioElementPlacement(centerX: 120, topY: 14, scale: 1.0),
              ),
            ),
            onNudge: (dx, dy) => _updateLayerPlacement(
              const StudioLayerTarget.date(),
              centerX: cx + dx,
              topY: ty + dy,
              recordHistory: true,
            ),
          ),
        ],
      ],
    );
  }

  // ══════════════════════════════════════════════════════════════════════════
  // 5) PER-TELEMETRY WIDGET DEDICATED INSPECTOR (ALL 10 HARDWARE WIDGETS!)
  // ══════════════════════════════════════════════════════════════════════════

  Widget _buildComplicationInspector(bool isTr, StudioComplication comp) {
    final spec = _config.specFor(comp);
    final effContainer = _config.containerStyleFor(comp);
    final effFont = spec.fontStyle ??
        (_config.fontStyle == DepthFontStyle.pixelArt ? DepthFontStyle.pixelArt : DepthFontStyle.mono);
    final effAccent = spec.accentColor ?? _config.accentColor;
    final effValueColor = spec.valueColor ?? const Color(0xFFF5F6F8);
    final isGaugeOrBadge = comp == StudioComplication.batteryBar ||
        comp == StudioComplication.stepGoalGauge ||
        comp == StudioComplication.bluetooth ||
        comp == StudioComplication.amPm;

    final layoutItems = [
      SolisDropdownItem(
        value: ComplicationLayoutMode.iconTop,
        label: isTr ? 'İkon Üstte · Değer Altta' : 'Icon Top · Value Bottom',
        icon: Icons.vertical_split_rounded,
      ),
      SolisDropdownItem(
        value: ComplicationLayoutMode.iconLeft,
        label: isTr ? 'İkon Solda · Yatay Satır' : 'Icon Left · Inline Row',
        icon: Icons.horizontal_split_rounded,
      ),
      SolisDropdownItem(
        value: ComplicationLayoutMode.labelTop,
        label: isTr ? 'Metin Başlık Üstte (BAT/STP)' : 'Text Label Top',
        icon: Icons.text_fields_rounded,
      ),
      SolisDropdownItem(
        value: ComplicationLayoutMode.valueOnly,
        label: isTr ? 'Sadece Saf Değer (İkonsuz)' : 'Pure Value Only',
        icon: Icons.numbers_rounded,
      ),
    ];

    final iconItems = _iconVariantDropdownItems(isTr, comp, effAccent);
    final target = StudioLayerTarget.complication(comp);
    final (cx, ty, scale, minS, maxS) = _metricsForLayer(target);

    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        // Component Header Bar with Copy-Style & Remove actions
        Row(
          children: [
            Container(
              width: 32,
              height: 32,
              decoration: BoxDecoration(
                color: SolisColors.selectionSurface,
                borderRadius: BorderRadius.circular(9),
                border: Border.all(color: SolisColors.vermilion),
              ),
              child: Center(
                child: TelemetryMiniIcon(
                  complication: comp,
                  variant: spec.iconVariant,
                  color: effAccent,
                  size: 18,
                ),
              ),
            ),
            const SizedBox(width: 9),
            Expanded(
              child: Text(
                StudioLayerTarget.complicationTitle(comp, isTr),
                style: const TextStyle(color: Colors.white, fontSize: 13.5, fontWeight: FontWeight.w700),
              ),
            ),
            TextButton.icon(
              style: TextButton.styleFrom(
                minimumSize: const Size(0, 30),
                padding: const EdgeInsets.symmetric(horizontal: 8),
              ),
              onPressed: () => _copySpecStyleToAllComplications(comp),
              icon: const Icon(Icons.copy_all_rounded, size: 15, color: SolisColors.inkSecondary),
              label: Text(
                isTr ? 'Tümüne Kopyala' : 'Sync All',
                style: const TextStyle(color: SolisColors.inkSecondary, fontSize: 11),
              ),
            ),
            IconButton(
              tooltip: isTr ? 'Bu Bileşeni Kaldır' : 'Remove Widget',
              visualDensity: VisualDensity.compact,
              onPressed: () => _toggleComplication(comp),
              icon: const Icon(Icons.delete_outline_rounded, size: 19, color: SolisColors.signalCrimson),
            ),
          ],
        ),
        const SizedBox(height: 10),

        if (!isGaugeOrBadge) ...[
          Row(
            children: [
              Expanded(
                child: SolisDropdownField<ComplicationLayoutMode>(
                  label: isTr ? 'Bileşen Yerleşimi' : 'Widget Layout',
                  sheetTitle: isTr ? 'Bileşen Yerleşim Düzeni' : 'Select Widget Layout',
                  value: spec.layoutMode,
                  items: layoutItems,
                  onChanged: (m) => _updateCompSpec(comp, spec.copyWith(layoutMode: m)),
                ),
              ),
              const SizedBox(width: 8),
              Expanded(
                child: SolisDropdownField<ComplicationIconVariant>(
                  label: isTr ? 'İkon Tasarımı' : 'Icon Variant',
                  sheetTitle: isTr ? 'İkon Sembol Stili Seç' : 'Select Icon Variant',
                  value: spec.iconVariant,
                  items: iconItems,
                  onChanged: (iv) => _updateCompSpec(comp, spec.copyWith(iconVariant: iv)),
                ),
              ),
            ],
          ),
          const SizedBox(height: 10),
        ] else if (comp != StudioComplication.amPm) ...[
          SolisDropdownField<ComplicationIconVariant>(
            label: isTr ? 'Gösterge / İkon Tasarımı' : 'Gauge / Icon Style',
            sheetTitle: isTr ? 'Gösterge Görünümü Seç' : 'Select Gauge Style',
            value: spec.iconVariant,
            items: iconItems,
            onChanged: (iv) => _updateCompSpec(comp, spec.copyWith(iconVariant: iv)),
          ),
          const SizedBox(height: 10),
        ],

        Row(
          children: [
            Expanded(
              child: SolisDropdownField<StudioComplicationStyle>(
                label: isTr ? 'Çerçeve / Alt-Kadran' : 'Container Frame',
                sheetTitle: isTr ? 'Bileşen Çerçeve Stili Seç' : 'Select Container Style',
                value: effContainer,
                items: _containerDropdownItems(isTr),
                onChanged: (st) => _updateCompSpec(comp, spec.copyWith(containerStyle: st)),
              ),
            ),
            if (!isGaugeOrBadge || comp == StudioComplication.amPm) ...[
              const SizedBox(width: 8),
              Expanded(
                child: SolisDropdownField<DepthFontStyle>(
                  label: isTr ? 'Değer Yazı Fontu' : 'Value Font',
                  sheetTitle: isTr ? 'Değer Yazı Fontu Seç' : 'Select Value Font',
                  value: effFont,
                  items: _fontDropdownItems(isTr),
                  onChanged: (f) => _updateCompSpec(comp, spec.copyWith(fontStyle: f)),
                ),
              ),
            ],
          ],
        ),

        if (comp == StudioComplication.heartRate) ...[
          const SizedBox(height: 10),
          _StudioSwitchRow(
            title: isTr ? 'Canlı Atan Kalp İkonu (Type 18)' : 'Live Pulsing Heart (Type 18)',
            subtitle: isTr ? 'PPG nabız sensörü ölçüm yaparken ikon atar' : 'Pulses during active HR scan',
            value: spec.livePulseIcon,
            onChanged: (v) => _updateCompSpec(comp, spec.copyWith(livePulseIcon: v)),
          ),
        ],

        const SizedBox(height: 12),
        _CompactColorStripRow(
          label: isTr ? 'İkon & Çerçeve Rengi' : 'Icon & Frame Color',
          swatches: DepthWatchfaceCompiler.accentSwatches,
          activeColor: effAccent,
          onSelectSwatch: (c) => _updateCompSpec(comp, spec.copyWith(accentColor: c)),
          onOpenCustom: () => _showCustomColorSheet(
            title: isTr ? 'İkon & Çerçeve Rengi' : 'Icon & Frame Color',
            initialColor: effAccent,
            onSelected: (c) => _updateCompSpec(comp, spec.copyWith(accentColor: c)),
          ),
        ),

        if (!isGaugeOrBadge || comp == StudioComplication.amPm) ...[
          const SizedBox(height: 10),
          _CompactColorStripRow(
            label: isTr ? 'Değer Yazı Rengi' : 'Value Text Color',
            swatches: DepthWatchfaceCompiler.paletteSwatches,
            activeColor: effValueColor,
            onSelectSwatch: (c) => _updateCompSpec(comp, spec.copyWith(valueColor: c)),
            onOpenCustom: () => _showCustomColorSheet(
              title: isTr ? 'Değer Yazı Rengi' : 'Value Text Color',
              initialColor: effValueColor,
              onSelected: (c) => _updateCompSpec(comp, spec.copyWith(valueColor: c)),
            ),
          ),
        ],

        const SizedBox(height: 12),
        _LayerTransformControls(
          isTr: isTr,
          cx: cx,
          ty: ty,
          scale: scale,
          minScale: minS,
          maxScale: maxS,
          onScaleChanged: (s) => _updateLayerPlacement(target, scale: s),
          onCenterX: () => _updateLayerPlacement(target, centerX: 120, recordHistory: true),
          onReset: () {
            final map = Map<StudioComplication, StudioElementPlacement>.from(
              _config.complicationPlacements,
            )..remove(comp);
            _setConfig(_config.copyWith(complicationPlacements: map));
          },
          onNudge: (dx, dy) => _updateLayerPlacement(
            target,
            centerX: cx + dx,
            topY: ty + dy,
            recordHistory: true,
          ),
        ),
      ],
    );
  }

  // ── Shared Dropdown Item Builders ────────────────────────────────────────

  List<SolisDropdownItem<DepthFontStyle>> _fontDropdownItems(bool isTr) => [
        const SolisDropdownItem(
          value: DepthFontStyle.grotesk,
          label: 'Plus Jakarta Grotesk',
          subtitle: 'Modern geometrik kalın sans',
          icon: Icons.font_download_rounded,
        ),
        const SolisDropdownItem(
          value: DepthFontStyle.serif,
          label: 'Editorial Serif',
          subtitle: 'Klasik yüksek kontrastlı serif',
          icon: Icons.menu_book_rounded,
        ),
        const SolisDropdownItem(
          value: DepthFontStyle.pixelArt,
          label: '16-Bit Pixel (6×9)',
          subtitle: 'Keskin tam-sayı retro piksel fontu',
          icon: Icons.grid_4x4_rounded,
        ),
        SolisDropdownItem(
          value: DepthFontStyle.dotMatrix,
          label: isTr ? '5×7 LED Nokta Matris' : '5×7 LED Dot Matrix',
          subtitle: 'Monolith dairesel nokta matrisi',
          icon: Icons.blur_on_rounded,
        ),
        const SolisDropdownItem(
          value: DepthFontStyle.mono,
          label: 'JetBrains Mono',
          subtitle: 'Teknik tablo hizalı monospace',
          icon: Icons.terminal_rounded,
        ),
        SolisDropdownItem(
          value: DepthFontStyle.thin,
          label: isTr ? 'Ultra İnce Modern' : 'Ultra Light',
          subtitle: 'Zarif ince çizgili tipografi',
          icon: Icons.text_format_rounded,
        ),
      ];

  List<SolisDropdownItem<StudioComplicationStyle>> _containerDropdownItems(bool isTr) => [
        SolisDropdownItem(
          value: StudioComplicationStyle.minimal,
          label: isTr ? 'Çerçevesiz Sade' : 'Minimal Frameless',
          icon: Icons.crop_free_rounded,
        ),
        SolisDropdownItem(
          value: StudioComplicationStyle.glassPill,
          label: isTr ? 'Kapsül Hap (Pill)' : 'Glass Pill',
          icon: Icons.smart_button_rounded,
        ),
        SolisDropdownItem(
          value: StudioComplicationStyle.tacticalBox,
          label: isTr ? 'Taktik / RPG Kutu' : 'Tactical RPG Box',
          icon: Icons.developer_board_rounded,
        ),
        SolisDropdownItem(
          value: StudioComplicationStyle.circularPod,
          label: isTr ? 'Dairesel Alt-Kadran (Pod)' : 'Circular Subdial Pod',
          icon: Icons.radio_button_unchecked_rounded,
        ),
        SolisDropdownItem(
          value: StudioComplicationStyle.underlineAccent,
          label: isTr ? 'Alt Vurgu Çizgili' : 'Underline Accent',
          icon: Icons.border_bottom_rounded,
        ),
      ];

  List<SolisDropdownItem<ComplicationIconVariant>> _iconVariantDropdownItems(
    bool isTr,
    StudioComplication comp,
    Color previewColor,
  ) {
    final labels = switch (comp) {
      StudioComplication.battery => [
          isTr ? 'Yatay Batarya Hücresi' : 'Battery Cell',
          isTr ? 'Çizgisel Şimşek (Outline)' : 'Bolt Outline',
          isTr ? 'Dolu Şimşek (Bolt)' : 'Solid Bolt',
          isTr ? 'Güç Çekirdeği Halkası' : 'Power Core',
        ],
      StudioComplication.batteryBar => [
          isTr ? '5-Hücre Taktik Blok Bar' : '5-Cell Tactical Bar',
          isTr ? 'Yumuşak Kapsül Dolum Barı' : 'Smooth Capsule Bar',
          isTr ? '5-Segment LED Gösterge' : '5-Segment LED',
          isTr ? 'Kompakt Güç Barı' : 'Compact Power Bar',
        ],
      StudioComplication.stepGoalGauge => [
          isTr ? 'Dairesel Aktivite Halkası' : 'Circular Activity Ring',
          isTr ? '10-Segment Yatay İlerleme' : '10-Segment Progress Bar',
          isTr ? 'Teknik Takometre Barı' : 'Technical Bar',
          isTr ? 'Minimal Hedef Halkası' : 'Minimal Ring',
        ],
      StudioComplication.heartRate => [
          isTr ? 'Klasik Dolu Kalp' : 'Solid Heart',
          isTr ? 'Çizgisel Kalp (Outline)' : 'Outline Heart',
          isTr ? 'EKG Nabız Dalgası' : 'ECG Pulse Wave',
          isTr ? 'Tıbbi Artı Sembolü' : 'Medical Cross',
        ],
      StudioComplication.steps => [
          isTr ? 'Çift Ayak İzi' : 'Footsteps',
          isTr ? 'İleri Çift Ok (Chevron)' : 'Double Chevron',
          isTr ? 'Hedef Halkası' : 'Target Rings',
          isTr ? 'Minimal Adım İzi' : 'Minimal Step',
        ],
      StudioComplication.calories => [
          isTr ? 'Klasik Alev' : 'Classic Flame',
          isTr ? 'Çizgisel Alev (Outline)' : 'Outline Flame',
          isTr ? 'Termal Elmas Çekirdek' : 'Thermal Core',
          isTr ? 'Kor Alevi' : 'Ember',
        ],
      StudioComplication.distance => [
          isTr ? 'Harita Konum Pini' : 'Location Pin',
          isTr ? 'Rota İğnesi' : 'Route Pin',
          isTr ? 'Pusula İğnesi' : 'Compass Needle',
          isTr ? 'Minimal Rota' : 'Minimal Route',
        ],
      _ => [
          isTr ? 'Klasik Sembol' : 'Classic',
          isTr ? 'Modern Çizgi' : 'Modern Outline',
          isTr ? 'Teknik Sembol' : 'Technical',
          isTr ? 'Minimal Rozet' : 'Minimal',
        ],
    };

    const variants = ComplicationIconVariant.values;
    return [
      for (var i = 0; i < variants.length; i++)
        SolisDropdownItem(
          value: variants[i],
          label: labels[i],
          leading: TelemetryMiniIcon(
            complication: comp,
            variant: variants[i],
            color: previewColor,
            size: 20,
          ),
        ),
    ];
  }
}

class _SmallSwatchCircle extends StatelessWidget {
  const _SmallSwatchCircle({required this.color});

  final Color color;

  @override
  Widget build(BuildContext context) {
    return Container(
      width: 16,
      height: 16,
      decoration: BoxDecoration(
        shape: BoxShape.circle,
        color: color,
        border: Border.all(color: const Color(0x66FFFFFF), width: 1.0),
      ),
    );
  }
}

class _LayerTransformControls extends StatelessWidget {
  const _LayerTransformControls({
    required this.isTr,
    required this.cx,
    required this.ty,
    required this.scale,
    required this.minScale,
    required this.maxScale,
    required this.onScaleChanged,
    required this.onCenterX,
    required this.onReset,
    required this.onNudge,
  });

  final bool isTr;
  final int cx;
  final int ty;
  final double scale;
  final double minScale;
  final double maxScale;
  final ValueChanged<double> onScaleChanged;
  final VoidCallback onCenterX;
  final VoidCallback onReset;
  final void Function(int dx, int dy) onNudge;

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.fromLTRB(11, 9, 11, 9),
      decoration: BoxDecoration(
        color: SolisColors.surfaceShell,
        borderRadius: BorderRadius.circular(14),
        border: Border.all(color: SolisColors.border),
      ),
      child: Column(
        children: [
          Row(
            children: [
              Text(
                isTr ? 'Boyut & Konum' : 'Scale & Position',
                style: const TextStyle(
                  color: SolisColors.inkSecondary,
                  fontSize: 11.5,
                  fontWeight: FontWeight.w600,
                ),
              ),
              const SizedBox(width: 7),
              Text(
                '%${(scale * 100).round()}',
                style: SolisTheme.mono(size: 11.2, color: Colors.white, weight: FontWeight.w700),
              ),
              const Spacer(),
              Text(
                'X:$cx · Y:$ty',
                style: SolisTheme.mono(size: 11, color: SolisColors.inkSecondary),
              ),
            ],
          ),
          SliderTheme(
            data: SliderTheme.of(context).copyWith(
              trackHeight: 3.5,
              thumbShape: const RoundSliderThumbShape(enabledThumbRadius: 7),
              overlayShape: const RoundSliderOverlayShape(overlayRadius: 12),
            ),
            child: Slider(
              value: scale.clamp(minScale, maxScale),
              min: minScale,
              max: maxScale,
              onChanged: onScaleChanged,
            ),
          ),
          Row(
            children: [
              GestureDetector(
                onTap: onCenterX,
                child: Container(
                  padding: const EdgeInsets.symmetric(horizontal: 9, vertical: 5.5),
                  decoration: BoxDecoration(
                    color: SolisColors.surfaceElevated,
                    borderRadius: BorderRadius.circular(9),
                    border: Border.all(color: SolisColors.borderStrong),
                  ),
                  child: Row(
                    mainAxisSize: MainAxisSize.min,
                    children: [
                      const Icon(Icons.align_horizontal_center_rounded,
                          size: 13.5, color: Colors.white),
                      const SizedBox(width: 4),
                      Text(
                        isTr ? 'X Ortala' : 'Center X',
                        style: const TextStyle(
                          color: Colors.white,
                          fontSize: 11,
                          fontWeight: FontWeight.w600,
                        ),
                      ),
                    ],
                  ),
                ),
              ),
              const SizedBox(width: 6),
              GestureDetector(
                onTap: onReset,
                child: Container(
                  padding: const EdgeInsets.symmetric(horizontal: 9, vertical: 5.5),
                  decoration: BoxDecoration(
                    color: SolisColors.surfaceElevated,
                    borderRadius: BorderRadius.circular(9),
                    border: Border.all(color: SolisColors.borderStrong),
                  ),
                  child: Text(
                    isTr ? 'Sıfırla' : 'Reset',
                    style: const TextStyle(
                      color: SolisColors.inkSecondary,
                      fontSize: 11,
                      fontWeight: FontWeight.w600,
                    ),
                  ),
                ),
              ),
              const Spacer(),
              _SmallNudgeBtn(icon: Icons.chevron_left_rounded, onTap: () => onNudge(-2, 0)),
              const SizedBox(width: 4),
              _SmallNudgeBtn(icon: Icons.keyboard_arrow_up_rounded, onTap: () => onNudge(0, -2)),
              const SizedBox(width: 4),
              _SmallNudgeBtn(icon: Icons.keyboard_arrow_down_rounded, onTap: () => onNudge(0, 2)),
              const SizedBox(width: 4),
              _SmallNudgeBtn(icon: Icons.chevron_right_rounded, onTap: () => onNudge(2, 0)),
            ],
          ),
        ],
      ),
    );
  }
}

class _SmallNudgeBtn extends StatelessWidget {
  const _SmallNudgeBtn({required this.icon, required this.onTap});

  final IconData icon;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    return GestureDetector(
      onTap: onTap,
      child: Container(
        width: 28,
        height: 28,
        decoration: BoxDecoration(
          color: SolisColors.surfaceElevated,
          borderRadius: BorderRadius.circular(8),
          border: Border.all(color: SolisColors.borderStrong),
        ),
        child: Icon(icon, size: 16, color: Colors.white),
      ),
    );
  }
}

class _CompactScrubberSlider extends StatelessWidget {
  const _CompactScrubberSlider({
    required this.label,
    required this.valueText,
    required this.value,
    required this.min,
    required this.max,
    required this.onChanged,
  });

  final String label;
  final String valueText;
  final double value;
  final double min;
  final double max;
  final ValueChanged<double> onChanged;

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 2),
      child: Row(
        children: [
          SizedBox(
            width: 96,
            child: Text(
              label,
              maxLines: 1,
              overflow: TextOverflow.ellipsis,
              style: const TextStyle(color: SolisColors.inkSecondary, fontSize: 11.8),
            ),
          ),
          Expanded(
            child: SliderTheme(
              data: SliderTheme.of(context).copyWith(
                trackHeight: 3.5,
                thumbShape: const RoundSliderThumbShape(enabledThumbRadius: 7),
                overlayShape: const RoundSliderOverlayShape(overlayRadius: 13),
              ),
              child: Slider(
                value: value.clamp(min, max),
                min: min,
                max: max,
                onChanged: onChanged,
              ),
            ),
          ),
          SizedBox(
            width: 44,
            child: Text(
              valueText,
              textAlign: TextAlign.right,
              style: SolisTheme.mono(size: 11, color: Colors.white),
            ),
          ),
        ],
      ),
    );
  }
}

class _CompactColorStripRow extends StatelessWidget {
  const _CompactColorStripRow({
    required this.label,
    required this.swatches,
    required this.activeColor,
    required this.onSelectSwatch,
    required this.onOpenCustom,
  });

  final String label;
  final List<Color> swatches;
  final Color activeColor;
  final ValueChanged<Color> onSelectSwatch;
  final VoidCallback onOpenCustom;

  @override
  Widget build(BuildContext context) {
    final isCustom = !swatches.any((s) => s.toARGB32() == activeColor.toARGB32());
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Text(
          label,
          style: const TextStyle(
            color: SolisColors.inkSecondary,
            fontSize: 11.5,
            fontWeight: FontWeight.w600,
          ),
        ),
        const SizedBox(height: 6),
        SingleChildScrollView(
          scrollDirection: Axis.horizontal,
          child: Row(
            children: [
              _CustomColorWheelDot(
                activeColor: activeColor,
                selected: isCustom,
                onTap: onOpenCustom,
              ),
              const SizedBox(width: 8),
              for (final swatch in swatches)
                Padding(
                  padding: const EdgeInsets.only(right: 8),
                  child: _ColorDot(
                    color: swatch,
                    selected: activeColor.toARGB32() == swatch.toARGB32(),
                    onTap: () => onSelectSwatch(swatch),
                  ),
                ),
            ],
          ),
        ),
      ],
    );
  }
}

class _StudioSwitchRow extends StatelessWidget {
  const _StudioSwitchRow({
    required this.title,
    required this.subtitle,
    required this.value,
    required this.onChanged,
  });

  final String title;
  final String subtitle;
  final bool value;
  final ValueChanged<bool> onChanged;

  @override
  Widget build(BuildContext context) {
    return GestureDetector(
      behavior: HitTestBehavior.opaque,
      onTap: () {
        HapticFeedback.selectionClick();
        onChanged(!value);
      },
      child: Container(
        padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 9),
        decoration: BoxDecoration(
          color: SolisColors.surfaceElevated,
          borderRadius: BorderRadius.circular(14),
          border: Border.all(color: SolisColors.borderStrong),
        ),
        child: Row(
          children: [
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(
                    title,
                    style: const TextStyle(
                      color: SolisColors.inkPrimary,
                      fontSize: 13,
                      fontWeight: FontWeight.w600,
                    ),
                  ),
                  const SizedBox(height: 1.5),
                  Text(
                    subtitle,
                    style: const TextStyle(color: SolisColors.inkSecondary, fontSize: 11),
                  ),
                ],
              ),
            ),
            const SizedBox(width: 10),
            Switch(value: value, onChanged: onChanged),
          ],
        ),
      ),
    );
  }
}

class _StudioMediaButton extends StatelessWidget {
  const _StudioMediaButton({
    required this.icon,
    required this.label,
    required this.selected,
    required this.onTap,
    this.compact = false,
  });

  final IconData icon;
  final String label;
  final bool selected;
  final VoidCallback? onTap;
  final bool compact;

  @override
  Widget build(BuildContext context) {
    return SolisBouncyTap(
      pressedScale: 0.96,
      onTap: onTap,
      child: AnimatedContainer(
        duration: const Duration(milliseconds: 160),
        padding: EdgeInsets.symmetric(horizontal: compact ? 12 : 9, vertical: 10),
        decoration: BoxDecoration(
          color: selected ? SolisColors.selectionSurface : SolisColors.surfaceElevated,
          borderRadius: BorderRadius.circular(13),
          border: Border.all(
            color: selected ? SolisColors.vermilion : SolisColors.borderStrong,
            width: selected ? 1.3 : 1.0,
          ),
        ),
        child: Row(
          mainAxisAlignment: MainAxisAlignment.center,
          mainAxisSize: compact ? MainAxisSize.min : MainAxisSize.max,
          children: [
            Icon(
              icon,
              size: 16,
              color: selected ? SolisColors.vermilionBright : SolisColors.vermilion,
            ),
            const SizedBox(width: 5),
            Flexible(
              child: Text(
                label,
                maxLines: 1,
                overflow: TextOverflow.ellipsis,
                style: TextStyle(
                  color: selected ? Colors.white : SolisColors.inkPrimary,
                  fontSize: 12,
                  fontWeight: FontWeight.w700,
                ),
              ),
            ),
          ],
        ),
      ),
    );
  }
}

class _QuickTogglePill extends StatelessWidget {
  const _QuickTogglePill({
    required this.icon,
    required this.label,
    required this.active,
    required this.onTap,
    this.emerald = false,
  });

  final IconData icon;
  final String label;
  final bool active;
  final bool emerald;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    final bg = emerald
        ? SolisColors.shieldEmeraldSoft
        : active
            ? SolisColors.selectionSurface
            : SolisColors.surfaceElevated;
    final border = emerald
        ? const Color(0x8828C780)
        : active
            ? SolisColors.vermilion
            : SolisColors.borderStrong;
    final iconColor = emerald
        ? SolisColors.shieldEmerald
        : active
            ? SolisColors.vermilionBright
            : SolisColors.inkSecondary;

    return GestureDetector(
      onTap: onTap,
      child: Container(
        padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 5.5),
        decoration: BoxDecoration(
          color: bg,
          borderRadius: BorderRadius.circular(999),
          border: Border.all(color: border, width: active ? 1.2 : 1.0),
        ),
        child: Row(
          mainAxisSize: MainAxisSize.min,
          children: [
            Icon(icon, size: 13.5, color: iconColor),
            const SizedBox(width: 5),
            Text(
              label,
              style: TextStyle(
                color: active ? Colors.white : SolisColors.inkSecondary,
                fontSize: 11.2,
                fontWeight: active ? FontWeight.w700 : FontWeight.w600,
              ),
            ),
          ],
        ),
      ),
    );
  }
}

class _ColorDot extends StatelessWidget {
  const _ColorDot({required this.color, required this.selected, required this.onTap});

  final Color color;
  final bool selected;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    return GestureDetector(
      onTap: onTap,
      child: AnimatedContainer(
        duration: const Duration(milliseconds: 140),
        width: 30,
        height: 30,
        padding: const EdgeInsets.all(2.8),
        decoration: BoxDecoration(
          shape: BoxShape.circle,
          border: Border.all(
            color: selected ? Colors.white : const Color(0x38FFFFFF),
            width: selected ? 2.2 : 1,
          ),
        ),
        child: DecoratedBox(
          decoration: BoxDecoration(shape: BoxShape.circle, color: color),
        ),
      ),
    );
  }
}

class _CustomColorWheelDot extends StatelessWidget {
  const _CustomColorWheelDot({
    required this.activeColor,
    required this.selected,
    required this.onTap,
  });

  final Color activeColor;
  final bool selected;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    return GestureDetector(
      onTap: onTap,
      child: AnimatedContainer(
        duration: const Duration(milliseconds: 140),
        width: 30,
        height: 30,
        padding: const EdgeInsets.all(2.8),
        decoration: BoxDecoration(
          shape: BoxShape.circle,
          border: Border.all(
            color: selected ? Colors.white : SolisColors.vermilion,
            width: selected ? 2.2 : 1.2,
          ),
        ),
        child: DecoratedBox(
          decoration: BoxDecoration(
            shape: BoxShape.circle,
            color: selected ? activeColor : null,
            gradient: selected
                ? null
                : const SweepGradient(
                    colors: [
                      Color(0xFFFF3B30),
                      Color(0xFFFFCC00),
                      Color(0xFF34C759),
                      Color(0xFF32ADE6),
                      Color(0xFF5856D6),
                      Color(0xFFFF2D55),
                      Color(0xFFFF3B30),
                    ],
                  ),
          ),
          child: const Center(
            child: Icon(Icons.colorize_rounded, size: 13.5, color: Colors.white),
          ),
        ),
      ),
    );
  }
}

class _HsvGradientSlider extends StatelessWidget {
  const _HsvGradientSlider({
    required this.label,
    required this.valueText,
    required this.value,
    required this.min,
    required this.max,
    required this.gradientColors,
    required this.onChanged,
  });

  final String label;
  final String valueText;
  final double value;
  final double min;
  final double max;
  final List<Color> gradientColors;
  final ValueChanged<double> onChanged;

  @override
  Widget build(BuildContext context) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Row(
          children: [
            Text(label, style: const TextStyle(color: SolisColors.inkSecondary, fontSize: 12)),
            const Spacer(),
            Text(valueText, style: SolisTheme.mono(size: 11.5, color: Colors.white)),
          ],
        ),
        const SizedBox(height: 6),
        Stack(
          alignment: Alignment.center,
          children: [
            Container(
              height: 12,
              margin: const EdgeInsets.symmetric(horizontal: 10),
              decoration: BoxDecoration(
                borderRadius: BorderRadius.circular(999),
                gradient: LinearGradient(colors: gradientColors),
                border: Border.all(color: const Color(0x38FFFFFF), width: 0.8),
              ),
            ),
            SliderTheme(
              data: SliderTheme.of(context).copyWith(
                trackHeight: 12,
                activeTrackColor: Colors.transparent,
                inactiveTrackColor: Colors.transparent,
                thumbColor: Colors.white,
                overlayShape: const RoundSliderOverlayShape(overlayRadius: 15),
                thumbShape: const RoundSliderThumbShape(enabledThumbRadius: 9, elevation: 3),
              ),
              child: Slider(
                value: value.clamp(min, max),
                min: min,
                max: max,
                onChanged: onChanged,
              ),
            ),
          ],
        ),
      ],
    );
  }
}
