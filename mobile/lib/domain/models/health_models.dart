import 'dart:convert';

class StepHourlyRecord {
  const StepHourlyRecord({
    required this.dateKey,
    required this.hour,
    required this.steps,
    required this.calories,
    required this.distanceKm,
  });

  final String dateKey; // YYYYMMDD
  final int hour; // 0..23
  final int steps;
  final double calories;
  final double distanceKm;

  factory StepHourlyRecord.fromMap(Map<String, dynamic> map) => StepHourlyRecord(
        dateKey: map['dateKey'] as String? ?? map['date_key'] as String? ?? '',
        hour: (map['hour'] as num?)?.toInt() ?? 0,
        steps: (map['steps'] as num?)?.toInt() ?? 0,
        calories: (map['calories'] as num?)?.toDouble() ?? 0.0,
        distanceKm: (map['distanceKm'] as num? ?? map['distance_km'] as num?)?.toDouble() ?? 0.0,
      );

  Map<String, dynamic> toNativeMap() => {
        'dateKey': dateKey,
        'hour': hour,
        'steps': steps,
        'calories': calories,
        'distanceKm': distanceKm,
      };
}

class HrSampleRecord {
  const HrSampleRecord({
    required this.dateKey,
    required this.minuteOfDay,
    required this.bpm,
  });

  final String dateKey;
  final int minuteOfDay; // 0..1439
  final int bpm;

  factory HrSampleRecord.fromMap(Map<String, dynamic> map) => HrSampleRecord(
        dateKey: map['dateKey'] as String? ?? map['date_key'] as String? ?? '',
        minuteOfDay: (map['minuteOfDay'] as num? ?? map['minute_of_day'] as num?)?.toInt() ?? 0,
        bpm: (map['bpm'] as num?)?.toInt() ?? 0,
      );

  Map<String, dynamic> toNativeMap() => {
        'dateKey': dateKey,
        'minuteOfDay': minuteOfDay,
        'bpm': bpm,
      };
}

class SleepSegment {
  const SleepSegment({
    required this.startMin,
    required this.endMin,
    required this.durationMin,
    required this.stage,
  });

  final int startMin; // 0..1439
  final int endMin; // 0..1439
  final int durationMin;
  final int stage; // 0=Deep, 1=Light, 2=Awake, 3=REM

  factory SleepSegment.fromMap(Map<String, dynamic> map) => SleepSegment(
        startMin: (map['startMin'] as num?)?.toInt() ?? 0,
        endMin: (map['endMin'] as num?)?.toInt() ?? 0,
        durationMin: (map['durationMin'] as num?)?.toInt() ?? 0,
        stage: (map['stage'] as num?)?.toInt() ?? 1,
      );

  Map<String, dynamic> toMap() => {
        'startMin': startMin,
        'endMin': endMin,
        'durationMin': durationMin,
        'stage': stage,
      };
}

class SleepNightRecord {
  const SleepNightRecord({
    required this.dateKey,
    required this.totalMin,
    required this.deepMin,
    required this.lightMin,
    required this.remMin,
    required this.awakeMin,
    required this.awakeCount,
    required this.segments,
  });

  final String dateKey;
  final int totalMin; // Deep + Light + REM (excluding awake)
  final int deepMin;
  final int lightMin;
  final int remMin;
  final int awakeMin;
  final int awakeCount;
  final List<SleepSegment> segments;

  /// Evidence-based sleep quality score (0..100) from real duration, Deep %, REM %, and wakeups.
  int get sleepScore {
    if (totalMin <= 0) return 0;
    final durScore = ((totalMin / 450.0).clamp(0.0, 1.0) * 50.0);
    final deepRatio = deepMin / totalMin;
    final remRatio = remMin / totalMin;
    final deepScore = ((deepRatio / 0.22).clamp(0.0, 1.0) * 22.0);
    final remScore = ((remRatio / 0.20).clamp(0.0, 1.0) * 18.0);
    final continuity = (10.0 - awakeCount * 2.0 - (awakeMin / 20.0)).clamp(0.0, 10.0);
    return (durScore + deepScore + remScore + continuity).round().clamp(1, 100);
  }

