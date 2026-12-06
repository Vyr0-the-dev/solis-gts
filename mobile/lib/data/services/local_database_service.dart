import 'dart:convert';

import 'package:path/path.dart' as p;
import 'package:sqflite/sqflite.dart';

import '../../domain/models/health_models.dart';
import '../../domain/models/watch_telemetry.dart';
import '../../domain/models/watchface_item.dart';

/// Offline-first local SQLite storage for real `A2` battery curves, upload logs,
/// user-created Depth Studio watchfaces, and Phase 4 biometric & workout history.
class LocalDatabaseService {
  Database? _db;

  Future<Database> _open() async {
    if (_db != null) return _db!;
    final dbDir = await getDatabasesPath();
    final dbPath = p.join(dbDir, 'solis_gts.db');
    _db = await openDatabase(
      dbPath,
      version: 5,
      onCreate: (db, version) async {
        await db.execute('''
          CREATE TABLE battery_samples (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp_ms INTEGER NOT NULL,
            battery_a2 INTEGER NOT NULL,
            battery_gatt_2a19 INTEGER,
            mac TEXT
          )
        ''');
        await db.execute('''
          CREATE INDEX idx_battery_ts ON battery_samples(timestamp_ms DESC)
        ''');
        await db.execute('''
          CREATE TABLE upload_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp_ms INTEGER NOT NULL,
            dial_name TEXT NOT NULL,
            sn_no INTEGER NOT NULL,
            size_bytes INTEGER NOT NULL,
            duration_sec REAL NOT NULL,
            speed_kibs REAL NOT NULL,
            verified_sn_no INTEGER,
            success INTEGER NOT NULL
          )
        ''');
        await _createStudioTable(db);
        await _createHealthTables(db);
        await _createV4HealthTables(db);
        await _createV5Tables(db);
      },
      onUpgrade: (db, oldVersion, newVersion) async {
        if (oldVersion < 2) {
          await _createStudioTable(db);
        }
        if (oldVersion < 3) {
          await _createHealthTables(db);
        }
        if (oldVersion < 4) {
          await _createV4HealthTables(db);
        }
        if (oldVersion < 5) {
          await _createV5Tables(db);
        }
      },
    );
    return _db!;
  }

  Future<void> _createHealthTables(Database db) async {
    await db.execute('''
      CREATE TABLE IF NOT EXISTS steps_hourly (
        date_key TEXT NOT NULL,
        hour INTEGER NOT NULL,
        steps INTEGER NOT NULL,
        calories REAL NOT NULL,
        distance_km REAL NOT NULL,
        PRIMARY KEY (date_key, hour)
      )
    ''');
    await db.execute('''
      CREATE TABLE IF NOT EXISTS hr_samples (
        date_key TEXT NOT NULL,
        minute_of_day INTEGER NOT NULL,
        bpm INTEGER NOT NULL,
        PRIMARY KEY (date_key, minute_of_day)
      )
    ''');
    await db.execute('''
      CREATE TABLE IF NOT EXISTS sleep_nights (
        date_key TEXT PRIMARY KEY,
        total_min INTEGER NOT NULL,
        deep_min INTEGER NOT NULL,
        light_min INTEGER NOT NULL,
        rem_min INTEGER NOT NULL,
        awake_min INTEGER NOT NULL,
        awake_count INTEGER NOT NULL,
        segments_json TEXT NOT NULL
      )
    ''');
    await db.execute('''
      CREATE TABLE IF NOT EXISTS spo2_samples (
        date_key TEXT NOT NULL,
        minute_of_day INTEGER NOT NULL,
        spo2 INTEGER NOT NULL,
        PRIMARY KEY (date_key, minute_of_day)
      )
    ''');
    await db.execute('''
      CREATE TABLE IF NOT EXISTS stress_samples (
        date_key TEXT NOT NULL,
        minute_of_day INTEGER NOT NULL,
        mood INTEGER NOT NULL,
        stress INTEGER NOT NULL,
        fatigue INTEGER NOT NULL,
        PRIMARY KEY (date_key, minute_of_day)
      )
    ''');
    await db.execute('''
      CREATE TABLE IF NOT EXISTS workouts (
        id TEXT PRIMARY KEY,
        sport_id INTEGER NOT NULL,
        start_ms INTEGER NOT NULL,
        duration_sec INTEGER NOT NULL,
        steps INTEGER NOT NULL,
        calories INTEGER NOT NULL,
        distance_km REAL NOT NULL,
        avg_hr INTEGER NOT NULL,
        max_hr INTEGER NOT NULL,
        min_hr INTEGER NOT NULL,
        pace_sec INTEGER NOT NULL,
        hr_interval_sec INTEGER NOT NULL,
        hr_samples_json TEXT NOT NULL
      )
    ''');
    await db.execute('''
      CREATE INDEX IF NOT EXISTS idx_workouts_start ON workouts(start_ms DESC)
    ''');
  }

