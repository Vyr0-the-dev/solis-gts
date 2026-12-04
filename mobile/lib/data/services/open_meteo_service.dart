import 'dart:convert';
import 'dart:io';

import 'package:http/http.dart' as http;

class WeatherDayForecast {
  const WeatherDayForecast({
    required this.date,
    required this.wmoCode,
    required this.uteCode,
    required this.maxTempC,
    required this.minTempC,
  });

  final DateTime date;
  final int wmoCode;
  final int uteCode;
  final int maxTempC;
  final int minTempC;

  Map<String, dynamic> toBleMap() => {
        'uteCode': uteCode,
        'maxTemp': maxTempC,
        'minTemp': minTempC,
      };
}

class CityWeatherForecast {
  const CityWeatherForecast({
    required this.cityName,
    required this.latitude,
    required this.longitude,
    required this.currentTempC,
    required this.currentWmoCode,
    required this.humidityPercent,
    required this.uvIndex,
    required this.days,
    required this.fetchedAt,
  });

  final String cityName;
  final double latitude;
  final double longitude;
  final int currentTempC;
  final int currentWmoCode;
  final int humidityPercent;
  final int uvIndex;
  final List<WeatherDayForecast> days;
  final DateTime fetchedAt;

  String conditionLabel(bool isTr) => OpenMeteoService.wmoLabel(currentWmoCode, isTr);
}

class GeocodedCity {
  const GeocodedCity({
    required this.name,
    required this.country,
    required this.admin1,
    required this.latitude,
    required this.longitude,
  });

  final String name;
  final String country;
  final String admin1;
  final double latitude;
  final double longitude;

  String get displayLabel =>
      admin1.isNotEmpty && admin1 != name ? '$name, $admin1 ($country)' : '$name ($country)';
}

/// Free Open-Meteo 7-day weather & geocoding client — zero QCY account or API key required.
class OpenMeteoService {
  OpenMeteoService({http.Client? client}) : _client = client ?? http.Client();

  final http.Client _client;

  /// Maps Open-Meteo WMO weather interpretation codes to verified UTE `CB` icon IDs.
  static int wmoToUteCode(int wmo) {
    if (wmo == 0) return 1; // Sunny / Clear
    if (wmo == 1 || wmo == 2) return 2; // Partly cloudy
    if (wmo == 3) return 3; // Overcast
    if (wmo == 45 || wmo == 48) return 11; // Fog / Haze
    if (wmo >= 51 && wmo <= 57) return 7; // Drizzle / Light rain
    if (wmo == 61 || wmo == 80) return 7; // Light rain
    if (wmo == 63 || wmo == 65 || wmo == 81 || wmo == 82) return 8; // Moderate / Heavy rain
    if (wmo == 66 || wmo == 67) return 6; // Freezing rain / Sleet
    if ((wmo >= 71 && wmo <= 77) || wmo == 85 || wmo == 86) return 9; // Snow
    if (wmo >= 95) return 5; // Thunderstorm
    return 1;
  }

  static String wmoLabel(int wmo, bool isTr) {
    if (wmo == 0) return isTr ? 'Güneşli' : 'Clear';
    if (wmo == 1 || wmo == 2) return isTr ? 'Parçalı Bulutlu' : 'Partly Cloudy';
    if (wmo == 3) return isTr ? 'Bulutlu' : 'Overcast';
    if (wmo == 45 || wmo == 48) return isTr ? 'Sisli' : 'Foggy';
    if (wmo >= 51 && wmo <= 61 || wmo == 80) return isTr ? 'Hafif Yağmur' : 'Light Rain';
    if (wmo == 63 || wmo == 65 || wmo == 81 || wmo == 82) return isTr ? 'Yağmurlu' : 'Rain';
    if (wmo == 66 || wmo == 67) return isTr ? 'Karla Karışık' : 'Sleet';
    if ((wmo >= 71 && wmo <= 77) || wmo == 85 || wmo == 86) return isTr ? 'Karlı' : 'Snow';
    if (wmo >= 95) return isTr ? 'Gök Gürültülü' : 'Storm';
    return isTr ? 'Açık' : 'Clear';
  }

  Future<List<GeocodedCity>> searchCity(String query) async {
    if (query.trim().length < 2) return const [];
    final uri = Uri.https('geocoding-api.open-meteo.com', '/v1/search', {
      'name': query.trim(),
      'count': '6',
      'language': 'tr',
      'format': 'json',
    });
    final resp = await _client.get(uri).timeout(const Duration(seconds: 15));
    if (resp.statusCode != 200) {
      throw HttpException('Geocoding failed (HTTP ${resp.statusCode})');
    }
    final decoded = jsonDecode(resp.body) as Map<String, dynamic>;
    final results = decoded['results'];
    if (results is! List) return const [];
    return results.whereType<Map<String, dynamic>>().map((r) {
      return GeocodedCity(
        name: (r['name'] as String?) ?? '',
        country: (r['country_code'] as String?) ?? '',
        admin1: (r['admin1'] as String?) ?? '',
        latitude: (r['latitude'] as num).toDouble(),
        longitude: (r['longitude'] as num).toDouble(),
      );
    }).toList();
  }

  Future<CityWeatherForecast> fetchSevenDayForecast({
    required String cityName,
    required double latitude,
    required double longitude,
  }) async {
    final uri = Uri.https('api.open-meteo.com', '/v1/forecast', {
      'latitude': latitude.toStringAsFixed(4),
      'longitude': longitude.toStringAsFixed(4),
      'current': 'temperature_2m,relative_humidity_2m,weather_code',
      'daily': 'weather_code,temperature_2m_max,temperature_2m_min,uv_index_max',
      'timezone': 'auto',
      'forecast_days': '7',
    });
    final resp = await _client.get(uri).timeout(const Duration(seconds: 20));
    if (resp.statusCode != 200) {
      throw HttpException('Open-Meteo failed (HTTP ${resp.statusCode})');
    }
    final data = jsonDecode(resp.body) as Map<String, dynamic>;
    final current = data['current'] as Map<String, dynamic>;
    final daily = data['daily'] as Map<String, dynamic>;

    final times = (daily['time'] as List<dynamic>).cast<String>();
    final codes = (daily['weather_code'] as List<dynamic>).cast<num>();
    final maxTemps = (daily['temperature_2m_max'] as List<dynamic>).cast<num>();
    final minTemps = (daily['temperature_2m_min'] as List<dynamic>).cast<num>();
    final uvs = (daily['uv_index_max'] as List<dynamic>?)?.cast<num>();

    final currentWmo = (current['weather_code'] as num).toInt();
    final days = <WeatherDayForecast>[];
    for (var i = 0; i < times.length && i < 7; i++) {
      final wmo = i == 0 ? currentWmo : codes[i].toInt();
      days.add(
        WeatherDayForecast(
          date: DateTime.parse(times[i]),
          wmoCode: wmo,
          uteCode: wmoToUteCode(wmo),
          maxTempC: maxTemps[i].round(),
          minTempC: minTemps[i].round(),
        ),
      );
    }

    return CityWeatherForecast(
      cityName: cityName,
      latitude: latitude,
      longitude: longitude,
      currentTempC: (current['temperature_2m'] as num).round(),
      currentWmoCode: currentWmo,
      humidityPercent: (current['relative_humidity_2m'] as num).round().clamp(0, 100),
      uvIndex: (uvs != null && uvs.isNotEmpty) ? uvs.first.round().clamp(0, 15) : 3,
      days: days,
      fetchedAt: DateTime.now(),
    );
  }
}