  String get bedtimeLabel {
    if (segments.isEmpty) return '--:--';
    return formatMinuteOfDay(segments.first.startMin);
  }

  String get wakeTimeLabel {
    if (segments.isEmpty) return '--:--';
    return formatMinuteOfDay(segments.last.endMin);
  }

  static String formatMinuteOfDay(int min) {
    final m = ((min % 1440) + 1440) % 1440;
    final h = (m ~/ 60).toString().padLeft(2, '0');
    final mm = (m % 60).toString().padLeft(2, '0');
    return '$h:$mm';
  }

  factory SleepNightRecord.fromNativeMap(Map<String, dynamic> map) {
    final rawSegs = (map['segments'] as List?) ?? const [];
    return SleepNightRecord(
      dateKey: map['dateKey'] as String? ?? '',
      totalMin: (map['totalMin'] as num?)?.toInt() ?? 0,
      deepMin: (map['deepMin'] as num?)?.toInt() ?? 0,
      lightMin: (map['lightMin'] as num?)?.toInt() ?? 0,
      remMin: (map['remMin'] as num?)?.toInt() ?? 0,
      awakeMin: (map['awakeMin'] as num?)?.toInt() ?? 0,
      awakeCount: (map['awakeCount'] as num?)?.toInt() ?? 0,
      segments: rawSegs
          .whereType<Map>()
          .map((e) => SleepSegment.fromMap(Map<String, dynamic>.from(e)))
          .toList(),
    );
  }

  factory SleepNightRecord.fromDbRow(Map<String, Object?> row) {
    final rawJson = row['segments_json'] as String? ?? '[]';
    final decoded = (jsonDecode(rawJson) as List?) ?? const [];
    return SleepNightRecord(
      dateKey: row['date_key'] as String? ?? '',
      totalMin: (row['total_min'] as num?)?.toInt() ?? 0,
      deepMin: (row['deep_min'] as num?)?.toInt() ?? 0,
      lightMin: (row['light_min'] as num?)?.toInt() ?? 0,
      remMin: (row['rem_min'] as num?)?.toInt() ?? 0,
      awakeMin: (row['awake_min'] as num?)?.toInt() ?? 0,
      awakeCount: (row['awake_count'] as num?)?.toInt() ?? 0,
      segments: decoded
          .whereType<Map>()
          .map((e) => SleepSegment.fromMap(Map<String, dynamic>.from(e)))
          .toList(),
    );
  }

  Map<String, dynamic> toNativeMap() => {
        'dateKey': dateKey,
        'totalMin': totalMin,
        'deepMin': deepMin,
        'lightMin': lightMin,
        'remMin': remMin,
        'awakeMin': awakeMin,
        'awakeCount': awakeCount,
        'segments': segments.map((s) => s.toMap()).toList(),
      };
}

class Spo2SampleRecord {
  const Spo2SampleRecord({
    required this.dateKey,
    required this.minuteOfDay,
    required this.spo2,
  });

  final String dateKey;
  final int minuteOfDay;
  final int spo2;

  factory Spo2SampleRecord.fromMap(Map<String, dynamic> map) => Spo2SampleRecord(
        dateKey: map['dateKey'] as String? ?? map['date_key'] as String? ?? '',
        minuteOfDay: (map['minuteOfDay'] as num? ?? map['minute_of_day'] as num?)?.toInt() ?? 0,
        spo2: (map['spo2'] as num?)?.toInt() ?? 0,
      );

  Map<String, dynamic> toNativeMap() => {
        'dateKey': dateKey,
        'minuteOfDay': minuteOfDay,
        'spo2': spo2,
      };
}

class StressSampleRecord {
  const StressSampleRecord({
    required this.dateKey,
    required this.minuteOfDay,
    required this.mood,
    required this.stress,
    required this.fatigue,
  });

  final String dateKey;
  final int minuteOfDay;
  final int mood; // -1 if unavailable
  final int stress; // 0..100
  final int fatigue; // 0..100

