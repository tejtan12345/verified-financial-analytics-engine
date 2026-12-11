# ADR-001: Keep deterministic financial extraction frozen

Status: accepted.

The original numeric parser was tuned against 17 direct-metric examples. Rewriting its row patterns after inspecting new benchmark errors would invalidate the holdout. The evaluation therefore hashes the parser, supporting arithmetic, retrieval code, holdout manifest and upgraded pipeline before running.

Trade-off: the frozen parser cannot answer most open-ended narrative questions or unsupported multi-year metrics. It must abstain rather than extrapolate a financial amount. Future changes require a new version and a new untouched evaluation set.