  Future<void> _createV4HealthTables(Database db) async {
    await db.execute('''
      CREATE TABLE IF NOT EXISTS bp_samples (
        date_key TEXT NOT NULL,
        minute_of_day INTEGER NOT NULL,
        systolic INTEGER NOT NULL,
        diastolic INTEGER NOT NULL,
        PRIMARY KEY (date_key, minute_of_day)
      )
    ''');
    await db.execute('''
      CREATE TABLE IF NOT EXISTS breathe_samples (
        date_key TEXT NOT NULL,
        minute_of_day INTEGER NOT NULL,
        breaths_per_min INTEGER NOT NULL,
        PRIMARY KEY (date_key, minute_of_day)
      )
    ''');
  }

  Future<void> _createV5Tables(Database db) async {
    await db.execute('''
      CREATE TABLE IF NOT EXISTS standing_samples (
        date_key TEXT NOT NULL,
        start_minute INTEGER NOT NULL,
        duration_min INTEGER NOT NULL,
        PRIMARY KEY (date_key, start_minute)
      )
    ''');
    await db.execute('''
      CREATE TABLE IF NOT EXISTS weight_samples (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        timestamp_ms INTEGER NOT NULL,
        weight_kg REAL NOT NULL,
        note TEXT NOT NULL DEFAULT ''
      )
    ''');
    await db.execute('''
      CREATE INDEX IF NOT EXISTS idx_weight_ts ON weight_samples(timestamp_ms DESC)
    ''');
    await db.execute('''
      CREATE TABLE IF NOT EXISTS gps_workouts (
        id TEXT PRIMARY KEY,
        sport_id INTEGER NOT NULL,
        title TEXT NOT NULL,
        started_at_ms INTEGER NOT NULL,
        duration_sec INTEGER NOT NULL,
        distance_m REAL NOT NULL,
        avg_speed_kmh REAL NOT NULL,
        max_speed_kmh REAL NOT NULL,
        avg_pace_sec INTEGER NOT NULL,
        elev_gain_m REAL NOT NULL,
        calories INTEGER NOT NULL,
        avg_hr INTEGER NOT NULL,
        max_hr INTEGER NOT NULL,
        points_json TEXT NOT NULL,
        splits_json TEXT NOT NULL
      )
    ''');
    await db.execute('''
      CREATE INDEX IF NOT EXISTS idx_gps_workouts_start ON gps_workouts(started_at_ms DESC)
    ''');
  }

  Future<void> _createStudioTable(Database db) async {
    await db.execute('''
      CREATE TABLE IF NOT EXISTS studio_watchfaces (
        id TEXT PRIMARY KEY,
        sn_no INTEGER NOT NULL,
        sn_no_hex TEXT NOT NULL,
        name TEXT NOT NULL,
        size_bytes INTEGER NOT NULL,
        original_size_bytes INTEGER,
        bin_path TEXT NOT NULL,
        preview_path TEXT,
        created_ms INTEGER NOT NULL
      )
    ''');
  }

