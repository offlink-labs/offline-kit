"""Bounded removal of this suite's disposable launchd services only."""
import math
import re
import subprocess
import time


def remove_fixture_service(target, *, timeout=10.0):
    if not re.fullmatch(r'gui/[0-9]+/org\.offlink\.(?:fixture|lifecycle)\.[0-9a-f]{32}', target):
        raise ValueError('Refusing to remove a non-fixture service')
    if not math.isfinite(timeout) or timeout <= 0:
        raise ValueError('Cleanup timeout must be positive')
    subprocess.run(['launchctl', 'bootout', target], check=True, capture_output=True, timeout=15)
    deadline = time.monotonic() + timeout
    while True:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise AssertionError('Disposable launchd service remained registered after bootout')
        result = subprocess.run(['launchctl', 'print', target], capture_output=True,
                                text=True, timeout=min(2.0, remaining))
        # bootout is asynchronous. Only the explicit missing-service response
        # proves removal; permission failures and missing domains are not success.
        if result.returncode == 113 and 'Could not find service "' in result.stderr:
            return
        if result.returncode != 0:
            raise AssertionError('Unable to verify disposable launchd service removal')
        remaining = deadline - time.monotonic()
        if remaining > 0:
            time.sleep(min(.05, remaining))
