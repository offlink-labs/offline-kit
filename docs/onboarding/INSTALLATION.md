# Installation and resume

Use the named release bundle and compare its SHA-256 with the published release checksum before extraction. See [Getting started](../../GETTING_STARTED.md) for the canonical commands and first-use exercise.

From the extracted kit directory on a compatible drive:
```sh
bash bootstrap.sh plan
bash bootstrap.sh storage-check
bash bootstrap.sh setup-online
make doctor
bash scripts/serve_ui_offline.sh
```

Leave the launcher running. On the same Mac, open the loopback URL printed in Terminal to enter the app directly. Complete online setup before library, content or indexing Make targets. Optional content is not required for setup; review its plan before downloading.

If setup stops, fix the reported problem, return to the same checkout and rerun setup-online. Do not erase the drive or remove downloaded models to retry. Existing tools and completed models should be reused; interrupted download/resume behavior must be verified for each release. See [installation recovery](RECOVERY.md).
