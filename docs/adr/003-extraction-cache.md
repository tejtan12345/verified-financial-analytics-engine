# ADR-003: Cache only deterministic extraction

Status: accepted.

SQLite stores successful deterministic results keyed by corpus document hash, fiscal year, metric, normalized question and frozen rule version. The question prevents unit and formula collisions. We do not cache generated prose or unsupported outcomes.

Trade-off: repeat requests still route and retrieve; the cache is conservative and does not make full query latency negligible. The local API serializes requests to protect the one-slot model server and lazy indexes. This is not a horizontally scalable deployment.
