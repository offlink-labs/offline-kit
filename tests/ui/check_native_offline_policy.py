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
                    str(source/'FilterDataProvider.swift'), str(source/'SessionProtocol.swift'), str(source/'SessionTransport.swift'), str(source/'ProcessAdmission.swift'), str(source/'SessionLifecycle.swift'), str(source/'HelperAdmission.swift')], check=True, timeout=90)
    binary = tmp/'policy-fixtures'
    subprocess.run([*common, str(source/'NetworkPolicy.swift'),
                    str(ROOT/'tests/native/offline_policy/main.swift'), '-o', str(binary)],
                   check=True, timeout=90)
    subprocess.run([str(binary), str(ROOT/'packages/contracts/offline-capabilities.json')], check=True, timeout=10)
    session_binary = tmp/'session-fixtures'
    subprocess.run([*common, '-D', 'OFFLINK_PROTOCOL_FIXTURES',
                    str(source/'NetworkPolicy.swift'), str(source/'SessionProtocol.swift'),
                    str(ROOT/'tests/native/session_protocol/main.swift'), '-o', str(session_binary)],
                   check=True, timeout=90)
    subprocess.run([str(session_binary), str(ROOT/'packages/contracts/offline-capabilities.json')],
                   check=True, timeout=10)
    helper_binary = tmp/'helper-fixtures'
    subprocess.run([*common, str(source/'SessionProtocol.swift'), str(source/'NetworkPolicy.swift'),
                    str(source/'HelperAdmission.swift'), str(ROOT/'tests/native/helper_admission/main.swift'),
                    '-o', str(helper_binary)], check=True, timeout=90)
    subprocess.run([str(helper_binary)], check=True, timeout=10)
print('Provider activation remains disabled; this is not native traffic qualification.')
