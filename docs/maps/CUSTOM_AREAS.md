# Save and use offline maps

The worldwide maps preview includes a simplified world map and a local Natural Earth index of 7,600 cities, other populated places and countries. Download the detail while you have internet access. You can open installed areas and search that index offline.

## Choose the area

1. Open **Library → Maps**. If a regional map is open, choose **Back to world map**.
2. Search for a city or country and choose **Show on map**. For unlisted places, go straight to **Custom area**.
3. Choose **Custom area** on the world map. Drag the map and zoom to position the green frame. Adjust **Width** and **Height**. The measurements are approximate. For precise positioning, enter decimal latitude followed by longitude, such as `38.712, -9.139`, and choose **Center map**.
4. Name the map. Choose **Overview** (zoom 10), **Streets** (13) or **Buildings** (15). Actual coverage depends on the source. The simplified preview can omit roads and show an approximate coastline.
5. Choose **Check download size**. This reads the Protomaps index online. The provider sees your IP address and byte ranges that can reveal the approximate area. The name stays local.
6. Check the edition, tile count, transfer and required free space. Choose **Download and install**. The app downloads the selected tiles, builds a PMTiles archive and installs a verified copy. Leave the SSD connected. You can cancel while queued or downloading.
7. Choose **View map**. Before leaving, disconnect from the internet and restart the app. Under **Regional maps**, expand the saved area, choose **Open map** and zoom in on a familiar street.

## Coverage and recovery

The preset catalog under **Find maps** remains separate. An empty catalog result does not limit custom downloads. Map data comes from [Protomaps](https://docs.protomaps.com/basemaps/downloads), © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright) and Natural Earth. These maps support visual browsing. Address search and route calculation require separate data and software.

Each rectangle must fit within Web Mercator coverage (about 85.05° N to 85.05° S). Split a date-line crossing into two maps. If a selection is too large, lower the detail, zoom in or save several smaller areas. Tiles at the edge can show extra context. Outside the selected area, expect only the world overview.

If an estimate expires or the source changes, check the size again. A failed transfer leaves installed maps in place. After a completed extraction, the original is in `maps/imports`. If installation fails, check your free space and scan the import folder before downloading again. Removing an installed map keeps its original. To refresh an area, save a new copy with a distinct name, verify it offline and then remove the previous installation if desired.


## Browse regional maps

Open **Download → Browse regional maps**. Search for the place you need and inspect the source, edition, coverage and required storage. Download only after reviewing the confirmation. Keep the original files and receipts.

The app verifies a downloaded file again before installation. A changed file blocks reuse. If an installed edition already exists, manage that installation separately. Unknown free space can block a new transfer. Check storage before retrying.

After installation, open the map, disconnect all internet connections and restart the app. Inspect a familiar place at the detail level you need. Keep the previous map until the replacement works offline. The [regional catalog reference](MAP_13.reference.md) records supported package types and test limits.