  Future<void> insertBatterySample(BatterySample sample) async {
    final db = await _open();
    await db.insert('battery_samples', {
      'timestamp_ms': sample.timestamp.millisecondsSinceEpoch,
      'battery_a2': sample.batteryA2,
      'battery_gatt_2a19': sample.batteryGatt2A19,
      'mac': sample.mac,
    });
  }

  Future<List<BatterySample>> recentBatterySamples({int limit = 96}) async {
    final db = await _open();
    final rows = await db.query(
      'battery_samples',
      orderBy: 'timestamp_ms DESC',
      limit: limit,
    );
    return rows.reversed
        .map(
          (row) => BatterySample(
            timestamp: DateTime.fromMillisecondsSinceEpoch(row['timestamp_ms'] as int),
            batteryA2: row['battery_a2'] as int,
            batteryGatt2A19: row['battery_gatt_2a19'] as int?,
            mac: row['mac'] as String?,
          ),
        )
        .toList();
  }

  Future<void> insertUploadRecord(UploadHistoryRecord record) async {
    final db = await _open();
    await db.insert('upload_history', {
      'timestamp_ms': record.timestamp.millisecondsSinceEpoch,
      'dial_name': record.dialName,
      'sn_no': record.snNo,
      'size_bytes': record.sizeBytes,
      'duration_sec': record.durationSeconds,
      'speed_kibs': record.speedKiBs,
      'verified_sn_no': record.verifiedSnNo,
      'success': record.success ? 1 : 0,
    });
  }

  Future<List<UploadHistoryRecord>> recentUploads({int limit = 25}) async {
    final db = await _open();
    final rows = await db.query(
      'upload_history',
      orderBy: 'timestamp_ms DESC',
      limit: limit,
    );
    return rows
        .map(
          (row) => UploadHistoryRecord(
            timestamp: DateTime.fromMillisecondsSinceEpoch(row['timestamp_ms'] as int),
            dialName: row['dial_name'] as String,
            snNo: row['sn_no'] as int,
            sizeBytes: row['size_bytes'] as int,
            durationSeconds: (row['duration_sec'] as num).toDouble(),
            speedKiBs: (row['speed_kibs'] as num).toDouble(),
            verifiedSnNo: row['verified_sn_no'] as int?,
            success: (row['success'] as int) == 1,
          ),
        )
        .toList();
  }

  Future<void> upsertStudioWatchface(WatchfaceItem item) async {
    final db = await _open();
    await db.insert(
      'studio_watchfaces',
      {
        'id': item.id,
        'sn_no': item.snNo,
        'sn_no_hex': item.snNoHex,
        'name': item.name,
        'size_bytes': item.sizeBytes,
        'original_size_bytes': item.originalSizeBytes,
        'bin_path': item.localFilePath ?? '',
        'preview_path': item.previewFilePath,
        'created_ms': DateTime.now().millisecondsSinceEpoch,
      },
      conflictAlgorithm: ConflictAlgorithm.replace,
    );
  }

  Future<List<WatchfaceItem>> loadStudioWatchfaces() async {
    final db = await _open();
    final rows = await db.query('studio_watchfaces', orderBy: 'created_ms DESC');
    return rows
        .map(
          (row) => WatchfaceItem(
            id: row['id'] as String,
            snNo: row['sn_no'] as int,
            snNoHex: row['sn_no_hex'] as String,
            name: row['name'] as String,
            sizeBytes: row['size_bytes'] as int,
            originalSizeBytes: row['original_size_bytes'] as int?,
            compressionMode: 2,
            source: WatchfaceSource.studioCreated,
            localFilePath: row['bin_path'] as String,
            previewFilePath: row['preview_path'] as String?,
          ),
        )
        .toList();
  }

  Future<void> deleteStudioWatchface(String id) async {
    final db = await _open();
    await db.delete('studio_watchfaces', where: 'id = ?', whereArgs: [id]);
  }

