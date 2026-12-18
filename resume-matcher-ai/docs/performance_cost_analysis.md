# Week 4 Task 3 — Performance and Cost Analysis

## Summary

The local match endpoint completed 100 measured requests successfully. The
figures below are observations from this machine and this request payload;
they are not production or hosted-service performance claims.

The monthly costs are planning estimates supplied for this analysis, not
metered bills. The optimized estimate is stated as including VPS costs, but
the VPS price and the remaining line-item breakdown were not supplied. The
45% cache hit rate is a proposed planning assumption: this repository does
not currently implement a response cache or collect cache-hit metrics.

## Local benchmark

| Item | Result |
| --- | --- |
| Endpoint | `POST /api/v1/match` |
| Target | `http://127.0.0.1:8000` (local loopback) |
| Measured requests | 100 sequential requests |
| Warm-up | 5 successful requests, excluded from the sample |
| Payload | `examples/match_request.json`, reused for each request |
| HTTP outcomes | 100 x HTTP 200 |
| Runtime | Python 3.11.9, Windows 10 |
| Matcher version | `hybrid-v1.0` |
| Percentiles | Nearest rank: sorted sample at `ceil(p * n)` (1-based) |

| Latency measurement | p50 | p95 | p99 | Min | Max |
| --- | ---: | ---: | ---: | ---: | ---: |
| HTTP round trip (ms) | 7.070 | 28.886 | 31.228 | 2.987 | 37.049 |
| API handler `latency_ms` (ms) | 1.560 | 2.783 | 4.548 | 0.934 | 4.626 |

Round-trip times were measured with Python `time.perf_counter()` around each
HTTP request and response. They include local transport, request validation,
and response overhead. The handler values are returned by the application;
the API documents these as excluding network and validation overhead. These
are sequential measurements on a warm local process, not a concurrency,
capacity, cold-start, or hosted-VPS test. In particular, the p99 is the
100th (maximum) observation for this sample size, so treat it as a sample
statistic rather than a stable tail-latency guarantee.

The same payload was sent repeatedly, but no cache was active: the current
route recomputes the match for each call. The benchmark therefore does not
measure a cache-hit latency or substantiate a 45% hit rate.

## Monthly cost comparison

| Scenario | Estimated monthly total | Basis |
| --- | ---: | --- |
| Naive | $595.00 | Supplied planning estimate |
| Optimized | $56.35 | Supplied planning estimate; stated to include VPS costs |
| Difference | $538.65 lower | $595.00 - $56.35 |
| Reduction | 90.53% | $538.65 / $595.00 |

The $56.35 figure is an estimate, not a measured cost from this local,
CPU-only project. No external inference API or production billing integration
is present in the endpoint. The actual VPS price, request volume, and
variable service charges are not specified here, so the VPS cannot be
truthfully itemized to a dollar amount from repository evidence. For an
auditable estimate, record the VPS charge as `V` and the other optimized
charges as `$56.35 - V`; verify that the total includes the selected VPS
plan, storage, bandwidth, backups, and any paid services that apply.

A 45% cache hit rate means 45 of every 100 equivalent requests are served
from cache and 55 reach the matcher, assuming the rate applies to requests
that are actually eligible for caching. If only the variable matching charge
is affected, the estimate should be modeled as:

```text
optimized monthly cost = fixed VPS/hosting costs
                       + 0.55 * cacheable variable request costs
                       + other service costs
```

Consequently, a 45% hit rate alone does not derive $56.35 from $595. The
totals require their own traffic, per-request cost, VPS, and other-charge
assumptions. This analysis preserves the supplied totals without presenting
the hit-rate assumption as measured or as a complete explanation of the
cost reduction.

## SHA-256 cache key design

Cache only deterministic match results, not the whole HTTP response. Build a
canonical, versioned representation of the effective scoring inputs and hash
its UTF-8 bytes with SHA-256. For this endpoint those inputs are the
canonical candidate skills extracted by the matcher, candidate experience,
and the required and preferred job skills after applying the same
normalization and deduplication rules as scoring. Include the matcher/model
version, taxonomy version or digest, ranker configuration digest, and cache
schema version so that a result cannot cross scoring versions. The current
route does not use `job_title` for scoring; include it only if future scoring
logic makes it semantically relevant.

Serialize with stable key ordering, stable number representation, and fixed
JSON separators before hashing. Conceptually:

```text
canonical = stable_json({
  "cache_schema": 1,
  "model_version": "...",
  "taxonomy_digest": "...",
  "ranker_config_digest": "...",
  "candidate": {"skills": [...], "years_exp": ...},
  "job": {"required_skills": [...], "preferred_skills": [...]}
})
cache_key = SHA256(UTF8(canonical))
```

The key must reflect every input that can change the score or returned match
fields; canonicalization must match the live scoring path rather than
independently approximating it. Do not cache request-specific IDs or measured
latency. On a hit, return the cached deterministic result while generating a
fresh request ID and current request latency.

## Invalidation and privacy

- Use a bounded TTL and evict expired entries. Choose the TTL based on the
  product's freshness requirements; no TTL has been measured or configured
  in this project.
- Version keys with the cache schema, model, taxonomy, and ranker
  configuration. A change to any of these naturally makes old entries
  unreachable; expire or remove old namespaces during deployment.
- Evict affected entries when a user's data is deleted or a cache-clear
  request is honored. If cache results are user- or tenant-scoped, apply the
  same scope in authorization and key construction.
- Do not store raw resumes, job titles, or raw request bodies as cache keys,
  values, or diagnostic logs. The endpoint currently reduces resume text to
  canonical skills before scoring; cache only those effective inputs and the
  minimum result fields required.
- A plain SHA-256 digest is not encryption or anonymization. Skill profiles
  may be guessable by hashing candidate inputs. For a cache whose keys could
  be exposed, prefer HMAC-SHA-256 with a server-held secret, restrict cache
  access, encrypt cache storage and transport, keep a short retention period,
  and rotate the key secret with a key-version namespace. Never put the secret
  in source control or logs.
- Avoid cross-user or cross-tenant result disclosure: authorize cache access,
  scope entries where policy requires it, and do not assume that hashing
  makes cached match results non-sensitive. Keep telemetry aggregate and
  exclude resume text, cache keys, and identifying request content.

The current service does not yet implement these caching or retention
controls. They are design recommendations, not claims about deployed
behavior.