  factory StressSampleRecord.fromMap(Map<String, dynamic> map) => StressSampleRecord(
        dateKey: map['dateKey'] as String? ?? map['date_key'] as String? ?? '',
        minuteOfDay: (map['minuteOfDay'] as num? ?? map['minute_of_day'] as num?)?.toInt() ?? 0,
        mood: (map['mood'] as num?)?.toInt() ?? -1,
        stress: (map['stress'] as num?)?.toInt() ?? -1,
        fatigue: (map['fatigue'] as num?)?.toInt() ?? -1,
      );
}

class BpSampleRecord {
  const BpSampleRecord({
    required this.dateKey,
    required this.minuteOfDay,
    required this.systolic,
    required this.diastolic,
  });

  final String dateKey;
  final int minuteOfDay;
  final int systolic;
  final int diastolic;

  factory BpSampleRecord.fromMap(Map<String, dynamic> map) => BpSampleRecord(
        dateKey: map['dateKey'] as String? ?? map['date_key'] as String? ?? '',
        minuteOfDay: (map['minuteOfDay'] as num? ?? map['minute_of_day'] as num?)?.toInt() ?? 0,
        systolic: (map['systolic'] as num?)?.toInt() ?? 0,
        diastolic: (map['diastolic'] as num?)?.toInt() ?? 0,
      );
}

class BreatheSampleRecord {
  const BreatheSampleRecord({
    required this.dateKey,
    required this.minuteOfDay,
    required this.breathsPerMin,
  });

  final String dateKey;
  final int minuteOfDay;
  final int breathsPerMin;

  factory BreatheSampleRecord.fromMap(Map<String, dynamic> map) => BreatheSampleRecord(
        dateKey: map['dateKey'] as String? ?? map['date_key'] as String? ?? '',
        minuteOfDay: (map['minuteOfDay'] as num? ?? map['minute_of_day'] as num?)?.toInt() ?? 0,
        breathsPerMin: (map['breathsPerMin'] as num? ?? map['breaths_per_min'] as num?)?.toInt() ?? 0,
      );
}

class StandingSampleRecord {
  const StandingSampleRecord({
    required this.dateKey,
    required this.startMinute,
    required this.durationMin,
  });

  final String dateKey;
  final int startMinute;
  final int durationMin;

  factory StandingSampleRecord.fromMap(Map<String, dynamic> map) => StandingSampleRecord(
        dateKey: map['dateKey'] as String? ?? map['date_key'] as String? ?? '',
        startMinute: (map['startMinute'] as num? ?? map['start_minute'] as num?)?.toInt() ?? 0,
        durationMin: (map['durationMin'] as num? ?? map['duration_min'] as num?)?.toInt() ?? 0,
      );
}

class WeightSampleRecord {
  const WeightSampleRecord({
    required this.id,
    required this.timestampMs,
    required this.weightKg,
    this.note = '',
  });

  final int id;
  final int timestampMs;
  final double weightKg;
  final String note;

  DateTime get dateTime => DateTime.fromMillisecondsSinceEpoch(timestampMs);

  double computeBmi(int heightCm) {
    final h = heightCm / 100.0;
    if (h <= 0.5) return 0;
    return weightKg / (h * h);
  }

  factory WeightSampleRecord.fromDbRow(Map<String, Object?> row) => WeightSampleRecord(
        id: (row['id'] as num?)?.toInt() ?? 0,
        timestampMs: (row['timestamp_ms'] as num?)?.toInt() ?? 0,
        weightKg: (row['weight_kg'] as num?)?.toDouble() ?? 70.0,
        note: (row['note'] as String?) ?? '',
      );
}

class GpsTrackPointRecord {
  const GpsTrackPointRecord({
    required this.lat,
    required this.lng,
    required this.altitudeM,
    required this.speedMps,
    required this.accuracyM,
    required this.timestampMs,
    required this.cumDistanceM,
  });

  final double lat;
  final double lng;
  final double altitudeM;
  final double speedMps;
  final double accuracyM;
  final int timestampMs;
  final double cumDistanceM;

