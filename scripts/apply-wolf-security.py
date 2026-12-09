"""Apply reviewed security backports only to their exact stable source."""
import hashlib
from pathlib import Path
import subprocess
import sys

SOURCE = "1794ab4444981d4e03f71ab729f3a1d2cafcdf4b"
EXPECTED = {
    "src/moonlight-protocol/crypto/crypto/crypto.hpp": "662467246b45e196aa2b4dcac749b604d51d03156becfc3a343137a83c34ee4b",
    "src/moonlight-protocol/crypto/src/x509.cpp": "38501831eaa789f388f408d3c4d3f93e68cba6d61a44ce2b0bda4143000cd185",
    "src/moonlight-server/rest/endpoints.hpp": "0f91181462e6c6a6d24ead475f50e7b4321cf84f3683568e993b31c9b33cdd79",
    "src/moonlight-server/state/config.hpp": "582b4a5df8bde470344caa39bca375b90d8c9ef19a397486ffe896761d6fb958",
    "src/moonlight-server/state/data-structures.hpp": "daf72414d436df7751bcb07326247cf0dc541e032210149a8b5c0ca801fa2c87",
    "src/moonlight-server/wolf.cpp": "49ce60271f1ee35692a5d0033ba4d78215f557f02d271b1d963a17ed42b8c145",
    "tests/testMoonlight.cpp": "5625e8723c9d1873c4e1ef5a371ecd69939dd0e2629986b6eafa61e1dd838f60",
}


def apply(root, revision, *patches):
    if revision != SOURCE:
        raise ValueError("Wolf revision needs security backport review")
    for name, expected in EXPECTED.items():
        if hashlib.sha256((root / name).read_bytes()).hexdigest() != expected:
            raise ValueError("Wolf security backport source mismatch: " + name)
    for patch in patches:
        subprocess.run(["git", "apply", "--check", str(patch)], cwd=root, check=True)
        subprocess.run(["git", "apply", str(patch)], cwd=root, check=True)


if __name__ == "__main__":
    if len(sys.argv) != 4:
        raise SystemExit("usage: apply-wolf-security.py ROOT REVISION PATCH")
    apply(Path(sys.argv[1]), sys.argv[2], *(Path(arg).resolve() for arg in sys.argv[3:]))
