class Plot {
  const Plot({
    required this.id,
    required this.name,
    required this.areaAcres,
    required this.areaHectares,
    required this.color,
    required this.centroidLat,
    required this.centroidLon,
    required this.boundary,
    this.currentCrop,
    this.soilType,
  });

  final String id;
  final String name;
  final double areaAcres;
  final double areaHectares;
  final String color;
  final double centroidLat;
  final double centroidLon;

  /// Polygon ring as [lat, lon] pairs.
  final List<List<double>> boundary;
  final String? currentCrop;
  final String? soilType;

  factory Plot.fromJson(Map<String, dynamic> json) {
    final ring = (json['boundary']['coordinates'] as List).first as List;
    return Plot(
      id: json['id'] as String,
      name: json['name'] as String,
      areaAcres: (json['area_acres'] as num).toDouble(),
      areaHectares: (json['area_hectares'] as num).toDouble(),
      color: json['color'] as String,
      centroidLat: (json['centroid']['lat'] as num).toDouble(),
      centroidLon: (json['centroid']['lon'] as num).toDouble(),
      // GeoJSON is [lon, lat]; flip to [lat, lon] for the map.
      boundary: [
        for (final p in ring)
          [(p[1] as num).toDouble(), (p[0] as num).toDouble()],
      ],
      currentCrop: json['current_crop'] as String?,
      soilType: json['soil_type'] as String?,
    );
  }
}

class SensorReading {
  const SensorReading({
    required this.timestamp,
    required this.simulated,
    this.soilMoisture,
    this.soilTemp,
    this.ph,
    this.ec,
    this.airTemp,
    this.humidity,
  });

  final DateTime timestamp;
  final bool simulated;
  final double? soilMoisture;
  final double? soilTemp;
  final double? ph;
  final double? ec;
  final double? airTemp;
  final double? humidity;

  static double? _d(Object? v) => (v as num?)?.toDouble();

  factory SensorReading.fromJson(Map<String, dynamic> json) => SensorReading(
        timestamp: DateTime.parse(json['timestamp'] as String),
        simulated: json['simulated'] as bool? ?? false,
        soilMoisture: _d(json['soil_moisture']),
        soilTemp: _d(json['soil_temp']),
        ph: _d(json['ph']),
        ec: _d(json['ec']),
        airTemp: _d(json['air_temp']),
        humidity: _d(json['humidity']),
      );
}

/// One F7 alert. severity: info < warning < critical.
class AlertItem {
  const AlertItem({
    required this.id,
    required this.plotId,
    required this.type,
    required this.severity,
    required this.message,
    required this.reason,
    required this.createdAt,
    required this.acknowledged,
    required this.simulated,
  });

  final int id;
  final String plotId;
  final String type;
  final String severity;
  final String message;
  final String? reason;
  final DateTime createdAt;
  final bool acknowledged;
  final bool simulated;

  static const _rank = {'info': 0, 'warning': 1, 'critical': 2};
  int get rank => _rank[severity] ?? 0;

  factory AlertItem.fromJson(String plotId, Map<String, dynamic> j) => AlertItem(
        id: j['id'] as int,
        plotId: plotId,
        type: j['type'] as String,
        severity: j['severity'] as String,
        message: j['message'] as String,
        reason: j['reason'] as String?,
        createdAt: DateTime.parse(j['created_at'] as String),
        acknowledged: j['acknowledged'] as bool? ?? false,
        simulated: j['simulated'] as bool? ?? false,
      );
}
