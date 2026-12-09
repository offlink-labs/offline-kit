import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from compare_grounded_models import target_hardware

class HardwareGateTests(unittest.TestCase):
    def test_only_exact_target_is_accepted(self):
        self.assertTrue(target_hardware('Apple M1',8*1024**3))
        for chip,ram in [('Apple M5',24),('Apple M1',16),('Apple M1 Pro',8)]:
            self.assertFalse(target_hardware(chip,ram*1024**3))

if __name__=='__main__':unittest.main()
