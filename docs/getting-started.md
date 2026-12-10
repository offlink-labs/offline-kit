# Getting started

The canonical setup and first-use instructions are in the root
[Getting Started guide](../GETTING_STARTED.md). Use that guide for fresh setup,
launch, offline search, source-grounded Chat and safe shutdown.

An already provisioned workspace can be launched with
`bash scripts/serve_ui_offline.sh` from the checkout containing `bootstrap.sh`.
Leave Terminal open and visit the printed address on the same Mac. The default launcher opens the app directly.

A clean source clone is not a complete offline installer: the compatible Python
environment, compiled UI, host tools and model weights must be provisioned first.
Never format a populated SSD as a setup shortcut.

For detailed CLI and recovery information, use the
[technical guide](../TECHNICAL_GUIDE.md). For source coverage and model behavior,
see [search](knowledge/search.md), [local chat](ai/local-chat.md), and
[troubleshooting](troubleshooting.md). These topic guides complement the canonical
setup instructions rather than maintaining another full installation procedure.