  factory GpsTrackPointRecord.fromMap(Map<String, dynamic> m) => GpsTrackPointRecord(
        lat: (m['lat'] as num?)?.toDouble() ?? 0,
        lng: (m['lng'] as num?)?.toDouble() ?? 0,
        altitudeM: (m['alt'] as num?)?.toDouble() ?? 0,
        speedMps: (m['speed'] as num?)?.toDouble() ?? 0,
        accuracyM: (m['acc'] as num?)?.toDouble() ?? 0,
        timestampMs: (m['ts'] as num?)?.toInt() ?? 0,
        cumDistanceM: (m['dist'] as num?)?.toDouble() ?? 0,
      );

  Map<String, dynamic> toMap() => {
        'lat': lat,
        'lng': lng,
        'alt': altitudeM,
        'speed': speedMps,
        'acc': accuracyM,
        'ts': timestampMs,
        'dist': cumDistanceM,
      };
}

class GpsKmSplitRecord {
  const GpsKmSplitRecord({
    required this.kmIndex,
    required this.durationSec,
    required this.paceSecPerKm,
    required this.elevationGainM,
    required this.avgHr,
  });

  final int kmIndex;
  final int durationSec;
  final int paceSecPerKm;
  final double elevationGainM;
  final int avgHr;

  factory GpsKmSplitRecord.fromMap(Map<String, dynamic> m) => GpsKmSplitRecord(
        kmIndex: (m['km'] as num?)?.toInt() ?? 1,
        durationSec: (m['durationSec'] as num?)?.toInt() ?? 0,
        paceSecPerKm: (m['paceSec'] as num?)?.toInt() ?? 0,
        elevationGainM: (m['elevGainM'] as num?)?.toDouble() ?? 0,
        avgHr: (m['avgHr'] as num?)?.toInt() ?? 0,
      );

  Map<String, dynamic> toMap() => {
        'km': kmIndex,
        'durationSec': durationSec,
        'paceSec': paceSecPerKm,
        'elevGainM': elevationGainM,
        'avgHr': avgHr,
      };
}

class GpsWorkoutRecord {
  const GpsWorkoutRecord({
    required this.id,
    required this.sportId,
    required this.title,
    required this.startedAtMs,
    required this.durationSec,
    required this.distanceMeters,
    required this.avgSpeedKmh,
    required this.maxSpeedKmh,
    required this.avgPaceSec,
    required this.elevationGainM,
    required this.calories,
    required this.avgHr,
    required this.maxHr,
    required this.points,
    required this.splits,
  });

  final String id;
  final int sportId;
  final String title;
  final int startedAtMs;
  final int durationSec;
  final double distanceMeters;
  final double avgSpeedKmh;
  final double maxSpeedKmh;
  final int avgPaceSec;
  final double elevationGainM;
  final int calories;
  final int avgHr;
  final int maxHr;
  final List<GpsTrackPointRecord> points;
  final List<GpsKmSplitRecord> splits;

  double get distanceKm => distanceMeters / 1000.0;
  DateTime get startTime => DateTime.fromMillisecondsSinceEpoch(startedAtMs);

  String toGpxXml() {
    final buf = StringBuffer()
      ..writeln('<?xml version="1.0" encoding="UTF-8"?>')
      ..writeln('<gpx version="1.1" creator="SOLIS GTS" xmlns="http://www.topografix.com/GPX/1/1">')
      ..writeln('  <trk>')
      ..writeln('    <name>${title.replaceAll('&', '&amp;').replaceAll('<', '&lt;')}</name>')
      ..writeln('    <trkseg>');
    for (final pt in points) {
      final iso = DateTime.fromMillisecondsSinceEpoch(pt.timestampMs, isUtc: true).toIso8601String();
      buf.writeln(
        '      <trkpt lat="${pt.lat.toStringAsFixed(6)}" lon="${pt.lng.toStringAsFixed(6)}"><ele>${pt.altitudeM.toStringAsFixed(1)}</ele><time>$iso</time></trkpt>',
      );
    }
    buf
      ..writeln('    </trkseg>')
      ..writeln('  </trk>')
      ..writeln('</gpx>');
    return buf.toString();
  }

