# M1 — Source registry and download manager acceptance

**Status:** automated acceptance tests pass; target-device disconnected-use
evidence remains pending. The implementation is merged, but M1 must not be
called fully accepted until the final physical-M1 check below is recorded.

## Automated acceptance

Run from the repository root:

```sh
python3 -m unittest discover -s tests -p 'test_library*.py' -v
```

Recorded result for this change: **36 tests passed** (30 existing downloader
unit tests and 6 local HTTP acceptance tests). The full repository suite also
passed: **481 tests**.

The downloader unit tests and local HTTP-server tests cover:

| Gate | Coverage |
| --- | --- |
| HTTP success and unknown Content-Length | Real loopback HTTP response and streamed body |
| Resume and `206` | Range request, matching validator, Content-Range and final file |
| Conditional update and `304` | Sequential install, unchanged repeat skip, modified response, then not-modified response |
| `404`, redirect, interrupted response | Local server responses; unsafe downgrade and incomplete body are rejected |
| Failed verification preserves old file | Bad publisher hash leaves the prior known-good destination intact |
| Transfer budget | Unknown-length body with a 4-byte budget reads at most 4 bytes and never publishes the partial file |

The loopback harness rewrites a fixture HTTPS URL to `127.0.0.1` so no external
host is contacted. It exercises urllib's HTTP handling and downloader behavior,
but does not establish a TLS handshake. TLS context selection remains covered by
the existing unit test; the earlier [live-source run](M1_LIVE_VALIDATION.md)
records a successful verified HTTPS download and local-only follow-up.

The streaming loop now bounds each read by the remaining job and file budgets.
For unknown-length responses, reaching the exact budget before EOF fails closed
because completion cannot be established without consuming more than the
remaining allowance.

## Remaining target-device check

The live-source validation was performed on an M5 development Mac. On the
physical 8 GB Apple M1, use the already-downloaded approved Gutenberg fixture on
the SSD; do not fetch it again for this check. Disconnect Wi-Fi, Ethernet, VPN
and tethering, then run:

```sh
make content-verify PACK_OVERRIDE=books-classics
make index-verify
make search Q=Netherfield
```

Record date, machine/chip and macOS version, the operator-confirmed disconnected
state, command results, and the verified asset hash. If the fixture is absent,
stop and record that fact rather than downloading while disconnected or
silently substituting another source. Save the result in this document or a
linked evidence record. This final run closes the remaining “machine can be
disconnected after successful download” acceptance item for the target device.
