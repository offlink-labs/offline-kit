# System requirements

- Apple Silicon Mac, macOS 14 or newer.
- Dedicated writable external APFS volume (encrypted recommended), on a USB flash drive or external SSD. SSD is preferred for performance; flash drive performance varies.
- Working Apple Command Line Tools (Git and Make) for online setup.
- Internet for initial provisioning, including Homebrew if missing, Python 3.12, applications and model downloads. Existing dependencies are reused where possible.
- The two default models require about 2.7 GB; also budget for extracted release, Python, cache, index and chosen content. Review free capacity before setup and each optional pack.
- Keep enough memory for inference; avoid simultaneous loaded models on an 8 GB Mac.

Run `bash bootstrap.sh plan` from the extracted kit. Resolve any failures before installation. See [storage compatibility](STORAGE_COMPATIBILITY.md) and [installation](INSTALLATION.md).
