# BR-02 screen review

Build with `vite build --mode screen-review --base=./`. Export using:

```
python3 scripts/export_brand_review.py --entry screen-review.html frontend/screen-review-dist /tmp/br02-review.html
```

Commands are relative to the app repository except Vite, which runs in `frontend`. The standalone output embeds code, CSS and fonts. The review reuses actual screen components with a synthetic fetch adapter, blocks non-fixture requests and does not access SSD content. Review-only transport and controls are excluded from the production entry. Maps is retained solely for palette-boundary inspection; no map package is provided.

The continuation also covers Search, Chat, Download, Settings and Maps panel presentation. The fixture supplies only enough synthetic service data to show those states. No downloaded map tiles or actual model/runtime actions are included.

## Responsive P1 validation

The ready fixture now includes a synthetic saved conversation and a long answer
to exercise history selection and message scrolling. Mutation actions remain
disabled. Use `scripts/validate_responsive_layout.mjs` against a loopback server
serving this build; see [the responsive review](../../docs/ui/RESPONSIVE_REVIEW.md)
for commands, viewport/text matrix, results and physical-device limits.

## Responsive P2 validation

Three synthetic packs and the Field notes → programming pack intent exercise the
compact choose/review flow. Sources use `example.invalid`; no download can start.
Run `scripts/validate_responsive_p2.mjs` against this build to check Library/Search
Back navigation, preserved filters/focus/scroll, detail failure/retry/cancellation,
Download selection and handoff, and resizing between compact and split layouts.
