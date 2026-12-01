class QcyStoreStyle {
  const QcyStoreStyle({
    required this.styleType,
    required this.styleName,
  });

  final int styleType;
  final String styleName;

  factory QcyStoreStyle.fromJson(Map<String, dynamic> json) {
    return QcyStoreStyle(
      styleType: (json['styleType'] as num?)?.toInt() ?? 0,
      styleName: (json['styleName'] as String?)?.trim() ?? 'All',
    );
  }

  Map<String, dynamic> toJson() => {
        'styleType': styleType,
        'styleName': styleName,
      };
}

class QcyStoreDial {
  const QcyStoreDial({
    required this.id,
    required this.name,
    required this.previewUrl,
    required this.binUrl,
    required this.fileSizeLabel,
    required this.downloads,
    required this.styleType,
    required this.styleName,
    required this.resolution,
  });

  final int id;
  final String name;
  final String previewUrl;
  final String binUrl;
  final String fileSizeLabel;
  final int downloads;
  final int styleType;
  final String styleName;
  final String resolution;

  factory QcyStoreDial.fromJson(Map<String, dynamic> json) {
    return QcyStoreDial(
      id: (json['id'] as num?)?.toInt() ?? 0,
      name: (json['name'] as String?)?.trim() ?? 'QCY Dial',
      previewUrl: (json['preview'] as String?)?.trim() ?? '',
      binUrl: (json['url'] as String?)?.trim() ?? '',
      fileSizeLabel: (json['fileSize'] as String?)?.trim() ?? '',
      downloads: (json['downloads'] as num?)?.toInt() ?? 0,
      styleType: (json['styleType'] as num?)?.toInt() ?? 0,
      styleName: (json['styleName'] as String?)?.trim() ?? '',
      resolution: (json['resolution'] as String?)?.trim() ?? '240*280',
    );
  }

  Map<String, dynamic> toJson() => {
        'id': id,
        'name': name,
        'preview': previewUrl,
        'url': binUrl,
        'fileSize': fileSizeLabel,
        'downloads': downloads,
        'styleType': styleType,
        'styleName': styleName,
        'resolution': resolution,
      };
}

class QcyStoreCatalog {
  const QcyStoreCatalog({
    required this.styles,
    required this.dials,
    required this.fetchedAt,
  });

  final List<QcyStoreStyle> styles;
  final List<QcyStoreDial> dials;
  final DateTime fetchedAt;

  factory QcyStoreCatalog.fromJson(Map<String, dynamic> json) {
    final stylesRaw = (json['styles'] as List<dynamic>? ?? const []);
    final dialsRaw = (json['dials'] as List<dynamic>? ?? const []);
    return QcyStoreCatalog(
      styles: stylesRaw
          .map((e) => QcyStoreStyle.fromJson(e as Map<String, dynamic>))
          .toList(),
      dials: dialsRaw
          .map((e) => QcyStoreDial.fromJson(e as Map<String, dynamic>))
          .toList(),
      fetchedAt: DateTime.fromMillisecondsSinceEpoch(
        (json['fetchedAtMs'] as num?)?.toInt() ?? DateTime.now().millisecondsSinceEpoch,
      ),
    );
  }

  Map<String, dynamic> toJson() => {
        'fetchedAtMs': fetchedAt.millisecondsSinceEpoch,
        'styles': styles.map((s) => s.toJson()).toList(),
        'dials': dials.map((d) => d.toJson()).toList(),
      };
}
