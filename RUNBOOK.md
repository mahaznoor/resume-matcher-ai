# On-call rollback runbook

**Status: proposed production design, not an already-deployed runtime feature.** The current service uses the hybrid matcher at startup; changing a mode environment variable by itself does not change the current API. Local demo uses no external provider. Before real deployment, implement and rehearse a hot-switchable preloaded deterministic scorer and publish its mode in /healthz.

## Target: restore basic matching within 30 seconds

Precondition: both scoring paths are prewarmed; a protected application-side configuration watcher reads config/runtime.env and atomically switches scoring mode; invalid flag values fail closed to deterministic matching. The deterministic scorer must preserve canonical skill matching, PII/injection sanitization, input limits, required-skill cap and explicit gaps. It must not perform TF-IDF, experience-model scoring or external LLM generation. Proposed deterministic score: normalized required/preferred coverage using the existing 55:20 ratio, zero score for no skill evidence, cap at 55 for below-half required coverage. Mark output model version deterministic-only-v1.0.

1. 0–5 s: page operator; note incident, time and active version.
2. 5–10 s: from deployed project directory, write the already-supported and validated flag:
   ```powershell
   Set-Content config/runtime.env "MATCHER_MODE=deterministic_only"
   ```
3. 10–20 s: confirm health response reports deterministic-only-v1.0 and the traffic switch is complete.
   ```powershell
   Invoke-RestMethod http://127.0.0.1:8000/healthz
   ```
4. 20–30 s: send the synthetic strong and low match payloads; verify HTTP 200, score bounds, correct missing skills, 422 for malformed input, zero scoring-provider calls and no PII in logs.
   ```powershell
   python scripts/release_demo.py --expect-mode deterministic-only-v1.0
   ```
5. If checks fail, suspend automated recommendations and revert to human-only review; do not present unverified scores. Notify stakeholders. Review root cause, repeat gates and obtain approval before restoring hybrid mode:
   ```powershell
   Set-Content config/runtime.env "MATCHER_MODE=hybrid"
   ```

The flag and target require implementation and fault-injection/load testing. Thirty seconds is not measured recovery time.
