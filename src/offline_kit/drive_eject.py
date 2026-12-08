"""Handoff to the existing guarded eject workflow, outside the SSD process."""
from pathlib import Path
import os
import shlex
import subprocess
import sys
import tempfile


def open_eject_terminal(root: Path) -> None:
    root = root.resolve()
    if sys.platform != 'darwin' or len(root.parts) < 4 or root.parts[1] != 'Volumes':
        raise ValueError('Drive ejection is available for an SSD workspace on macOS.')
    script = root / 'scripts/eject_offline.sh'
    if not script.is_file():
        raise ValueError('The safe-eject helper is unavailable on this drive.')
    # Terminal survives server shutdown and shows diskutil failures to the user.
    # Never force unmount or release unrelated app/AI helpers from this UI action.
    fd, filename = tempfile.mkstemp(prefix='offline-kit-eject-ui-', suffix='.command', dir='/private/tmp')
    try:
        with os.fdopen(fd, 'w') as output:
            output.write('#!/bin/bash\ncd /private/tmp || exit 1\n'
                         'rm -- "$0"\n'
                         'sleep 2\n'
                         f'/bin/bash {shlex.quote(str(script))} --keep-ai-helpers\n'
                         'result=$?\n'
                         'if [ "$result" -ne 0 ]; then\n'
                         '  echo "Drive remains connected. Do not unplug it. Follow the instructions above."\n'
                         'fi\nexit "$result"\n')
        os.chmod(filename, 0o700)
        subprocess.run(['/usr/bin/open', '-a', 'Terminal', filename], check=True,
                       cwd='/private/tmp', capture_output=True, timeout=15)
    except BaseException:
        Path(filename).unlink(missing_ok=True)
        raise
