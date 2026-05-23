from __future__ import annotations


class VerifierAgent:
    """
    Minimal critical-path verifier:
    - container return code must be zero
    - output should be non-empty
    """

    def verify(self, iteration_result: dict) -> dict:
        rc = int(iteration_result.get("returncode", 1))
        stdout = (iteration_result.get("stdout") or "").strip()
        ok = (rc == 0) and bool(stdout)
        return {
            "ok": ok,
            "checks": {
                "returncode_zero": rc == 0,
                "stdout_present": bool(stdout),
            },
        }
