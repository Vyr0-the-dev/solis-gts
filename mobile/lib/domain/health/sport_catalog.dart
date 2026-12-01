import 'package:flutter/material.dart';

enum SportCategory {
  runningWalking,
  cycling,
  fitnessStrength,
  waterSwimming,
  ballSports,
  danceMind,
  combatRacket,
  outdoorWinter,
}

class SportModeEntry {
  const SportModeEntry({
    required this.id,
    required this.trName,
    required this.enName,
    required this.category,
    required this.icon,
  });

  final int id;
  final String trName;
  final String enName;
  final SportCategory category;
  final IconData icon;

  String label(bool isTr) => isTr ? trName : enName;
}

/// Verified QCY Watch GTS (`WA22GTSA`) 100+ Multi-Sport catalog mapped directly
/// to official `UTE2WorkoutType.java` & `GlobalVariable.java` wire IDs (`0xFD`).
class SportCatalog {
  static String categoryLabel(SportCategory cat, bool isTr) => switch (cat) {
        SportCategory.runningWalking => isTr ? 'Koşu & Yürüyüş' : 'Run & Walk',
        SportCategory.cycling => isTr ? 'Bisiklet' : 'Cycling',
        SportCategory.fitnessStrength => isTr ? 'Fitness & Kuvvet' : 'Fitness',
        SportCategory.waterSwimming => isTr ? 'Yüzme & Su' : 'Water',
        SportCategory.ballSports => isTr ? 'Top Sporları' : 'Ball Sports',
        SportCategory.danceMind => isTr ? 'Dans & Yoga' : 'Dance & Yoga',
        SportCategory.combatRacket => isTr ? 'Raket & Dövüş' : 'Racket & Combat',
        SportCategory.outdoorWinter => isTr ? 'Doğa & Kış' : 'Outdoor & Winter',
      };

