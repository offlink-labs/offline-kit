"""Compile the gated native adapter and run pure policy fixtures. No activation."""
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]
source = ROOT / 'tools/offline-mode/native'
with tempfile.TemporaryDirectory(prefix='offlink-native-policy-') as temporary:
    tmp = Path(temporary)
    common = ['xcrun', 'swiftc', '-module-cache-path', str(tmp/'modules')]
    subprocess.run([*common, '-typecheck', str(source/'NetworkPolicy.swift'),
                    str(source/'FilterDataProvider.swift')], check=True, timeout=90)
    binary = tmp/'policy-fixtures'
    subprocess.run([*common, str(source/'NetworkPolicy.swift'),
                    str(ROOT/'tests/native/offline_policy/main.swift'), '-o', str(binary)],
                   check=True, timeout=90)
    subprocess.run([str(binary), str(ROOT/'packages/contracts/offline-capabilities.json')], check=True, timeout=10)
print('Provider activation remains disabled; this is not native traffic qualification.')
