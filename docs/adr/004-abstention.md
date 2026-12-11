# ADR-004: One retry and explicit non-answer

Status: accepted.

The retrieval threshold is fixed before evaluation. Low cross-encoder scores, extraction misses or invalid citations trigger at most one query reformulation. After the retry the engine returns INSUFFICIENT_EVIDENCE. A valid citation index does not prove semantic entailment; generated text is labeled cited_unverified.

Trade-off: conservative abstention reduces coverage. Strict exact-match false-answer rate is reported as a proxy, not as a validated hallucination detector. A later independent evidence-level judge is necessary.
