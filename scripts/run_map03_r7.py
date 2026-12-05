#!/usr/bin/env python3
"""Run the shared MAP-03 acceptance procedure from the revision 7 checkout."""
from run_map03_m1_acceptance import ROOT, SSD_MOUNT, main

if __name__ == "__main__":
    if ROOT != SSD_MOUNT / "M1-maps-r7/checkout":
        raise SystemExit(f"Revision 7 requires its prepared SSD checkout; found {ROOT}.")
    raise SystemExit(main())