  // ── Phase 4: Health Biometrics & Multi-Sports Persistence ──────────────────

  Future<void> upsertHealthBatch({
    required List<StepHourlyRecord> stepsHourly,
    required List<HrSampleRecord> hrSamples,
    required List<SleepNightRecord> sleepNights,
    required List<Spo2SampleRecord> spo2Samples,
    required List<StressSampleRecord> stressSamples,
    required List<WorkoutSessionRecord> workouts,
    List<BpSampleRecord> bpSamples = const [],
    List<BreatheSampleRecord> breatheSamples = const [],
    List<StandingSampleRecord> standingSamples = const [],
  }) async {
    final db = await _open();
    await db.transaction((txn) async {
      final batch = txn.batch();
      for (final s in stepsHourly) {
        batch.insert(
          'steps_hourly',
          {
            'date_key': s.dateKey,
            'hour': s.hour,
            'steps': s.steps,
            'calories': s.calories,
            'distance_km': s.distanceKm,
          },
          conflictAlgorithm: ConflictAlgorithm.replace,
        );
      }
      for (final h in hrSamples) {
        batch.insert(
          'hr_samples',
          {
            'date_key': h.dateKey,
            'minute_of_day': h.minuteOfDay,
            'bpm': h.bpm,
          },
          conflictAlgorithm: ConflictAlgorithm.replace,
        );
      }
      for (final n in sleepNights) {
        batch.insert(
          'sleep_nights',
          {
            'date_key': n.dateKey,
            'total_min': n.totalMin,
            'deep_min': n.deepMin,
            'light_min': n.lightMin,
            'rem_min': n.remMin,
            'awake_min': n.awakeMin,
            'awake_count': n.awakeCount,
            'segments_json': jsonEncode(n.segments.map((e) => e.toMap()).toList()),
          },
          conflictAlgorithm: ConflictAlgorithm.replace,
        );
      }
      for (final o in spo2Samples) {
        batch.insert(
          'spo2_samples',
          {
            'date_key': o.dateKey,
            'minute_of_day': o.minuteOfDay,
            'spo2': o.spo2,
          },
          conflictAlgorithm: ConflictAlgorithm.replace,
        );
      }
      for (final st in stressSamples) {
        batch.insert(
          'stress_samples',
          {
            'date_key': st.dateKey,
            'minute_of_day': st.minuteOfDay,
            'mood': st.mood,
            'stress': st.stress,
            'fatigue': st.fatigue,
          },
          conflictAlgorithm: ConflictAlgorithm.replace,
        );
      }
      for (final w in workouts) {
        batch.insert(
          'workouts',
          {
            'id': w.id,
            'sport_id': w.sportId,
            'start_ms': w.startMs,
            'duration_sec': w.durationSec,
            'steps': w.steps,
            'calories': w.calories,
            'distance_km': w.distanceKm,
            'avg_hr': w.avgHr,
            'max_hr': w.maxHr,
            'min_hr': w.minHr,
            'pace_sec': w.paceSec,
            'hr_interval_sec': w.hrIntervalSec,
            'hr_samples_json': jsonEncode(w.hrSamples),
          },
          conflictAlgorithm: ConflictAlgorithm.replace,
        );
      }
      for (final bp in bpSamples) {
        batch.insert(
          'bp_samples',
          {
            'date_key': bp.dateKey,
            'minute_of_day': bp.minuteOfDay,
            'systolic': bp.systolic,
            'diastolic': bp.diastolic,
          },
          conflictAlgorithm: ConflictAlgorithm.replace,
        );
      }
      for (final br in breatheSamples) {
        batch.insert(
          'breathe_samples',
          {
            'date_key': br.dateKey,
            'minute_of_day': br.minuteOfDay,
            'breaths_per_min': br.breathsPerMin,
          },
          conflictAlgorithm: ConflictAlgorithm.replace,
        );
      }
      for (final st in standingSamples) {
        batch.insert(
          'standing_samples',
          {
            'date_key': st.dateKey,
            'start_minute': st.startMinute,
            'duration_min': st.durationMin,
          },
          conflictAlgorithm: ConflictAlgorithm.replace,
        );
      }
      await batch.commit(noResult: true);
    });
  }

