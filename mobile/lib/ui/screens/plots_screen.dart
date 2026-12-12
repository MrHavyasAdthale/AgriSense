import 'package:flutter_map/flutter_map.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:latlong2/latlong.dart';
import 'package:material_ui/material_ui.dart';
import 'package:url_launcher/url_launcher.dart';

import '../../data/models.dart';
import '../../l10n/gen/app_localizations.dart';
import '../../providers.dart';
import '../widgets/async_view.dart';
import '../widgets/common.dart';
import '../widgets/plot_tile.dart';
import 'plot_detail_screen.dart';

void openPlot(BuildContext context, Plot plot) =>
    Navigator.of(context).push(MaterialPageRoute<void>(builder: (_) => PlotDetailScreen(plot: plot)));

/// S3 Plots: list with health badge, or a map of the plot polygons (F1).
class PlotsScreen extends ConsumerStatefulWidget {
  const PlotsScreen({super.key});

  @override
  ConsumerState<PlotsScreen> createState() => _PlotsScreenState();
}

class _PlotsScreenState extends ConsumerState<PlotsScreen> {
  bool _map = false;

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    return AsyncView(
      value: ref.watch(plotsProvider),
      onRetry: () => ref.invalidate(plotsProvider),
      builder: (plots) => Column(children: [
        Padding(
          padding: const EdgeInsets.fromLTRB(12, 12, 12, 0),
          child: SegmentedButton<bool>(
            segments: [
              ButtonSegment(value: false, icon: const Icon(Icons.list), label: Text(l10n.listView)),
              ButtonSegment(value: true, icon: const Icon(Icons.map_outlined), label: Text(l10n.mapView)),
            ],
            selected: {_map},
            onSelectionChanged: (s) => setState(() => _map = s.first),
          ),
        ),
        Expanded(
          child: plots.isEmpty
              ? Center(child: Text(l10n.noPlots))
              : _map
                  ? PlotsMap(plots: plots, onTap: (p) => openPlot(context, p))
                  : RefreshIndicator(
                      onRefresh: () => ref.refresh(plotsProvider.future),
                      child: ListView(
                        padding: const EdgeInsets.all(12),
                        children: [
                          for (final p in plots)
                            PlotTile(plot: p, onTap: () => openPlot(context, p)),
                        ],
                      ),
                    ),
        ),
      ]),
    );
  }
}

/// OpenStreetMap tiles with each plot drawn in its colour; tap a name to open it.
class PlotsMap extends ConsumerWidget {
  const PlotsMap({super.key, required this.plots, this.onTap});
  final List<Plot> plots;
  final ValueChanged<Plot>? onTap;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final points = [for (final p in plots) for (final c in p.boundary) LatLng(c[0], c[1])];
    return FlutterMap(
      options: MapOptions(
        initialCameraFit: CameraFit.bounds(bounds: LatLngBounds.fromPoints(points), padding: const EdgeInsets.all(40)),
      ),
      children: [
        TileLayer(
          urlTemplate: 'https://tile.openstreetmap.org/{z}/{x}/{y}.png',
          userAgentPackageName: 'org.agrisense.app',
        ),
        PolygonLayer(polygons: [
          for (final p in plots)
            Polygon(
              points: [for (final c in p.boundary) LatLng(c[0], c[1])],
              color: parseHexColor(p.color).withValues(alpha: 0.35),
              borderColor: parseHexColor(p.color),
              borderStrokeWidth: 3,
            ),
        ]),
        MarkerLayer(markers: [
          for (final p in plots)
            Marker(
              point: LatLng(p.centroidLat, p.centroidLon),
              width: 140,
              height: 48,
              child: _MapLabel(plot: p, onTap: onTap),
            ),
        ]),
        // OSM tile usage policy: visible attribution on the map.
        Align(
          alignment: Alignment.bottomRight,
          child: GestureDetector(
            onTap: () => launchUrl(Uri.parse('https://openstreetmap.org/copyright')),
            child: Container(
              color: Colors.white.withValues(alpha: 0.8),
              padding: const EdgeInsets.symmetric(horizontal: 6, vertical: 2),
              child: const Text('© OpenStreetMap contributors', style: TextStyle(fontSize: 11, color: Colors.black87)),
            ),
          ),
        ),
      ],
    );
  }
}

class _MapLabel extends ConsumerWidget {
  const _MapLabel({required this.plot, this.onTap});
  final Plot plot;
  final ValueChanged<Plot>? onTap;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final health = plotHealth(ref.watch(plotAlertsProvider(plot.id)).value ?? const []);
    return Center(
      child: ActionChip(
        avatar: Icon(severityIcon(health), color: severityColor(health), size: 18),
        label: Text(plot.name, overflow: TextOverflow.ellipsis),
        onPressed: onTap == null ? null : () => onTap!(plot),
      ),
    );
  }
}
