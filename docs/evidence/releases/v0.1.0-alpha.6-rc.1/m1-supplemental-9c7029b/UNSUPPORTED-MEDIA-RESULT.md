# Alpha.6 RC.1 unsupported-media test

December 15, 2026. A newly created 128 MB disposable disk image was formatted exFAT and mounted as `OFFLINKTEST`. The candidate `bootstrap.sh setup-online` entry point was run from a staged copy of the preflight scripts on that image. It exited 1 with `SETUP-002`, stating that APFS is required. No setup installation or application data writes began.

The three staged application files had identical SHA-256 hashes before and after, and no application files were created. The image was identified as exFAT. This is disk-image evidence for the rejection path. It does not establish behavior on a physical exFAT drive.

The unexpected-disconnect test is pending approval of the exact disposable image fault plan. A synthetic source and SQLite baseline were staged on a separate 128 MB APFS image, but no disconnect was injected and no recovery result is claimed.

Formal release approval remains subject to the remaining gates in issue #17.