  Future<void> upsertSingleStressSample(StressSampleRecord sample) async {
    final db = await _open();
    await db.insert(
      'stress_samples',
      {
        'date_key': sample.dateKey,
        'minute_of_day': sample.minuteOfDay,
        'mood': sample.mood,
        'stress': sample.stress,
        'fatigue': sample.fatigue,
      },
      conflictAlgorithm: ConflictAlgorithm.replace,
    );
  }

  Future<void> upsertSingleBpSample(BpSampleRecord sample) async {
    final db = await _open();
    await db.insert(
      'bp_samples',
      {
        'date_key': sample.dateKey,
        'minute_of_day': sample.minuteOfDay,
        'systolic': sample.systolic,
        'diastolic': sample.diastolic,
      },
      conflictAlgorithm: ConflictAlgorithm.replace,
    );
  }

  Future<void> upsertSingleBreatheSample(BreatheSampleRecord sample) async {
    final db = await _open();
    await db.insert(
      'breathe_samples',
      {
        'date_key': sample.dateKey,
        'minute_of_day': sample.minuteOfDay,
        'breaths_per_min': sample.breathsPerMin,
      },
      conflictAlgorithm: ConflictAlgorithm.replace,
    );
  }

  Future<void> upsertSingleHrSample(HrSampleRecord sample) async {
    final db = await _open();
    await db.insert(
      'hr_samples',
      {
        'date_key': sample.dateKey,
        'minute_of_day': sample.minuteOfDay,
        'bpm': sample.bpm,
      },
      conflictAlgorithm: ConflictAlgorithm.replace,
    );
  }

  Future<void> upsertSingleSpo2Sample(Spo2SampleRecord sample) async {
    final db = await _open();
    await db.insert(
      'spo2_samples',
      {
        'date_key': sample.dateKey,
        'minute_of_day': sample.minuteOfDay,
        'spo2': sample.spo2,
      },
      conflictAlgorithm: ConflictAlgorithm.replace,
    );
  }

  Future<List<StepHourlyRecord>> loadStepsHourly({int limitDays = 14}) async {
    final db = await _open();
    final rows = await db.query(
      'steps_hourly',
      orderBy: 'date_key DESC, hour ASC',
      limit: limitDays * 24,
    );
    return rows.map((r) => StepHourlyRecord.fromMap(r)).toList();
  }

  Future<List<HrSampleRecord>> loadHrSamples({int limit = 600}) async {
    final db = await _open();
    final rows = await db.query(
      'hr_samples',
      orderBy: 'date_key DESC, minute_of_day DESC',
      limit: limit,
    );
    return rows.reversed.map((r) => HrSampleRecord.fromMap(r)).toList();
  }

  Future<List<SleepNightRecord>> loadSleepNights({int limit = 14}) async {
    final db = await _open();
    final rows = await db.query(
      'sleep_nights',
      orderBy: 'date_key DESC',
      limit: limit,
    );
    return rows.map((r) => SleepNightRecord.fromDbRow(r)).toList();
  }

  Future<List<Spo2SampleRecord>> loadSpo2Samples({int limit = 200}) async {
    final db = await _open();
    final rows = await db.query(
      'spo2_samples',
      orderBy: 'date_key DESC, minute_of_day DESC',
      limit: limit,
    );
    return rows.reversed.map((r) => Spo2SampleRecord.fromMap(r)).toList();
  }

  Future<List<StressSampleRecord>> loadStressSamples({int limit = 200}) async {
    final db = await _open();
    final rows = await db.query(
      'stress_samples',
      orderBy: 'date_key DESC, minute_of_day DESC',
      limit: limit,
    );
    return rows.reversed.map((r) => StressSampleRecord.fromMap(r)).toList();
  }

