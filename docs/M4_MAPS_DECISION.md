# M4 map reader and rendering decision

**Direction update — 2026-11-15:** The [accepted Maps pivot](maps/README.md) establishes the future Protomaps/PMTiles + MapLibre product. The decision below records the delivered M4 workflow, which remains supported during migration. [M4 acceptance](M4_ACCEPTANCE.md) remains evidence of that original scope; MAP implementation and replacement gates are separate.


Recorded: 2026-11-11

M4 uses **QGIS on macOS with GDAL conversion from raw OSM PBF to local
GeoPackage**. QGIS has standard macOS installers and supports vector data
formats through GDAL. GDAL's OSM driver reads `.osm` and `.pbf`, but explicitly
warns that interactive reads are unsuitable for more than very small extracts;
the required conversion avoids treating raw PBF as a navigation-ready map.

Sources: [QGIS macOS installers](https://docs.qgis.org/testing/en/docs/user_manual/introduction/getting_started.html), [GDAL OSM driver](https://gdal.org/en/stable/drivers/vector/osm.html).

The delivered Georgia GeoJSON is a **test fixture only**. It proves offline
place-query plumbing and carries fixture provenance; it is not geographic
coverage and must never be presented as a navigation map. No OSM region is
downloaded or converted until QGIS/GDAL is installed, a region source/version
is reviewed, and the operation is explicitly requested. That request was made
for M4 on 2026-11-11; the accepted five-region evidence and hashes are in
`config/map-regions.json` and [M4_ACCEPTANCE.md](M4_ACCEPTANCE.md).
