# M1 live-source validation — 2026-11-11

This is an approved, small-source validation of the downloader and local-only
follow-up commands. It is evidence for the M1 acceptance contract, not a claim
of publisher-authenticated content or 8 GB M1 validation.

## Asset and limits

- Asset: Project Gutenberg *Pride and Prejudice* plain text (`pg1342.txt`)
- Source URL: `https://www.gutenberg.org/cache/epub/1342/pg1342.txt`
- Manifest cap: 5,000,000 bytes; explicit job cap: 10,000,000 bytes
- Observed local size: 772,386 bytes
- Local SHA-256 prefix: `3f6bb9d6f78e`
- Manifest license note: Public domain in the USA; Project Gutenberg
  license/mark applies

## Results

1. The first attempt failed closed at TLS verification because the Python
   runtime did not discover a CA bundle. No payload was installed.
2. Retrying with the already-installed macOS CA bundle at `/etc/ssl/cert.pem`
   retained TLS verification and downloaded the asset within its cap.
3. `make content-verify PACK_OVERRIDE=books-classics` verified the recorded
   local hash. `make index` followed by `make index-verify` succeeded.
4. Search for `Netherfield` returned a body snippet from the downloaded book.
5. Re-running content and index verification with Python socket connections
   blocked still succeeded, demonstrating that the post-download workflow is
   local-only.

## Hardware note

The validation host was a MacBook Air with Apple M5 and 24 GB memory. It is
not the target 8 GB M1 configuration, so the latter remains a manual release
gate.