  Future<List<WorkoutSessionRecord>> loadWorkouts({int limit = 50}) async {
    final db = await _open();
    final rows = await db.query(
      'workouts',
      orderBy: 'start_ms DESC',
      limit: limit,
    );
    return rows.map((r) => WorkoutSessionRecord.fromDbRow(r)).toList();
  }

  Future<List<BpSampleRecord>> loadBpSamples({int limit = 200}) async {
    final db = await _open();
    final rows = await db.query(
      'bp_samples',
      orderBy: 'date_key DESC, minute_of_day DESC',
      limit: limit,
    );
    return rows.reversed.map((r) => BpSampleRecord.fromMap(r)).toList();
  }

  Future<List<BreatheSampleRecord>> loadBreatheSamples({int limit = 400}) async {
    final db = await _open();
    final rows = await db.query(
      'breathe_samples',
      orderBy: 'date_key DESC, minute_of_day DESC',
      limit: limit,
    );
    return rows.reversed.map((r) => BreatheSampleRecord.fromMap(r)).toList();
  }

  Future<List<StandingSampleRecord>> loadStandingSamples({int limit = 400}) async {
    final db = await _open();
    final rows = await db.query(
      'standing_samples',
      orderBy: 'date_key DESC, start_minute DESC',
      limit: limit,
    );
    return rows.reversed.map((r) => StandingSampleRecord.fromMap(r)).toList();
  }

  Future<int> insertWeightSample({
    required double weightKg,
    int? timestampMs,
    String note = '',
  }) async {
    final db = await _open();
    return db.insert('weight_samples', {
      'timestamp_ms': timestampMs ?? DateTime.now().millisecondsSinceEpoch,
      'weight_kg': weightKg,
      'note': note,
    });
  }

  Future<void> deleteWeightSample(int id) async {
    final db = await _open();
    await db.delete('weight_samples', where: 'id = ?', whereArgs: [id]);
  }

  Future<List<WeightSampleRecord>> loadWeightSamples({int limit = 120}) async {
    final db = await _open();
    final rows = await db.query(
      'weight_samples',
      orderBy: 'timestamp_ms DESC',
      limit: limit,
    );
    return rows.map(WeightSampleRecord.fromDbRow).toList();
  }

  Future<void> upsertGpsWorkout(GpsWorkoutRecord workout) async {
    final db = await _open();
    await db.insert(
      'gps_workouts',
      {
        'id': workout.id,
        'sport_id': workout.sportId,
        'title': workout.title,
        'started_at_ms': workout.startedAtMs,
        'duration_sec': workout.durationSec,
        'distance_m': workout.distanceMeters,
        'avg_speed_kmh': workout.avgSpeedKmh,
        'max_speed_kmh': workout.maxSpeedKmh,
        'avg_pace_sec': workout.avgPaceSec,
        'elev_gain_m': workout.elevationGainM,
        'calories': workout.calories,
        'avg_hr': workout.avgHr,
        'max_hr': workout.maxHr,
        'points_json': jsonEncode(workout.points.map((p) => p.toMap()).toList()),
        'splits_json': jsonEncode(workout.splits.map((s) => s.toMap()).toList()),
      },
      conflictAlgorithm: ConflictAlgorithm.replace,
    );
  }

  Future<void> deleteGpsWorkout(String id) async {
    final db = await _open();
    await db.delete('gps_workouts', where: 'id = ?', whereArgs: [id]);
  }

  Future<List<GpsWorkoutRecord>> loadGpsWorkouts({int limit = 60}) async {
    final db = await _open();
    final rows = await db.query(
      'gps_workouts',
      orderBy: 'started_at_ms DESC',
      limit: limit,
    );
    return rows.map(GpsWorkoutRecord.fromDbRow).toList();
  }
}
