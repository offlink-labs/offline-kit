# Revision 7 operator handoff

Start with the [operator checklist](OPERATOR-CHECKLIST.md) and copy the [results index](RESULTS-INDEX.md) into each new session. The operator files match the copies in `/Volumes/OFFLINE-KIT/M1-maps-r7`. Their relative links open the checkout, package instructions and private evidence on the prepared SSD.

The [build record](preparation/build.json) identifies the tested application at commit `408e21df6dc8cdc4927aed1937306eda845aea0a`. The [checksum file](preparation/candidate.sha256) covers the staged inputs and the path-specific MAP-03 runner distributed on that SSD. Preserve those exact files for this session. The repository entry point for subsequent builds shares its implementation with the standard MAP-03 runner.

For the MAP-02 Chrome memory investigation on the 8 GB M1, download the [Codex diagnostic handoff](M1-Codex-diagnostic-handoff.md) to the Mac’s internal disk.
