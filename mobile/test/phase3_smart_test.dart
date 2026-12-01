import 'package:flutter_test/flutter_test.dart';
import 'package:solis_gts/data/services/native_smart_service.dart';
import 'package:solis_gts/data/services/open_meteo_service.dart';

void main() {
  group('OpenMeteoService WMO -> UTE CB mapping', () {
    test('Maps clear, cloudy, fog, rain, snow, storm to verified UTE weather codes', () {
      expect(OpenMeteoService.wmoToUteCode(0), equals(1)); // Sunny
      expect(OpenMeteoService.wmoToUteCode(2), equals(2)); // Partly cloudy
      expect(OpenMeteoService.wmoToUteCode(3), equals(3)); // Overcast
      expect(OpenMeteoService.wmoToUteCode(45), equals(11)); // Fog
      expect(OpenMeteoService.wmoToUteCode(61), equals(7)); // Light rain
      expect(OpenMeteoService.wmoToUteCode(65), equals(8)); // Heavy rain
      expect(OpenMeteoService.wmoToUteCode(66), equals(6)); // Sleet
      expect(OpenMeteoService.wmoToUteCode(73), equals(9)); // Snow
      expect(OpenMeteoService.wmoToUteCode(95), equals(5)); // Thunderstorm
    });

    test('SmartNotifPrefs serializes and deserializes cleanly', () {
      final prefs = SmartNotifPrefs.defaults.copyWith(
        twitter: true,
        mutedKeywords: 'reklam, otp',
        asciiFoldTurkish: false,
      );
      final restored = SmartNotifPrefs.fromMap(prefs.toMap());
      expect(restored.whatsapp, isTrue);
      expect(restored.twitter, isTrue);
      expect(restored.asciiFoldTurkish, isFalse);
      expect(restored.mutedKeywords, equals('reklam, otp'));
    });
  });
}
