import 'package:flutter_test/flutter_test.dart';
import 'package:solis_gts/domain/models/health_models.dart';
import 'package:solis_gts/ui/features/health/gps_workout_view.dart';

void main() {
  test('WeightSampleRecord computes BMI accurately', () {
    const sample = WeightSampleRecord(id: 1, timestampMs: 1700000000000, weightKg: 72.0);
    expect(sample.computeBmi(180), closeTo(22.22, 0.01));
  });

  test('GpsWorkoutRecord exports valid GPX 1.1 XML and formats pace/duration', () {
    const workout = GpsWorkoutRecord(
      id: 'gps_1',
      sportId: 1,
      title: 'Sahil & Park Koşusu',
      startedAtMs: 1700000000000,
      durationSec: 1845,
      distanceMeters: 5230,
      avgSpeedKmh: 10.2,
      maxSpeedKmh: 13.4,
      avgPaceSec: 353,
      elevationGainM: 42.5,
      calories: 380,
      avgHr: 148,
      maxHr: 172,
      points: [
        GpsTrackPointRecord(
          lat: 41.0082,
          lng: 28.9784,
          altitudeM: 25.0,
          speedMps: 2.8,
          accuracyM: 4.0,
          timestampMs: 1700000000000,
          cumDistanceM: 0,
        ),
        GpsTrackPointRecord(
          lat: 41.0120,
          lng: 28.9810,
          altitudeM: 31.2,
          speedMps: 2.9,
          accuracyM: 4.5,
          timestampMs: 1700000180000,
          cumDistanceM: 480,
        ),
      ],
      splits: [
        GpsKmSplitRecord(kmIndex: 1, durationSec: 350, paceSecPerKm: 350, elevationGainM: 8.0, avgHr: 145),
      ],
    );
    final gpx = workout.toGpxXml();
    expect(gpx, contains('<gpx version="1.1"'));
    expect(gpx, contains('Sahil &amp; Park Koşusu'));
    expect(gpx, contains('lat="41.008200" lon="28.978400"'));
    expect(formatGpsDuration(1845), '30:45');
    expect(formatGpsDuration(3661), '01:01:01');
    expect(formatGpsPace(353), '5\'53"');
  });
}
