# M1 fresh sign-in and USB relocation retest

[SSD sign-in](SSD-FRESH-SIGN-IN.md) passed. [USB sign-in](USB-FRESH-SIGN-IN.md) initially failed after macOS reassigned the volume path and passed with manual intervention. These are the original RC.1 observations for [issue #17](https://github.com/offlink-labs/offline-kit/issues/17).

## Patched USB retest • December 15, 2026

**Automatic repair passed on the 123 GB APFS flash drive.** The retest used a separate copy of the RC.1 trial on the existing M1 8 GB host running macOS 27.2.1. All 1,665 packaged files matched the RC.1 inventory before patching. Restoring the saved absolute interpreter link and Python configuration from the previous mount reproduced the original launcher failure with exit code 1.

The only application changes on that copy were the launcher and relocation helper from this change based on release commit d79b811. The launcher repaired the environment without manual editing. The user confirmed Home opened automatically in Safari. Chrome independently opened the Brindlehaven passage, showed Tuesday and the matching supporting excerpt, and verified both cited facts and the missing-fact refusal. Control-C still printed a KeyboardInterrupt traceback after shutdown.

Moving the test folder again to a path with spaces exercised a second relocation on the USB. The launcher started in 2.67 seconds. Gemma and Qwen both answered. Search, citations, refusal and map attribution passed again. The interpreter link was relative and resolved inside the moved runtime. The Python home followed the new path. The original host service survived and the test services stopped. [Measurements and tested file hashes](usb-retest.json) identify the patched files.

The retest recreated the stale mount paths in the same login session. It did not repeat logout, physically remount the drive again or test a newly packaged release. The original sign-in reports remain historical evidence. Clean-host qualification and the final release decision remain separate.