  factory GpsWorkoutRecord.fromDbRow(Map<String, Object?> row) {
    final rawPts = jsonDecode((row['points_json'] as String?) ?? '[]') as List;
    final rawSplits = jsonDecode((row['splits_json'] as String?) ?? '[]') as List;
    return GpsWorkoutRecord(
      id: (row['id'] as String?) ?? '',
      sportId: (row['sport_id'] as num?)?.toInt() ?? 1,
      title: (row['title'] as String?) ?? '',
      startedAtMs: (row['started_at_ms'] as num?)?.toInt() ?? 0,
      durationSec: (row['duration_sec'] as num?)?.toInt() ?? 0,
      distanceMeters: (row['distance_m'] as num?)?.toDouble() ?? 0,
      avgSpeedKmh: (row['avg_speed_kmh'] as num?)?.toDouble() ?? 0,
      maxSpeedKmh: (row['max_speed_kmh'] as num?)?.toDouble() ?? 0,
      avgPaceSec: (row['avg_pace_sec'] as num?)?.toInt() ?? 0,
      elevationGainM: (row['elev_gain_m'] as num?)?.toDouble() ?? 0,
      calories: (row['calories'] as num?)?.toInt() ?? 0,
      avgHr: (row['avg_hr'] as num?)?.toInt() ?? 0,
      maxHr: (row['max_hr'] as num?)?.toInt() ?? 0,
      points: rawPts.whereType<Map>().map((e) => GpsTrackPointRecord.fromMap(Map<String, dynamic>.from(e))).toList(),
      splits: rawSplits.whereType<Map>().map((e) => GpsKmSplitRecord.fromMap(Map<String, dynamic>.from(e))).toList(),
    );
  }
}

class HrZoneDistribution {
  const HrZoneDistribution({
    required this.z1WarmupSec,
    required this.z2FatBurnSec,
    required this.z3AerobicSec,
    required this.z4AnaerobicSec,
    required this.z5PeakSec,
  });

  final int z1WarmupSec;
  final int z2FatBurnSec;
  final int z3AerobicSec;
  final int z4AnaerobicSec;
  final int z5PeakSec;

  int get totalSec => z1WarmupSec + z2FatBurnSec + z3AerobicSec + z4AnaerobicSec + z5PeakSec;
}

class WorkoutSessionRecord {
  const WorkoutSessionRecord({
    required this.id,
    required this.sportId,
    required this.startMs,
    required this.durationSec,
    required this.steps,
    required this.calories,
    required this.distanceKm,
    required this.avgHr,
    required this.maxHr,
    required this.minHr,
    required this.paceSec,
    required this.hrIntervalSec,
    required this.hrSamples,
  });

  final String id;
  final int sportId;
  final int startMs;
  final int durationSec;
  final int steps;
  final int calories;
  final double distanceKm;
  final int avgHr;
  final int maxHr;
  final int minHr;
  final int paceSec;
  final int hrIntervalSec;
  final List<int> hrSamples;

  DateTime get startTime => DateTime.fromMillisecondsSinceEpoch(startMs);

  /// Computes real Z1–Z5 HR training zones from watch-recorded `hrSamples` (default max HR 192 BPM).
  HrZoneDistribution computeHrZones({int maxHrEstimate = 192}) {
    var z1 = 0;
    var z2 = 0;
    var z3 = 0;
    var z4 = 0;
    var z5 = 0;
    final stepSec = hrIntervalSec > 0 ? hrIntervalSec : 10;
    for (final bpm in hrSamples) {
      if (bpm <= 30) continue;
      final ratio = bpm / maxHrEstimate;
      if (ratio < 0.60) {
        z1 += stepSec;
      } else if (ratio < 0.70) {
        z2 += stepSec;
      } else if (ratio < 0.80) {
        z3 += stepSec;
      } else if (ratio < 0.90) {
        z4 += stepSec;
      } else {
        z5 += stepSec;
      }
    }
    return HrZoneDistribution(
      z1WarmupSec: z1,
      z2FatBurnSec: z2,
      z3AerobicSec: z3,
      z4AnaerobicSec: z4,
      z5PeakSec: z5,
    );
  }

