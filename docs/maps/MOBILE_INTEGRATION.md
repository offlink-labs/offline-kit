# Maps across desktop, Pi and iPhone

**Status:** Accepted map-specific target extension to `docs/mobile/`. Browser/native architecture selection and mobile implementation remain subject to MAP-04 and MOB device evidence.

## Desktop / SSD

The existing desktop FastAPI server should expose byte-range PMTiles with loopback security. Region packs and indexes live on SSD; UI knows which are installed. The SSD is removable; disconnected state must be explained without crashing.

## iPhone modes

- **Phone-local:** explicit selected packs copied into durable app-controlled local storage, subject to Safari/WebKit quota/eviction and device constraints. True offline requires all tiles, glyphs, sprites, styles and search indexes local.
- **Pi/desktop-connected:** Safari/Chrome can render through a Pi/desktop map server over a local network. This does **not** imply the map survives disconnection from that host.
- **Native fallback:** evaluate a thin iOS container or MapLibre Native when browser storage and Files API cannot guarantee reliable pack availability, large-file random access or range seeking.

Safari and iOS Chrome share WebKit-related constraints; test both rather than assume parity. Encrypted APFS SSD cannot be presumed persistently mounted or directly browsable by web code. Never promise zero-copy access from SSD on phone.

## Synchronization

Users choose which packages to keep on phone, see exact transfer size, and can delete individual regions independently. Sync uses manifest IDs/hashes; explicit transfers only. Handle interruption, checksum mismatch, version skew, duplication, and storage shortages. No hidden data copies or automatic cellular transfers.

## Cross-product boundaries

Reuse MOB storage/export, permissions and browser-compatibility findings when proven; do not overwrite `docs/mobile` contracts. Integrate maps in the planned Library/Search/Download navigation. Map saved pins are user data, separately backed up/exported from replaceable PMTiles caches.

## Required device validation

iPhone Safari and Chrome, offline reload after force quit, low-storage/eviction, device restart, SSD attached versus detached, Pi online versus disconnected, large file random reads, background/resume, search without network, accessibility and battery impact.
