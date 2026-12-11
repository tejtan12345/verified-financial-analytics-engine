# ADR-002: Select metadata before document retrieval

Status: accepted.

The local model selects a filing identifier from the actual corpus, producing company and year metadata derived from that identifier. We use one document-scoped index, with filing and section prefixes per passage. Sparse and dense ranks are combined by RRF; cross-encoder scoring reorders the first 20 chunks.

Trade-off: a wrong filing decision blocks retrieval even if another document has relevant evidence. The benchmark measures metadata correctness separately from end-to-end page hits. Indexing is lazy, so cold-query timings include index construction. The existing known-document BM25 baseline receives the correct filing identifier and is not directly equivalent to the metadata-predicted run.
