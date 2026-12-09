"""Bootstrap only the backend tree shipped beside this script (use Python -I -B)."""
from pathlib import Path
import sys

if not sys.flags.isolated or not sys.dont_write_bytecode:
    raise SystemExit('Packaged startup requires the bundled Python with -I -B.')
resource_root = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(resource_root / 'src'), str(resource_root)]
from offline_kit.launcher_server import main

if __name__ == '__main__':
    main()