  static const List<SportModeEntry> all = [
    // ── Running & Walking ──────────────────────────────────────────────────
    SportModeEntry(id: 1, trName: 'Açık Hava Koşusu', enName: 'Outdoor Running', category: SportCategory.runningWalking, icon: Icons.directions_run_rounded),
    SportModeEntry(id: 21, trName: 'Koşu Bandı', enName: 'Treadmill', category: SportCategory.runningWalking, icon: Icons.directions_run_rounded),
    SportModeEntry(id: 27, trName: 'Kapalı Alan Koşusu', enName: 'Indoor Run', category: SportCategory.runningWalking, icon: Icons.directions_run_rounded),
    SportModeEntry(id: 36, trName: 'Arazi Koşusu', enName: 'Trail Running', category: SportCategory.runningWalking, icon: Icons.terrain_rounded),
    SportModeEntry(id: 115, trName: 'Maraton', enName: 'Marathon', category: SportCategory.runningWalking, icon: Icons.flag_rounded),
    SportModeEntry(id: 129, trName: 'Dayanıklılık Koşusu', enName: 'Endurance Run', category: SportCategory.runningWalking, icon: Icons.directions_run_rounded),
    SportModeEntry(id: 130, trName: 'Yağ Yakım Koşusu', enName: 'Fat Burn Run', category: SportCategory.runningWalking, icon: Icons.local_fire_department_rounded),
    SportModeEntry(id: 9, trName: 'Yürüyüş', enName: 'Walking', category: SportCategory.runningWalking, icon: Icons.directions_walk_rounded),
    SportModeEntry(id: 35, trName: 'Açık Hava Yürüyüşü', enName: 'Outdoor Walk', category: SportCategory.runningWalking, icon: Icons.directions_walk_rounded),
    SportModeEntry(id: 26, trName: 'Kapalı Alan Yürüyüşü', enName: 'Indoor Walk', category: SportCategory.runningWalking, icon: Icons.directions_walk_rounded),
    SportModeEntry(id: 44, trName: 'Atletizm', enName: 'Athletics', category: SportCategory.runningWalking, icon: Icons.directions_run_rounded),
    SportModeEntry(id: 156, trName: 'Pist Atletizmi', enName: 'Track & Field', category: SportCategory.runningWalking, icon: Icons.directions_run_rounded),
    SportModeEntry(id: 104, trName: 'Parkur', enName: 'Parkour', category: SportCategory.runningWalking, icon: Icons.directions_run_rounded),
    SportModeEntry(id: 62, trName: 'Merdiven Çıkma', enName: 'Stair Climbing', category: SportCategory.runningWalking, icon: Icons.stairs_rounded),

    // ── Cycling ────────────────────────────────────────────────────────────
    SportModeEntry(id: 2, trName: 'Açık Hava Bisikleti', enName: 'Outdoor Cycling', category: SportCategory.cycling, icon: Icons.directions_bike_rounded),
    SportModeEntry(id: 18, trName: 'Spinning', enName: 'Spinning', category: SportCategory.cycling, icon: Icons.pedal_bike_rounded),
    SportModeEntry(id: 134, trName: 'Sabit Bisiklet', enName: 'Indoor Bike', category: SportCategory.cycling, icon: Icons.pedal_bike_rounded),
    SportModeEntry(id: 123, trName: 'BMX Bisiklet', enName: 'BMX Bike', category: SportCategory.cycling, icon: Icons.directions_bike_rounded),
    SportModeEntry(id: 71, trName: 'El Bisikleti', enName: 'Hand Cycling', category: SportCategory.cycling, icon: Icons.directions_bike_rounded),
    SportModeEntry(id: 151, trName: 'Triatlon', enName: 'Triathlon', category: SportCategory.cycling, icon: Icons.emoji_events_rounded),

    // ── Fitness & Strength ─────────────────────────────────────────────────
    SportModeEntry(id: 25, trName: 'Serbest Antrenman', enName: 'Free Training', category: SportCategory.fitnessStrength, icon: Icons.fitness_center_rounded),
    SportModeEntry(id: 28, trName: 'Kuvvet Antrenmanı', enName: 'Strength Training', category: SportCategory.fitnessStrength, icon: Icons.fitness_center_rounded),
    SportModeEntry(id: 97, trName: 'HIIT', enName: 'HIIT', category: SportCategory.fitnessStrength, icon: Icons.bolt_rounded),
    SportModeEntry(id: 50, trName: 'CrossFit', enName: 'CrossFit', category: SportCategory.fitnessStrength, icon: Icons.fitness_center_rounded),
    SportModeEntry(id: 51, trName: 'Fonksiyonel Antrenman', enName: 'Functional Training', category: SportCategory.fitnessStrength, icon: Icons.fitness_center_rounded),
    SportModeEntry(id: 80, trName: 'Core Antrenmanı', enName: 'Core Training', category: SportCategory.fitnessStrength, icon: Icons.accessibility_new_rounded),
    SportModeEntry(id: 31, trName: 'Eliptik Bisiklet', enName: 'Elliptical', category: SportCategory.fitnessStrength, icon: Icons.fitness_center_rounded),
    SportModeEntry(id: 41, trName: 'Kürek Makinesi', enName: 'Rowing Machine', category: SportCategory.fitnessStrength, icon: Icons.rowing_rounded),
    SportModeEntry(id: 3, trName: 'İp Atlama', enName: 'Jump Rope', category: SportCategory.fitnessStrength, icon: Icons.sports_gymnastics_rounded),
    SportModeEntry(id: 20, trName: 'Mekik', enName: 'Sit-Up', category: SportCategory.fitnessStrength, icon: Icons.fitness_center_rounded),
    SportModeEntry(id: 109, trName: 'Şınav', enName: 'Push-Up', category: SportCategory.fitnessStrength, icon: Icons.fitness_center_rounded),
    SportModeEntry(id: 108, trName: 'Barfiks', enName: 'Pull-Up', category: SportCategory.fitnessStrength, icon: Icons.fitness_center_rounded),
    SportModeEntry(id: 110, trName: 'Plank', enName: 'Planking', category: SportCategory.fitnessStrength, icon: Icons.fitness_center_rounded),
    SportModeEntry(id: 117, trName: 'Yan Plank', enName: 'Side Plank', category: SportCategory.fitnessStrength, icon: Icons.fitness_center_rounded),
    SportModeEntry(id: 24, trName: 'Jumping Jack', enName: 'Jumping Jack', category: SportCategory.fitnessStrength, icon: Icons.accessibility_new_rounded),
    SportModeEntry(id: 155, trName: 'Ağırlık Kaldırma', enName: 'Weightlifting', category: SportCategory.fitnessStrength, icon: Icons.fitness_center_rounded),
    SportModeEntry(id: 153, trName: 'Kettlebell', enName: 'Kettlebell', category: SportCategory.fitnessStrength, icon: Icons.fitness_center_rounded),
    SportModeEntry(id: 179, trName: 'Kalistenik', enName: 'Calisthenics', category: SportCategory.fitnessStrength, icon: Icons.sports_gymnastics_rounded),
    SportModeEntry(id: 181, trName: 'Step Makinesi', enName: 'Stair Stepper', category: SportCategory.fitnessStrength, icon: Icons.stairs_rounded),
    SportModeEntry(id: 29, trName: 'Step Antrenmanı', enName: 'Step Training', category: SportCategory.fitnessStrength, icon: Icons.stairs_rounded),
    SportModeEntry(id: 42, trName: 'Air Walker', enName: 'Air Walker', category: SportCategory.fitnessStrength, icon: Icons.directions_walk_rounded),
    SportModeEntry(id: 48, trName: 'Çapraz Antrenman', enName: 'Cross Training', category: SportCategory.fitnessStrength, icon: Icons.fitness_center_rounded),
    SportModeEntry(id: 55, trName: 'Karma Kardiyo', enName: 'Mixed Cardio', category: SportCategory.fitnessStrength, icon: Icons.favorite_rounded),
    SportModeEntry(id: 83, trName: 'Aerobik', enName: 'Aerobics', category: SportCategory.fitnessStrength, icon: Icons.sports_gymnastics_rounded),
    SportModeEntry(id: 178, trName: 'Aerobik Antrenman', enName: 'Aerobic Training', category: SportCategory.fitnessStrength, icon: Icons.favorite_rounded),
    SportModeEntry(id: 177, trName: 'Dairesel Antrenman', enName: 'Circuit Training', category: SportCategory.fitnessStrength, icon: Icons.loop_rounded),
    SportModeEntry(id: 84, trName: 'Grup Antrenmanı', enName: 'Group Training', category: SportCategory.fitnessStrength, icon: Icons.groups_rounded),
    SportModeEntry(id: 22, trName: 'Jimnastik', enName: 'Gymnastics', category: SportCategory.fitnessStrength, icon: Icons.sports_gymnastics_rounded),
    SportModeEntry(id: 47, trName: 'Soğuma & Esneme', enName: 'Cooldown', category: SportCategory.fitnessStrength, icon: Icons.self_improvement_rounded),
    SportModeEntry(id: 54, trName: 'Esneklik', enName: 'Flexibility', category: SportCategory.fitnessStrength, icon: Icons.self_improvement_rounded),
    SportModeEntry(id: 94, trName: 'Hula Hoop', enName: 'Hula Hoop', category: SportCategory.fitnessStrength, icon: Icons.sports_gymnastics_rounded),
    SportModeEntry(id: 40, trName: 'VO2Max Testi', enName: 'VO2Max Test', category: SportCategory.fitnessStrength, icon: Icons.speed_rounded),

    // ── Swimming & Water Sports ────────────────────────────────────────────
    SportModeEntry(id: 4, trName: 'Havuz Yüzme', enName: 'Pool Swimming', category: SportCategory.waterSwimming, icon: Icons.pool_rounded),
    SportModeEntry(id: 141, trName: 'Açık Su Yüzme', enName: 'Open Water Swim', category: SportCategory.waterSwimming, icon: Icons.waves_rounded),
    SportModeEntry(id: 207, trName: 'Serbest Stil Yüzme', enName: 'Freestyle Swim', category: SportCategory.waterSwimming, icon: Icons.pool_rounded),
    SportModeEntry(id: 208, trName: 'Kurbağalama', enName: 'Breaststroke', category: SportCategory.waterSwimming, icon: Icons.pool_rounded),
    SportModeEntry(id: 209, trName: 'Sırtüstü Yüzme', enName: 'Backstroke', category: SportCategory.waterSwimming, icon: Icons.pool_rounded),
    SportModeEntry(id: 210, trName: 'Kelebek Yüzme', enName: 'Butterfly', category: SportCategory.waterSwimming, icon: Icons.pool_rounded),
    SportModeEntry(id: 23, trName: 'Kürek & Sandal', enName: 'Boating', category: SportCategory.waterSwimming, icon: Icons.rowing_rounded),
    SportModeEntry(id: 137, trName: 'Kano & Kayak', enName: 'Kayaking', category: SportCategory.waterSwimming, icon: Icons.kayaking_rounded),
    SportModeEntry(id: 199, trName: 'Kano', enName: 'Canoe', category: SportCategory.waterSwimming, icon: Icons.kayaking_rounded),
    SportModeEntry(id: 106, trName: 'Sörf', enName: 'Surfing', category: SportCategory.waterSwimming, icon: Icons.surfing_rounded),
    SportModeEntry(id: 143, trName: 'Paddle Board (SUP)', enName: 'Paddle Board', category: SportCategory.waterSwimming, icon: Icons.surfing_rounded),
    SportModeEntry(id: 204, trName: 'Rüzgar Sörfü', enName: 'Windsurfing', category: SportCategory.waterSwimming, icon: Icons.sailing_rounded),
    SportModeEntry(id: 147, trName: 'Yelkenli', enName: 'Sailing', category: SportCategory.waterSwimming, icon: Icons.sailing_rounded),
    SportModeEntry(id: 107, trName: 'Şnorkel', enName: 'Snorkeling', category: SportCategory.waterSwimming, icon: Icons.scuba_diving_rounded),
    SportModeEntry(id: 105, trName: 'Dalış', enName: 'Diving', category: SportCategory.waterSwimming, icon: Icons.scuba_diving_rounded),

    // ── Ball Sports ────────────────────────────────────────────────────────
    SportModeEntry(id: 11, trName: 'Futbol', enName: 'Football / Soccer', category: SportCategory.ballSports, icon: Icons.sports_soccer_rounded),
    SportModeEntry(id: 10, trName: 'Basketbol', enName: 'Basketball', category: SportCategory.ballSports, icon: Icons.sports_basketball_rounded),
    SportModeEntry(id: 13, trName: 'Voleybol', enName: 'Volleyball', category: SportCategory.ballSports, icon: Icons.sports_volleyball_rounded),
    SportModeEntry(id: 119, trName: 'Plaj Voleybolu', enName: 'Beach Volleyball', category: SportCategory.ballSports, icon: Icons.sports_volleyball_rounded),
    SportModeEntry(id: 118, trName: 'Plaj Futbolu', enName: 'Beach Football', category: SportCategory.ballSports, icon: Icons.sports_soccer_rounded),
    SportModeEntry(id: 63, trName: 'Hentbol', enName: 'Handball', category: SportCategory.ballSports, icon: Icons.sports_handball_rounded),
    SportModeEntry(id: 12, trName: 'Beyzbol', enName: 'Baseball', category: SportCategory.ballSports, icon: Icons.sports_baseball_rounded),
    SportModeEntry(id: 90, trName: 'Softbol', enName: 'Softball', category: SportCategory.ballSports, icon: Icons.sports_baseball_rounded),
    SportModeEntry(id: 14, trName: 'Kriket', enName: 'Cricket', category: SportCategory.ballSports, icon: Icons.sports_cricket_rounded),
    SportModeEntry(id: 15, trName: 'Ragbi', enName: 'Rugby', category: SportCategory.ballSports, icon: Icons.sports_rugby_rounded),
    SportModeEntry(id: 70, trName: 'Amerikan Futbolu', enName: 'American Football', category: SportCategory.ballSports, icon: Icons.sports_football_rounded),
    SportModeEntry(id: 16, trName: 'Çim Hokeyi', enName: 'Hockey', category: SportCategory.ballSports, icon: Icons.sports_hockey_rounded),
    SportModeEntry(id: 75, trName: 'Golf', enName: 'Golf', category: SportCategory.ballSports, icon: Icons.sports_golf_rounded),
    SportModeEntry(id: 64, trName: 'Bovling', enName: 'Bowling', category: SportCategory.ballSports, icon: Icons.sports_rounded),
    SportModeEntry(id: 122, trName: 'Bilardo', enName: 'Billiards', category: SportCategory.ballSports, icon: Icons.sports_rounded),
    SportModeEntry(id: 73, trName: 'Frizbi', enName: 'Disc Sports', category: SportCategory.ballSports, icon: Icons.sports_rounded),
    SportModeEntry(id: 95, trName: 'Dart', enName: 'Darts', category: SportCategory.ballSports, icon: Icons.gps_fixed_rounded),

    // ── Dance, Yoga & Mind ─────────────────────────────────────────────────
    SportModeEntry(id: 19, trName: 'Yoga', enName: 'Yoga', category: SportCategory.danceMind, icon: Icons.self_improvement_rounded),
    SportModeEntry(id: 49, trName: 'Pilates', enName: 'Pilates', category: SportCategory.danceMind, icon: Icons.self_improvement_rounded),
    SportModeEntry(id: 220, trName: 'Meditasyon', enName: 'Meditation', category: SportCategory.danceMind, icon: Icons.spa_rounded),
    SportModeEntry(id: 32, trName: 'Tai Chi', enName: 'Tai Chi', category: SportCategory.danceMind, icon: Icons.self_improvement_rounded),
    SportModeEntry(id: 59, trName: 'Barre', enName: 'Barre', category: SportCategory.danceMind, icon: Icons.self_improvement_rounded),
    SportModeEntry(id: 17, trName: 'Dans', enName: 'Dance', category: SportCategory.danceMind, icon: Icons.music_note_rounded),
    SportModeEntry(id: 190, trName: 'Zumba', enName: 'Zumba', category: SportCategory.danceMind, icon: Icons.music_note_rounded),
    SportModeEntry(id: 56, trName: 'Latin Dansı', enName: 'Latin Dance', category: SportCategory.danceMind, icon: Icons.music_note_rounded),
    SportModeEntry(id: 57, trName: 'Sokak Dansı', enName: 'Street Dance', category: SportCategory.danceMind, icon: Icons.music_note_rounded),
    SportModeEntry(id: 182, trName: 'Bale', enName: 'Ballet', category: SportCategory.danceMind, icon: Icons.music_note_rounded),
    SportModeEntry(id: 135, trName: 'Caz Dansı', enName: 'Jazz Dance', category: SportCategory.danceMind, icon: Icons.music_note_rounded),
    SportModeEntry(id: 76, trName: 'Halk Dansı', enName: 'Folk Dance', category: SportCategory.danceMind, icon: Icons.music_note_rounded),
    SportModeEntry(id: 120, trName: 'Oryantal Dans', enName: 'Belly Dance', category: SportCategory.danceMind, icon: Icons.music_note_rounded),

    // ── Racket & Combat Sports ─────────────────────────────────────────────
    SportModeEntry(id: 7, trName: 'Tenis', enName: 'Tennis', category: SportCategory.combatRacket, icon: Icons.sports_tennis_rounded),
    SportModeEntry(id: 6, trName: 'Masa Tenisi', enName: 'Table Tennis', category: SportCategory.combatRacket, icon: Icons.sports_tennis_rounded),
    SportModeEntry(id: 5, trName: 'Badminton', enName: 'Badminton', category: SportCategory.combatRacket, icon: Icons.sports_tennis_rounded),
    SportModeEntry(id: 96, trName: 'Pickleball', enName: 'Pickleball', category: SportCategory.combatRacket, icon: Icons.sports_tennis_rounded),
    SportModeEntry(id: 65, trName: 'Squash / Raketbol', enName: 'Racquetball', category: SportCategory.combatRacket, icon: Icons.sports_tennis_rounded),
    SportModeEntry(id: 34, trName: 'Boks', enName: 'Boxing', category: SportCategory.combatRacket, icon: Icons.sports_mma_rounded),
    SportModeEntry(id: 58, trName: 'Kickboks', enName: 'Kickboxing', category: SportCategory.combatRacket, icon: Icons.sports_mma_rounded),
    SportModeEntry(id: 154, trName: 'MMA', enName: 'Mixed Martial Arts', category: SportCategory.combatRacket, icon: Icons.sports_mma_rounded),
    SportModeEntry(id: 61, trName: 'Dövüş Sanatları', enName: 'Martial Arts', category: SportCategory.combatRacket, icon: Icons.sports_martial_arts_rounded),
    SportModeEntry(id: 39, trName: 'Tekvando', enName: 'Taekwondo', category: SportCategory.combatRacket, icon: Icons.sports_martial_arts_rounded),
    SportModeEntry(id: 46, trName: 'Karate', enName: 'Karate', category: SportCategory.combatRacket, icon: Icons.sports_martial_arts_rounded),
    SportModeEntry(id: 99, trName: 'Judo', enName: 'Judo', category: SportCategory.combatRacket, icon: Icons.sports_martial_arts_rounded),
    SportModeEntry(id: 88, trName: 'Güreş', enName: 'Wrestling', category: SportCategory.combatRacket, icon: Icons.sports_kabaddi_rounded),
    SportModeEntry(id: 89, trName: 'Eskrim', enName: 'Fencing', category: SportCategory.combatRacket, icon: Icons.sports_martial_arts_rounded),
    SportModeEntry(id: 85, trName: 'Kendo', enName: 'Kendo', category: SportCategory.combatRacket, icon: Icons.sports_martial_arts_rounded),
    SportModeEntry(id: 53, trName: 'Okçuluk', enName: 'Archery', category: SportCategory.combatRacket, icon: Icons.gps_fixed_rounded),

    // ── Outdoor & Winter Sports ────────────────────────────────────────────
    SportModeEntry(id: 8, trName: 'Dağcılık / Tırmanış', enName: 'Climbing', category: SportCategory.outdoorWinter, icon: Icons.terrain_rounded),
    SportModeEntry(id: 43, trName: 'Doğa Yürüyüşü (Hiking)', enName: 'Hiking', category: SportCategory.outdoorWinter, icon: Icons.hiking_rounded),
    SportModeEntry(id: 111, trName: 'Kaya Tırmanışı', enName: 'Rock Climbing', category: SportCategory.outdoorWinter, icon: Icons.terrain_rounded),
    SportModeEntry(id: 37, trName: 'Kayak', enName: 'Skiing', category: SportCategory.outdoorWinter, icon: Icons.downhill_skiing_rounded),
    SportModeEntry(id: 68, trName: 'Snowboard', enName: 'Snowboarding', category: SportCategory.outdoorWinter, icon: Icons.snowboarding_rounded),
    SportModeEntry(id: 77, trName: 'Alp Disiplini Kayak', enName: 'Downhill Skiing', category: SportCategory.outdoorWinter, icon: Icons.downhill_skiing_rounded),
    SportModeEntry(id: 124, trName: 'Kros Kayağı', enName: 'Cross Country Skiing', category: SportCategory.outdoorWinter, icon: Icons.nordic_walking_rounded),
    SportModeEntry(id: 38, trName: 'Buz Hokeyi', enName: 'Ice Hockey', category: SportCategory.outdoorWinter, icon: Icons.sports_hockey_rounded),
    SportModeEntry(id: 81, trName: 'Buz Pateni', enName: 'Ice Skating', category: SportCategory.outdoorWinter, icon: Icons.ice_skating_rounded),
    SportModeEntry(id: 66, trName: 'Körling', enName: 'Curling', category: SportCategory.outdoorWinter, icon: Icons.ac_unit_rounded),
    SportModeEntry(id: 93, trName: 'Paten', enName: 'Roller Skating', category: SportCategory.outdoorWinter, icon: Icons.roller_skating_rounded),
    SportModeEntry(id: 101, trName: 'Kaykay', enName: 'Skateboarding', category: SportCategory.outdoorWinter, icon: Icons.skateboarding_rounded),
    SportModeEntry(id: 30, trName: 'Binicilik', enName: 'Horse Riding', category: SportCategory.outdoorWinter, icon: Icons.landscape_rounded),
    SportModeEntry(id: 72, trName: 'Balıkçılık', enName: 'Fishing', category: SportCategory.outdoorWinter, icon: Icons.phishing_rounded),
    SportModeEntry(id: 142, trName: 'Oryantiring', enName: 'Orienteering', category: SportCategory.outdoorWinter, icon: Icons.explore_rounded),
    SportModeEntry(id: 164, trName: 'Yamaç Paraşütü', enName: 'Paragliding', category: SportCategory.outdoorWinter, icon: Icons.paragliding_rounded),
    SportModeEntry(id: 100, trName: 'Trambolin', enName: 'Trampoline', category: SportCategory.outdoorWinter, icon: Icons.sports_gymnastics_rounded),
  ];

  static final Map<int, SportModeEntry> _byId = {
    for (final e in all) e.id: e,
  };

  static SportModeEntry resolve(int sportId) {
    return _byId[sportId] ??
        SportModeEntry(
          id: sportId,
          trName: 'Spor #$sportId',
          enName: 'Workout #$sportId',
          category: SportCategory.fitnessStrength,
          icon: Icons.directions_run_rounded,
        );
  }
}
