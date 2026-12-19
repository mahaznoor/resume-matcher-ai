# Changelog

## v1.0.0
First educational capstone release.

- Week 1: reproducible seed-42 synthetic dataset, pinned dependencies and seven generator tests.
- Week 2: canonical taxonomy with 100 skills and 252 aliases; token-safe skill normalization.
- Week 3: config-driven hybrid ranker, freeze-checked Golden Set, offline ranking benchmarks and FastAPI service.
- Week 4: PII redaction, prompt-injection detection, grounded feedback contract, deterministic offline fallback and adversarial tests.
- Week 5: metric gates, behavioral and synthetic fairness regression tests, API contract checks and eight red-team probes.
- Week 6: consolidated release documentation, demonstration payloads and local smoke verification instructions.

### Verified before release preparation
181 passing Windows pytest tests; 8/8 red-team probes. Hybrid Precision@5 0.9500, NDCG@10 0.9991; synthetic impact ratio 1.000.

### Known limitations
Synthetic-only, small unadjudicated benchmark; no real-world hiring validation. Native PDF parsing and comprehensive multilingual matching are out of scope. Optional provider failures were tested with mocks. Production drift alerts and hot-reload rollback flag are specified but not implemented; no production deployment or remote CI result is asserted.
