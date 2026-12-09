# Checking a candidate edition

Run scripts/validate_map14.py --help for the local replay inputs.
scripts/benchmark_map14.py measures storage separately. Keep all fixture
reports and provider archives outside the release tree. A successful archive
check alone does not establish that a map is usable. Inspect streets and
labels in the running viewer, close it, deny external connections and open
the installed copy in a new browser context. Check for regional range reads
and visible detail beyond the world overview. See [pilot results](MAP_15.md).