  factory WorkoutSessionRecord.fromNativeMap(Map<String, dynamic> map) {
    final rawHr = (map['hrSamples'] as List?) ?? const [];
    return WorkoutSessionRecord(
      id: map['id'] as String? ?? '',
      sportId: (map['sportId'] as num?)?.toInt() ?? 0,
      startMs: (map['startMs'] as num?)?.toInt() ?? 0,
      durationSec: (map['durationSec'] as num?)?.toInt() ?? 0,
      steps: (map['steps'] as num?)?.toInt() ?? 0,
      calories: (map['calories'] as num?)?.toInt() ?? 0,
      distanceKm: (map['distanceKm'] as num?)?.toDouble() ?? 0.0,
      avgHr: (map['avgHr'] as num?)?.toInt() ?? 0,
      maxHr: (map['maxHr'] as num?)?.toInt() ?? 0,
      minHr: (map['minHr'] as num?)?.toInt() ?? 0,
      paceSec: (map['paceSec'] as num?)?.toInt() ?? 0,
      hrIntervalSec: (map['hrIntervalSec'] as num?)?.toInt() ?? 10,
      hrSamples: rawHr.whereType<num>().map((e) => e.toInt()).toList(),
    );
  }

  factory WorkoutSessionRecord.fromDbRow(Map<String, Object?> row) {
    final rawJson = row['hr_samples_json'] as String? ?? '[]';
    final decoded = (jsonDecode(rawJson) as List?) ?? const [];
    return WorkoutSessionRecord(
      id: row['id'] as String? ?? '',
      sportId: (row['sport_id'] as num?)?.toInt() ?? 0,
      startMs: (row['start_ms'] as num?)?.toInt() ?? 0,
      durationSec: (row['duration_sec'] as num?)?.toInt() ?? 0,
      steps: (row['steps'] as num?)?.toInt() ?? 0,
      calories: (row['calories'] as num?)?.toInt() ?? 0,
      distanceKm: (row['distance_km'] as num?)?.toDouble() ?? 0.0,
      avgHr: (row['avg_hr'] as num?)?.toInt() ?? 0,
      maxHr: (row['max_hr'] as num?)?.toInt() ?? 0,
      minHr: (row['min_hr'] as num?)?.toInt() ?? 0,
      paceSec: (row['pace_sec'] as num?)?.toInt() ?? 0,
      hrIntervalSec: (row['hr_interval_sec'] as num?)?.toInt() ?? 10,
      hrSamples: decoded.whereType<num>().map((e) => e.toInt()).toList(),
    );
  }

  Map<String, dynamic> toNativeMap(String sportName) => {
        'id': id,
        'sportId': sportId,
        'sportName': sportName,
        'startMs': startMs,
        'durationSec': durationSec,
        'steps': steps,
        'calories': calories,
        'distanceKm': distanceKm,
      };
}

class LiveWorkoutTelemetry {
  const LiveWorkoutTelemetry({
    required this.sportId,
    required this.hr,
    required this.calories,
    required this.paceSec,
    required this.steps,
    required this.count,
    required this.distanceKm,
  });

  final int sportId;
  final int hr;
  final int calories;
  final int paceSec;
  final int steps;
  final int count;
  final double distanceKm;

  factory LiveWorkoutTelemetry.fromMap(Map<String, dynamic> map) => LiveWorkoutTelemetry(
        sportId: (map['sportId'] as num?)?.toInt() ?? 0,
        hr: (map['hr'] as num?)?.toInt() ?? 0,
        calories: (map['calories'] as num?)?.toInt() ?? 0,
        paceSec: (map['paceSec'] as num?)?.toInt() ?? 0,
        steps: (map['steps'] as num?)?.toInt() ?? 0,
        count: (map['count'] as num?)?.toInt() ?? 0,
        distanceKm: (map['distanceKm'] as num?)?.toDouble() ?? 0.0,
      );
}

class HealthConnectStatus {
  const HealthConnectStatus({
    required this.availability,
    required this.hasPermissions,
    required this.grantedCount,
    required this.requiredCount,
  });

