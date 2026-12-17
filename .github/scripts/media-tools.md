# Intel macOS CI media utilities

The offline checks use the exact `ffmpeg-darwin-x64.gz` and
`ffprobe-darwin-x64.gz` assets from
[ffmpeg-static release b6.1.1](https://github.com/eugeneware/ffmpeg-static/releases/tag/b6.1.1).
The installer pins both compressed and decompressed byte counts and SHA-256
values from the GitHub release asset metadata. Both exact downloads and
uncompressed checksums were independently checked on 2026-12-16; static `lipo`
inspection confirmed x86_64. Local validation did not execute these binaries.

The publisher's Darwin README identifies Evermeet as the Intel source and
mentions 8.0 despite the b6.1.1 release label. Neither label establishes the
executable version: CI logs each executable's actual `-version`, requires the
versions to match, and runs the unchanged real-media fixture suite (including
MP3, AAC, FLAC, Opus, Vorbis, artwork and encrypted AAC fixture handling).
Publisher hashes establish exact asset identity, not code-signing assurance.

These are CI-only test dependencies in a fresh private `RUNNER_TEMP` directory.
The installer and this note live outside the setup bundle's packaging inputs;
the downloaded executables are never added to the repository or kit payload.
The publisher's `ffmpeg-darwin-x64.LICENSE` describes optional LGPL/GPL build
components; this change makes no blanket LGPL or redistribution-clearance claim.
RC2's frozen candidate, licensing HOLD, deferred acceptance gates and unset
release approval are unaffected. This is not release authorization.

The previous vendor returned HTTP 429 with a long `Retry-After`, which curl's
built-in retry handling allowed to consume the entire 15-minute job. Each new
attempt disables built-in retries, has a 60-second transfer deadline and a
65-second process deadline, and caps the compressed file size. At most three
attempts use fixed 1- and 2-second delays, independent of server retry headers.
Decompression has an exact output-size bound. Both assets must pass hashes and
Intel architecture checks before either runs; PATH is published only after
both version checks succeed. There is no fallback to unverified tools and no
media-test skip.
