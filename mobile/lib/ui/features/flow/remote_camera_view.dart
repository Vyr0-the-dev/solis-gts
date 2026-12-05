import 'dart:async';
import 'dart:io';

import 'package:camera/camera.dart';
import 'package:flutter/material.dart';
import 'package:path/path.dart' as p;
import 'package:path_provider/path_provider.dart';
import 'package:permission_handler/permission_handler.dart';

import '../../../data/repositories/watch_repository.dart';
import '../../core/solis_motion.dart';
import '../../core/solis_theme.dart';

/// Live CameraX Remote Shutter screen (`C4 01` open -> `C4 02` / `D1 03` watch shake/tap capture -> `C4 03` close).
class RemoteCameraView extends StatefulWidget {
  const RemoteCameraView({super.key, required this.controller});

  final SolisWatchController controller;

  @override
  State<RemoteCameraView> createState() => _RemoteCameraViewState();
}

class _RemoteCameraViewState extends State<RemoteCameraView> {
  List<CameraDescription> _cameras = const [];
  CameraController? _camController;
  StreamSubscription<String>? _shutterSub;
  int _camIndex = 0;
  bool _capturing = false;
  bool _flashVisible = false;
  int _shotCount = 0;
  String? _lastShotPath;
  String? _error;

  @override
  void initState() {
    super.initState();
    _initCamera();
    widget.controller.setWatchCameraMode(true);
    _shutterSub = widget.controller.cameraShutterStream.listen((_) {
      _capturePhoto();
    });
  }

  @override
  void dispose() {
    _shutterSub?.cancel();
    widget.controller.setWatchCameraMode(false);
    _camController?.dispose();
    super.dispose();
  }

  Future<void> _initCamera() async {
    final perm = await Permission.camera.request();
    if (!perm.isGranted) {
      if (mounted) {
        setState(() => _error = widget.controller.s.isTr
            ? 'Kamera izni gerekli.'
            : 'Camera permission is required.');
      }
      return;
    }
    try {
      _cameras = await availableCameras();
      if (_cameras.isEmpty) {
        if (mounted) setState(() => _error = 'No cameras detected');
        return;
      }
      await _startCameraAt(_camIndex);
    } catch (e) {
      if (mounted) setState(() => _error = e.toString());
    }
  }

  Future<void> _startCameraAt(int index) async {
    final old = _camController;
    _camController = null;
    await old?.dispose();

    final ctrl = CameraController(
      _cameras[index % _cameras.length],
      ResolutionPreset.high,
      enableAudio: false,
    );
    await ctrl.initialize();
    if (!mounted) {
      await ctrl.dispose();
      return;
    }
    setState(() => _camController = ctrl);
  }

  Future<void> _capturePhoto() async {
    final cam = _camController;
    if (cam == null || !cam.value.isInitialized || _capturing) return;
    setState(() {
      _capturing = true;
      _flashVisible = true;
    });
    Future<void>.delayed(const Duration(milliseconds: 140), () {
      if (mounted) setState(() => _flashVisible = false);
    });
    try {
      final shot = await cam.takePicture();
      final dir = await getExternalStorageDirectory() ?? await getApplicationDocumentsDirectory();
      final outDir = Directory(p.join(dir.path, 'SOLIS_Photos'));
      if (!outDir.existsSync()) outDir.createSync(recursive: true);
      final dstPath = p.join(outDir.path, 'SOLIS_${DateTime.now().millisecondsSinceEpoch}.jpg');
      await File(shot.path).copy(dstPath);
      await widget.controller.saveCameraPhotoToGallery(dstPath);
      if (mounted) {
        setState(() {
          _shotCount++;
          _lastShotPath = dstPath;
        });
      }
    } catch (e) {
      if (mounted) setState(() => _error = e.toString());
    } finally {
      if (mounted) setState(() => _capturing = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final isTr = widget.controller.s.isTr;
    final cam = _camController;

    return Scaffold(
      backgroundColor: Colors.black,
      appBar: AppBar(
        backgroundColor: Colors.black,
        title: Text(isTr ? 'Uzaktan Kamera (C4)' : 'Remote Camera (C4)'),
        actions: [
          if (_cameras.length > 1)
            IconButton(
              onPressed: () {
                _camIndex = (_camIndex + 1) % _cameras.length;
                _startCameraAt(_camIndex);
              },
              icon: const Icon(Icons.cameraswitch_rounded),
            ),
        ],
      ),
      body: Stack(
        fit: StackFit.expand,
        children: [
          if (_error != null)
            Center(
              child: Text(_error!, style: const TextStyle(color: SolisColors.vermilion)),
            )
          else if (cam == null || !cam.value.isInitialized)
            const Center(child: SolisLoadingIndicator(radius: 14))
          else
            Center(child: CameraPreview(cam)),

          if (_flashVisible)
            Container(color: const Color(0xBBFFFFFF)),

          Positioned(
            top: 12,
            left: 16,
            right: 16,
            child: Center(
              child: Container(
                padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 7),
                decoration: BoxDecoration(
                  color: const Color(0xCC121418),
                  borderRadius: BorderRadius.circular(999),
                  border: Border.all(color: SolisColors.glassBorder),
                ),
                child: Text(
                  isTr
                      ? 'Saat deklanşörü açık · Çekmek için bileğini salla ($_shotCount çekim)'
                      : 'Watch shutter active · Shake wrist to snap ($_shotCount shots)',
                  style: const TextStyle(
                    color: SolisColors.inkPrimary,
                    fontSize: 12,
                    fontWeight: FontWeight.w600,
                  ),
                ),
              ),
            ),
          ),

          Positioned(
            bottom: 28,
            left: 24,
            right: 24,
            child: SafeArea(
              top: false,
              child: Row(
                mainAxisAlignment: MainAxisAlignment.spaceBetween,
                children: [
                  SizedBox(
                    width: 56,
                    height: 56,
                    child: _lastShotPath != null
                        ? ClipRRect(
                            borderRadius: BorderRadius.circular(14),
                            child: Image.file(File(_lastShotPath!), fit: BoxFit.cover),
                          )
                        : const SizedBox.shrink(),
                  ),
                  GestureDetector(
                    onTap: _capturePhoto,
                    child: Container(
                      width: 74,
                      height: 74,
                      padding: const EdgeInsets.all(5),
                      decoration: BoxDecoration(
                        shape: BoxShape.circle,
                        border: Border.all(color: Colors.white, width: 3),
                      ),
                      child: const DecoratedBox(
                        decoration: BoxDecoration(
                          shape: BoxShape.circle,
                          color: SolisColors.vermilion,
                        ),
                      ),
                    ),
                  ),
                  const SizedBox(width: 56),
                ],
              ),
            ),
          ),
        ],
      ),
    );
  }
}