  final String availability; // available, update_required, unavailable
  final bool hasPermissions;
  final int grantedCount;
  final int requiredCount;

  bool get isAvailable => availability == 'available';

  factory HealthConnectStatus.fromMap(Map<String, dynamic> map) => HealthConnectStatus(
        availability: map['availability'] as String? ?? 'unavailable',
        hasPermissions: map['hasPermissions'] == true,
        grantedCount: (map['grantedCount'] as num?)?.toInt() ?? 0,
        requiredCount: (map['requiredCount'] as num?)?.toInt() ?? 7,
      );
}

class HealthMonitorPrefs {
  const HealthMonitorPrefs({
    this.hr24hEnabled = true,
    this.hrAlertsEnabled = false,
    this.hrMinBpm = 50,
    this.hrMaxBpm = 160,
    this.stepGoal = 8000,
    this.calorieGoalKcal = 350,
    this.distanceGoalMeters = 5000,
    this.autoSpo2Enabled = false,
    this.spo2IntervalMin = 30,
    this.spo2PeriodEnabled = false,
    this.spo2FromHour = 0,
    this.spo2ToHour = 21,
    this.autoStressEnabled = false,
    this.stressIntervalMin = 30,
    this.stressPeriodEnabled = false,
    this.stressFromHour = 9,
    this.stressToHour = 21,
    this.autoBreatheEnabled = false,
    this.autoHealthConnectPush = false,
    this.heightCm = 175,
    this.weightKg = 72.0,
    this.age = 25,
    this.isMale = true,
  });

  final bool hr24hEnabled;
  final bool hrAlertsEnabled;
  final int hrMinBpm;
  final int hrMaxBpm;
  final int stepGoal;
  final int calorieGoalKcal;
  final int distanceGoalMeters;
  final bool autoSpo2Enabled;
  final int spo2IntervalMin;
  final bool spo2PeriodEnabled;
  final int spo2FromHour;
  final int spo2ToHour;
  final bool autoStressEnabled;
  final int stressIntervalMin;
  final bool stressPeriodEnabled;
  final int stressFromHour;
  final int stressToHour;
  final bool autoBreatheEnabled;
  final bool autoHealthConnectPush;
  final int heightCm;
  final double weightKg;
  final int age;
  final bool isMale;

  HealthMonitorPrefs copyWith({
    bool? hr24hEnabled,
    bool? hrAlertsEnabled,
    int? hrMinBpm,
    int? hrMaxBpm,
    int? stepGoal,
    int? calorieGoalKcal,
    int? distanceGoalMeters,
    bool? autoSpo2Enabled,
    int? spo2IntervalMin,
    bool? spo2PeriodEnabled,
    int? spo2FromHour,
    int? spo2ToHour,
    bool? autoStressEnabled,
    int? stressIntervalMin,
    bool? stressPeriodEnabled,
    int? stressFromHour,
    int? stressToHour,
    bool? autoBreatheEnabled,
    bool? autoHealthConnectPush,
    int? heightCm,
    double? weightKg,
    int? age,
    bool? isMale,
  }) =>
      HealthMonitorPrefs(
        hr24hEnabled: hr24hEnabled ?? this.hr24hEnabled,
        hrAlertsEnabled: hrAlertsEnabled ?? this.hrAlertsEnabled,
        hrMinBpm: hrMinBpm ?? this.hrMinBpm,
        hrMaxBpm: hrMaxBpm ?? this.hrMaxBpm,
        stepGoal: stepGoal ?? this.stepGoal,
        calorieGoalKcal: calorieGoalKcal ?? this.calorieGoalKcal,
        distanceGoalMeters: distanceGoalMeters ?? this.distanceGoalMeters,
        autoSpo2Enabled: autoSpo2Enabled ?? this.autoSpo2Enabled,
        spo2IntervalMin: spo2IntervalMin ?? this.spo2IntervalMin,
        spo2PeriodEnabled: spo2PeriodEnabled ?? this.spo2PeriodEnabled,
        spo2FromHour: spo2FromHour ?? this.spo2FromHour,
        spo2ToHour: spo2ToHour ?? this.spo2ToHour,
        autoStressEnabled: autoStressEnabled ?? this.autoStressEnabled,
        stressIntervalMin: stressIntervalMin ?? this.stressIntervalMin,
        stressPeriodEnabled: stressPeriodEnabled ?? this.stressPeriodEnabled,
        stressFromHour: stressFromHour ?? this.stressFromHour,
        stressToHour: stressToHour ?? this.stressToHour,
        autoBreatheEnabled: autoBreatheEnabled ?? this.autoBreatheEnabled,
        autoHealthConnectPush: autoHealthConnectPush ?? this.autoHealthConnectPush,
        heightCm: heightCm ?? this.heightCm,
        weightKg: weightKg ?? this.weightKg,
        age: age ?? this.age,
        isMale: isMale ?? this.isMale,
      );

