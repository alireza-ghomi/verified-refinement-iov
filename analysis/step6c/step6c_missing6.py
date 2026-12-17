"""Step 6c: complete repeat 3 of arm L0 for the 6 frames lost to the API key limit (step6c_deviations.md no. 7).
Same code path as step5b_l0.main (frames are independent, one LLM call each); only the frame list and the output folder (rep3/missing6) differ.
Run with PYTHONUTF8=1."""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.argv = ["step6c_run.py"]
import step6c_run as S  # noqa: E402  (installs the invalid-output guard of deviation 4)

R, L0 = S.R, S.L0
MISSING = {50: [12, 13, 14, 15, 16, 19]}

d = HERE / "rep3" / "missing6"
d.mkdir(exist_ok=True)
R.HERE = L0.HERE = d
S.set_caps()
L0.s2.LOADS = list(MISSING)
L0.range = lambda n: MISSING[50]   # only these frames; the module otherwise runs unchanged
print("== rep 3 L0 missing 6 frames", flush=True)
L0.main()
S.set_caps()
