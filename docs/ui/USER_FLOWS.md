# Primary user flows

For current desktop controls and layout, see the [screen specifications](SCREEN_SPECS.md).

## Find something in the kit
1. Enter a query in Home or Search.
2. Search the local catalog; show type, location, availability and provenance.
3. Narrow by category or readiness; open a result or its details.
4. If support is limited, an app is missing, or an item is absent, show the accurate state and next action.
Acceptance: local search works offline; no query is sent to Google automatically.

## Read a book or Kiwix archive
1. Choose Read or search for a title.
2. Show title, edition/source/license when known, local status and format.
3. Open supported formats in the local reader.
4. For ZIM, choose **Open → Kiwix** when detected.
5. If Kiwix is missing, explain the handoff and show a staged installer only if one exists. Never install silently.

## Explore a map
Choose Explore maps or Library → Maps; browse coverage and distinguish installed from downloadable data; select a region/map; open the implemented map view or specialist viewer. If data is absent, show its registered plan, size, source and license before transfer.

## Start local chat
Open Chat and check local service/model status; show the selected model; send a message to the local service only. Recover when service/model is unavailable or resource limits are reached. Model change/download/installation requires explicit action and clear size/network information.

## Open code
Choose Write code or Library → Repos; show repository name, path, source and whether it is reference or personal; open in VS Code/configured editor. If absent, show app status and any staged installer; do not run repository code. Git operations remain explicit and follow the root safe CLI contract.

## Listen, watch or play
Browse from activity shortcuts or Library filters. Show title, type, metadata and local availability. Open an in-app viewer only if implemented; otherwise hand off to a detected compatible app. Explain missing apps and unsupported formats.

## Download a pack
Browse registered packs, including Kiwix editions. Show source, license, edition/version, estimated size, storage impact and freshness where known. Review the plan and explicitly start the bounded transfer. Report progress, cancellation, failure and verification; preserve valid files after failure. On success, refresh catalog/index as appropriate and show the item in Library.

## Internet search
Select Search the web with Google. State that a browser opens and internet is required. No query leaves the local app until the user selects this action.

## Missing dependency
Retain the selected content context, identify the missing app/runtime, report whether an installer is staged, and provide setup guidance. Never silently download or install software.
