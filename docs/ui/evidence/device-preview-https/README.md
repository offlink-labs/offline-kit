# HTTPS device-preview test results

Date: 2026-11-18 (America/New_York). Tested the authenticated synthetic HTTPS
preview of responsive commit 9db6df9. No real content actions or downloads.

Environment: installed Chromium using Playwright mobile/touch emulation.
These are not physical iPhone/iPad or Safari results. WebKit was not installed;
no browser dependencies were downloaded.

- [P1](p1.json): 16/16 viewport/text combinations passed; all-tab navigation,
  status, Chat history/focus, draft retention and a short-viewport keyboard proxy.
- [P2](p2.json): 14/14 combinations passed; Library/Search details and Back,
  filters/selection/focus/scroll retention, Download Choose/Review, failure/retry,
  pending-read cancellation, direct pack handoff, resizing, canceled confirmation,
  empty and unavailable states. No page errors or external requests were observed.
- [Touch](touch.json): touch-based navigation, item/back and pack/review/back passed;
  Chat draft survived six orientation/window transitions (844×390, 390×844,
  820×1180, 1180×820, 600×1024 and 400×1024).

P1/P2 scripts were temporary adaptations of the committed validation scripts:
exact preview origin allowlisted, HTTP credentials loaded from a local private
file, mobile/touch context enabled. The first P2 run flagged a scroll mismatch
because the browser scrolled the control after the test's initial measurement.
The final test captured scroll at the actual selection click, matching what the
app saves; all return positions then passed. No application changes were needed.
Credentials are intentionally excluded from this evidence.

Still pending on physical devices: iOS/iPadOS Safari software keyboard,
address-bar resizing, safe-area cutouts, actual Split View and VoiceOver.
The short-height and narrow-window tests are proxies, not acceptance of those
platform behaviors. Browser 200% zoom was not tested; the app's 200% text setting was.
