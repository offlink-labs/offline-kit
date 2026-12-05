# Browser codec checks

On 2026-11-25, the Apple M5 development Mac passed all 42 playback and seek trials. The hardware was a Mac17,3 with 24 GiB RAM and macOS 26.4.1. The recordings were four-second, low-volume, stereo 220 Hz tones synthesized by FFmpeg 9.0.2 on the host's temporary volume.

| Browser | Format trials | Median start | Slowest start |
| --- | ---: | ---: | ---: |
| Headless Chromium 151.0.7922.34 | 21/21 | 13.7 ms | 110.4 ms |
| Safari 26.4 | 21/21 | 132 ms | 293 ms |

Each browser ran three starts and seeks per format. The seven inputs covered AAC in ADTS, AAC in M4A, FLAC, MP3, Opus in Ogg, Vorbis in Ogg and PCM in WAV. The fixture used the production authenticated Music scan, track list and audio response routes. A test-only page assigned each audio URL to a native HTML audio element, started playback and waited for the media clock to advance. It then sought to two seconds and verified that the clock advanced beyond 2.12 seconds. Startup measures the interval from assigning a new source to receiving the `playing` event, with a running app and indexed files. Each source's SHA-256 digest matched its pre-scan value after playback.

The Chromium harness blocked non-loopback application requests and observed zero attempts. The Safari page restricted asset, media and fetch requests to its origin through Content Security Policy. System networking remained enabled. These runs measure decoder, seek and start behavior on the M5. Audible output, cold hardware startup and M1 performance require separate target-device checks.

The JSON reports include the exact codec, MIME, browser-reported support, observed duration, post-seek position, timing for each run and source digests. [Chromium results](codecs-chromium.json) · [Safari results](codecs-safari.json)

## Reproduction

Run from the checkout on macOS with FFmpeg, the web dependencies and the Playwright Chromium browser installed. Each invocation generates a new fixture library and binds an authenticated service to a temporary loopback port.

```sh
python3 tests/ui/measure_music_codecs.py --browser chromium --output /tmp/music-codecs-chromium.json
python3 tests/ui/measure_music_codecs.py --browser safari --output /tmp/music-codecs-safari.json
```

For Safari, open the printed fixture URL in Safari and select **Start playback checks**. The service stops and removes its temporary library after collecting the result.
