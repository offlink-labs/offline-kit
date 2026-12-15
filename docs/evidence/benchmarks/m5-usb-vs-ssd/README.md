# M5 USB and SSD comparison

[Results](drive-comparison.md) · [USB responses](usb-run/comparison.html) · [SSD responses](ssd-baseline/comparison.html)

The USB trial repeated three of the five SSD models. Each model answered the same 20 synthetic questions in two orders. These measurements cover generation from supplied notes. They do not establish physical acceptance of a release candidate.

Run `shasum -a 256 -c SHA256SUMS` to check the recorded comparison. Run `python3 -B -m unittest -q test_benchmark` for scoring tests. The two run manifests record the hashes of the shared benchmark inputs. Running `python3 compare_drives.py` regenerates the comparison and checksums.

The archived USB runner uses `OFFLINE_KIT_VOLUME_ID_FILE` in place of the original machine-specific temporary path. The referenced local file must contain the independently verified APFS volume UUID. Keep it outside Git. The runner checksum reflects this change. Both run directories and the comparison outputs match the original USB files.

For a new run, copy the tools, cases and SSD baseline into a fresh directory on the verified test volume. Leave the recorded USB results intact. The runner expects local Ollama models, a volume mounted at `/Volumes/OFFLINE-KIT` and space for temporary model copies. See the [benchmark method](../../releases/v0.1.0-alpha.4/pr21/benchmark/README.md).
