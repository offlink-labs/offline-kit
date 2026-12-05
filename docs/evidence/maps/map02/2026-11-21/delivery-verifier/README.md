# Post-publication delivery verifier — local preparation

2026-11-21: **fixture validation passed; live delivery has not been tested.**
No archives were uploaded, public candidate URLs contacted, release gates
changed or production catalog entries added.

The new `scripts/validate_map02_delivery.py` checks a future approved URL against
its exact local candidate:

- Local size/SHA-256 before contacting the host.
- HEAD 200, exact length, Accept-Ranges, ETag and identity content encoding.
- Origin-aware CORS on HEAD, range GET and full GET, including the configured
  exposed range/length/validator headers. `*` or the explicit project origin is
  accepted; an explicit origin also requires Vary: Origin.
- Three 206 ranges: PMTiles header, middle and tail. Exact Content-Range,
  Content-Length, stable ETag and byte-for-byte comparison with the local file.
- Streamed full GET with exact size and SHA-256. Unexpected compression and
  redirects are rejected. Body reading is bounded by the declared size, plus
  at most one read chunk; the CLI caps each package at 100,000,000 bytes.

CLI networking requires both `--confirm-approved-publication` and all required
and additional declared release gates set to boolean true. It accepts only
HTTPS URLs on `maps.offlinklabs.com`, matching the plan object key. Redirects,
proxy environment variables and implicit credentials are not used. Gate booleans
and the confirmation flag do not authenticate counsel's decision: an operator
must first review and record the actual approval evidence.

## Local checks performed

`python3 -m unittest tests.test_map02_delivery tests.test_map02_m1_package
 tests.test_map02_release tests.test_map_packages -q`: **41 tests passed**.

The delivery tests use `httpx.MockTransport`; no socket/server is needed:

| Scenario | Expected and observed |
| --- | --- |
| Correct HEAD, 3 ranges and full GET | Pass; exact data returned |
| Missing CORS | Rejected |
| Incorrect Content-Range | Rejected |
| Ignored Range / 200 instead of 206 | Rejected |
| Changed ETag | Rejected |
| Unexpected compression | Rejected |
| Corrupted response bytes | Rejected |
| Redirect | Rejected |
| Wrong local archive identity | Rejected before any request |
| Open release gates | CLI rejected before creating HTTP client |
| No publication confirmation flag | CLI rejected before creating HTTP client |

The CLI was also invoked against the current real release plan and returned
exit 2: “Release gates remain open; no network checks performed.” This is the
intended current behavior, not a delivery pass.

## What this cannot establish locally

The fixtures do not verify Cloudflare behavior, DNS/TLS, browser CORS enforcement,
public caching, a production download/install, source-notice accessibility or
legal compliance. Those checks remain for the approved publication stage. Run
the trusted app's browser install against the public catalog after transport
verification; keep licensing and device gates independently evidenced.
