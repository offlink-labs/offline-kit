# MAP-02 regional seam review — 2026-11-21

Result: **failed visual acceptance**. Network-isolation acceptance remains
**not run**. No release gate is closed by this session.

## Environment and scope

- Checkout: `4f9cda437ff9dc51d108a87a69a7b28120b6317b`.
- Existing built frontend served from `frontend/dist`; index SHA-256:
  `6813c07ce6a4ef8dd1f2df53fa953f5147a63380b3da032a2aa67fcae869d058`.
  The frontend was not rebuilt in this session; the index hash identifies the
  tested build rather than claiming it was built from this checkout.
- Google Chrome 157.0.8103.79, development Mac (not target 8 GiB M1).
- Disposable application at `http://127.0.0.1:8778`, root and test catalog under
  `/private/tmp/offline-kit-map02-2026-11-18`. The three candidate identities
  are recorded in [release-plan.json](../release-plan.json).
- Existing local world overview: Protomaps 2026-11-14, zoom 0–5. Candidates:
  Protomaps 2026-11-16, Atlanta/Valencia zoom 0–12, Portugal zoom 0–11.
- Host connectivity unchanged. No OS or browser network denial applied, no
  request trace collected. The app's “ready offline” label is an observed UI
  state, not evidence of network isolation.
- Browser automation used the supported computer-use interface. Its documented
  API exposes neither request interception nor a network trace. Approval to use
  the installed standalone Playwright runner for browser-level isolation was
  requested separately and had not been received when this report was written.

## Observations

| Case | Actions and settled state | Result |
| --- | --- | --- |
| Atlanta | Select regional detail; focus map and pan right seven times. `data-map-idle=true`, zoom 7.569704719751639. | Detail renders, but a gray strip remains at the eastern edge of the viewport. See capture. |
| Valencia | Select regional detail; pan left once; click Zoom out once. `data-map-idle=true`, zoom 5.683005195142014. | Large gray band above the regional tile footprint while status says detail ready. Labels near Algiers and North Africa visibly overlap. See capture. |
| Portugal | Select regional detail and pan right once. `data-map-idle=true`, zoom 4.764555394888942. | Mainland/islands and surrounding context render; labels around Casablanca/Oran visibly overlap. No complete four-edge or high-zoom seam pass established. See capture. |
| Overview restoration | Hide Portugal regional detail, focus map and pan right. | Worldwide overview renders again and reports ready. See capture. This resets the camera; it does not prove seamless fallback at the same regional view. |

The captures show rendered views after idle, not just initial loading frames.
A final browser console-error query returned no entries; it is not a complete
network trace or proof that every request succeeded. The disposable root has no
library database, so unrelated catalog-unavailable messages are expected.

## Diagnosis and required follow-up

Source inspection supplies a strong explanation for the gray uncovered area:
`frontend/src/Maps.tsx` appends the entire regional style layer list after the
global layers. The installed Protomaps style generator includes a full-canvas
`background` layer with light color `#cccccc`. Appending that regional background
can obscure the global fallback outside the regional tile footprint. Confirm
this with a focused fix and before/after browser checks. Do not classify all
label overlap as duplicate regional/global labels without inspecting the
rendered features: multilingual text and style placement may also contribute.

Before passing seam acceptance:

1. Correct regional/global layer composition so global context remains visible
   beyond detail coverage; verify deterministic label precedence.
2. Repeat fixed-camera captures at all four edges and corners of all three
   packages, at overview/detail transition zooms and maximum candidate zoom.
   Include Portugal mainland, Azores and Madeira and neighboring tile joins.
3. Repeat with all non-loopback browser requests blocked and capture requests,
   failures and successful local range responses. Prove the blocking mechanism
   separately; distinguish browser-level denial from OS network isolation.
4. Perform the physically disconnected target-M1 acceptance with resource and
   timing measurements. This session supplies no performance pass.

Production catalog, release-plan gates and candidate archives were unchanged.
No network settings were changed and no candidate objects were published.
