# PR #21 candidate evidence · December 15, 2026 UTC

**Decision — reject distribution.** The [local matrix](matrix.json) records 15 passes and 30 deferrals across 45 checks. No exception or publisher approval was granted. The [hosted gate review](hosted-gate.md) covers the separate release and tag checks.

The tested archive was `candidate-final.tar.gz`, SHA-256 `89670a6ba26cca14993ecb0497a64747bbbabb27d16acc7e6798eb93d5f7e151`. Its [inventory](rc-inventory.json) identifies build `0b271f248d89a2ce21018fc268c70d7da7483a06` and 1,651 verified files. The merged release commit shares the same tree. The matrix uses the Alpha.4 release notes packaged with this local candidate. Neither the [published Alpha.4](../README.md) nor Alpha.5 has this archive digest. Keep the three decisions separate.

## Physical trials

| Configuration | Passed | Evidence and outstanding work |
|---|---:|---|
| A and B · M1 8 GB, macOS 14 | 0/20 | Clean installations on an APFS SSD and USB flash drive remain untested for this archive. |
| C · M5 24 GB, encrypted APFS SSD | 5/10 | [Setup excerpt](ssd/setup.log), [first index](ssd/m5-index1.log), [repeat](ssd/m5-index2.log), [verification](ssd/m5-verify.log), [online](ssd/m5-online.json), [Wi-Fi off](ssd/m5-wifi-off.json), [restricted](ssd/m5-restricted.json) and [concurrent trial](ssd/m5-concurrent.json). Recover or repeat the port collision, default browser launch, interrupted transfer, safe eject and physical unlock/reconnect checks. |
| D · M5 24 GB, APFS USB | 10/10 | [Initial trial](../m5-usb/M5-USB-acceptance.md), [physical reconnect](../m5-usb/M5-USB-final.md) and [measurements](../m5-usb/M5-USB-final.json). Cancellation covered a local model transfer. Online installer interruption remains untested. |
| Cross-device manual checks | 0/5 | Independent first setup, unsupported media rejection, controlled disconnect recovery, archive privacy and licensing review remain open. |

The SSD [cycle log](ssd/m5-cycle.log) records Wi-Fi restoration and host service survival. An early UI startup attempt failed and the restricted launcher timed out. Retests used the standard launcher for Wi-Fi off and isolated services for outbound denial. Default routes persisted on both devices with Wi-Fi off. The offline results combine the two controls. No unexpected disconnect test was performed on either working drive.

## Chat and translation

The [M5 image trial](apfs-image/M5-chat-translation.md) and USB trial both reproduced two answerable questions returning HTTP 503. The original grounded question and unsupported control passed. Both trials completed six English–Spanish translations and saved and reopened a result. The optional browser assets were staged separately. Translation quality beyond these samples is unassessed.

With only the Chat adapter from `50368f43a1a9917f0493d38436c54b2258810e7d` substituted in a fresh temporary APFS image, Chrome and local Gemma 3 1B returned Tuesday with the correct source for all three variants. The cabinet answer remained correct. The unsupported question yielded no citations. [Replay results](apfs-image/patched-chat.json) used the original synthetic file, SHA-256 `897057321d1d3d31f472411ccfe6d3c16369822a9cbfef8236ffdf03bb5c067a`, with external IPv4 and IPv6 blocked. The image was detached. Retest physical media against any new build.

The [comparative benchmark](benchmark/FINDINGS.md) covers 200 synthetic responses across five models with supplied notes. It measures model behavior separately from live retrieval. The [raw responses](benchmark/run/responses.jsonl) and [method](benchmark/README.md) support the comparison. No default was changed.

## Verification

The [original suite](final-tests.json) passed 1,541 tests. See the [advisory audit](final-audit.json), [GitHub checks](hosted.json) and the [earlier rollback exercise](rollback.json) against base ffbd0ce. The latter is historical context only. On the patched checkout, `python3 -m unittest discover -s tests -v` passed 1,543 tests. The ten separate benchmark tests passed. `bash -n bootstrap.sh`, `make plan` and `make content-plan PROFILE=starter` succeeded.

Run `shasum -a 256 -c SHA256SUMS` here to verify the evidence. The [local report](report.md) uses paths relative to this directory. The [validator output](blocked.txt) deliberately retains the blockers for unpublished links, incomplete trials and absent approvals. A hosted decision requires a fresh record for the exact tag, immutable HTTPS evidence and independent review.