  Map<String, dynamic> toJson() => {
        'hr24hEnabled': hr24hEnabled,
        'hrAlertsEnabled': hrAlertsEnabled,
        'hrMinBpm': hrMinBpm,
        'hrMaxBpm': hrMaxBpm,
        'stepGoal': stepGoal,
        'calorieGoalKcal': calorieGoalKcal,
        'distanceGoalMeters': distanceGoalMeters,
        'autoSpo2Enabled': autoSpo2Enabled,
        'spo2IntervalMin': spo2IntervalMin,
        'spo2PeriodEnabled': spo2PeriodEnabled,
        'spo2FromHour': spo2FromHour,
        'spo2ToHour': spo2ToHour,
        'autoStressEnabled': autoStressEnabled,
        'stressIntervalMin': stressIntervalMin,
        'stressPeriodEnabled': stressPeriodEnabled,
        'stressFromHour': stressFromHour,
        'stressToHour': stressToHour,
        'autoBreatheEnabled': autoBreatheEnabled,
        'autoHealthConnectPush': autoHealthConnectPush,
        'heightCm': heightCm,
        'weightKg': weightKg,
        'age': age,
        'isMale': isMale,
      };

  factory HealthMonitorPrefs.fromJson(Map<String, dynamic> map) => HealthMonitorPrefs(
        hr24hEnabled: map['hr24hEnabled'] != false,
        hrAlertsEnabled: map['hrAlertsEnabled'] == true,
        hrMinBpm: (map['hrMinBpm'] as num?)?.toInt() ?? 50,
        hrMaxBpm: (map['hrMaxBpm'] as num?)?.toInt() ?? 160,
        stepGoal: (map['stepGoal'] as num?)?.toInt() ?? 8000,
        calorieGoalKcal: (map['calorieGoalKcal'] as num?)?.toInt() ?? 350,
        distanceGoalMeters: (map['distanceGoalMeters'] as num?)?.toInt() ?? 5000,
        autoSpo2Enabled: map['autoSpo2Enabled'] == true,
        spo2IntervalMin: (map['spo2IntervalMin'] as num?)?.toInt() ?? 30,
        spo2PeriodEnabled: map['spo2PeriodEnabled'] == true,
        spo2FromHour: (map['spo2FromHour'] as num?)?.toInt() ?? 0,
        spo2ToHour: (map['spo2ToHour'] as num?)?.toInt() ?? 21,
        autoStressEnabled: map['autoStressEnabled'] == true,
        stressIntervalMin: (map['stressIntervalMin'] as num?)?.toInt() ?? 30,
        stressPeriodEnabled: map['stressPeriodEnabled'] == true,
        stressFromHour: (map['stressFromHour'] as num?)?.toInt() ?? 9,
        stressToHour: (map['stressToHour'] as num?)?.toInt() ?? 21,
        autoBreatheEnabled: map['autoBreatheEnabled'] == true,
        autoHealthConnectPush: map['autoHealthConnectPush'] == true,
        heightCm: (map['heightCm'] as num?)?.toInt() ?? 175,
        weightKg: (map['weightKg'] as num?)?.toDouble() ?? 72.0,
        age: (map['age'] as num?)?.toInt() ?? 25,
        isMale: map['isMale'] != false,
      );
}
