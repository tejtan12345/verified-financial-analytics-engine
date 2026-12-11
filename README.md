# Verified Financial Analytics Engine (V4) — GenAI, LLMs & Financial RAG

**Current release:** a Python financial statement analytics and evidence-constrained numerical reasoning engine. Two distinct workflows support deterministic metrics from indexed annual filings and LLM-generated arithmetic programs over supplied financial tables/text. Research software, not financial advice.

[![CI](https://github.com/tejtan12345/verified-financial-analytics-engine/actions/workflows/ci.yml/badge.svg)](https://github.com/tejtan12345/verified-financial-analytics-engine/actions)

**43/60 exact** | **95.3% evidence recall** | **294.9 cached requests/sec** | **36/36 CI tests passed**

**Technology stack:** Python · Generative AI (GenAI) · Large Language Models (LLMs) · Retrieval-Augmented Generation (RAG) · Agentic AI tool use · Qwen3-4B · third-party QLoRA/PEFT adapter · BM25 · FAISS · semantic search · MiniLM cross-encoder reranking · ONNX Runtime · llama.cpp/GGUF · deterministic program execution · FastAPI · Pydantic · SQLite · PyMuPDF · Streamlit · Docker · GitHub Actions.

**Engineering focus:** financial NLP, grounded numerical reasoning, hybrid retrieval (historical RAG lane), LLM evaluation, model ablation, evidence provenance, abstention, API caching, and reproducible benchmarks.

[Immutable v4.0.0 release](https://github.com/tejtan12345/verified-financial-analytics-engine/releases/tag/v4.0.0) · [Verified CI run](https://github.com/tejtan12345/verified-financial-analytics-engine/actions/runs/48726702055)

```mermaid
flowchart LR
  PDF[Annual filing PDFs] --> Parse[PyMuPDF statement parsing]
  Parse --> SQL[(SQLite typed facts)]
  SQL --> Metrics[Deterministic metric formulas]
  PDF --> Legacy[Historical V1-V3 BM25 / FAISS]
  Legacy --> LegacyRag[Historical narrative RAG]
  Data[FinQA / user supplied table and text] --> Rank[Lexical IDF + ONNX cross encoder]
  Rank --> Model[Qwen3-4B + third-party QLoRA]
  Model --> DSL[Bounded arithmetic program]
  DSL --> Gate{Validate operands / syntax}
  Gate -->|Valid| Executor[Python executor + provenance]
  Gate -->|Invalid| Abstain[Abstain]
  Metrics --> API[FastAPI / SQLite cache]
  Executor --> API
  Abstain --> API
  API --> UI[Streamlit]
```

This diagram distinguishes the historical PDF hybrid RAG lane from V4's supplied-document FinQA reasoning lane. The latter is not a full PDF retrieval benchmark.

| Version | Evaluation scope | Measured outcome | Engineering lesson |
|---|---|---|---|
| V1 | 17 tuned FinanceBench numeric cases | 16/17 extraction; 14/17 model routing replay | Deterministic parsing works in narrow scope |
| V2 | 50 frozen general FinanceBench questions | 0/50 exact; 49 abstentions | General QA and retrieval remained inadequate |
| V3 | 23 question-disjoint fresh FinanceBench questions | 4/23 grounded correct (17.4%) | Narrative generation still unreliable |
| V4 | 60 FinQA adapter-heldout questions, supplied table/text | 43/60 exact; 44/60 normalized (73.3%); 95.3% source recall | Pivot to verified programs with known document context |

These are different tasks/splits, not a same-dataset accuracy uplift; the matched model ablation below is the controlled comparison.

## V4 results (actual local execution)

| Test | Result |
|---|---:|
| FinQA company-split heldout subset, strict execution | 43/60 (71.7%) |
| FinQA secondary normalized numerical score | 44/60 (73.3%) |
| Answered / abstained | 54/60 / 6/60 |
| Mean annotated-source recall | 95.3% |
| All annotated sources available | 54/60 (90%) |
| Median FinQA query wall time | 6.28 s |
| Historical FinanceBench numeric development replay | 16/17 (94.1%) |
| Indexed statement facts / filings | 3,812 / 16 |
| Cached local API load, 16 concurrent workers | 300/300 HTTP successes; 294.9 req/s |
| Cached local API client p50 / p95 / p99 | 51.57 / 66.81 / 75.22 ms |
| Local unit and API tests | 36/36 |

FinQA results are from supplied tables and retrieved surrounding prose, not arbitrary PDF search. We selected 60 items using a deterministic hash from the 460 official test items assigned to the adapter author's company-heldout test split; 638 official test items belonged to the adapter fit split and 49 to its dev split and were excluded. Gold evidence indices, programs and answers were not sent to the model. The strict metric compares executed numerical answers at five decimal places (or yes/no); the secondary score allows documented tolerance/ratio normalization. These are custom subset metrics, not an official leaderboard score. Adapter pretraining contamination cannot be ruled out. 11 answers were strictly incorrect and six abstained; arithmetic/provenance validation does not ensure the semantic choice of operands. The original FinanceBench 17-case result is tuned development replay, not independent performance. The earlier general QA failures remain documented below.

### Matched model ablation (pre-registered first 20 holdout IDs)

| Same 20 items, same prompt, table/text retrieval and executor | Base Qwen3-4B | Qwen3-4B + financial LoRA |
|---|---:|---:|
| Strict execution accuracy | 0/20 | 12/20 (60%) |
| Secondary normalized score | 0/20 | 12/20 (60%) |
| Answered | 0/20 | 16/20 |
| Abstained | 20/20 | 4/20 |

The base model frequently generated malformed or unsupported DSL operations and therefore safely abstained. This comparison isolates the adapter under a fixed program-generation interface, not the base model's general arithmetic ability. See [finqa-base-ablation-results.json](benchmarks/finqa-base-ablation-results.json) and `finqa-ablation-manifest.json`. To replicate, restart the same llama.cpp server without `--lora`, then rerun the evaluation using `finqa-ablation-manifest.json` and a separate output/database.

## Architecture and capabilities

- PDF → typed signed statement cells → issuer/period/statement checks → SQLite → deterministic formula → source page references. The prepared database contains 3,812 cells across 16 filings. The API exposes 35 metric names; not all have been benchmarked.
- Supplied table/text → lexical IDF ranking and MiniLM cross-encoder → Qwen3-4B + third-party finance LoRA → bounded whitelist arithmetic program → operand/source validation → execution trace or abstention. No free-form model-generated numeric answer is trusted.
- FastAPI endpoints `/health`, `/documents`, `/metrics`, `/metric`, `/query`, `/reason`; read-only statement storage, SQLite query cache, structured latency logs, Streamlit dashboard. Actual local API and dashboard smoke tests are saved. The load test measures cached metric requests, not LLM throughput.
- Docker/Compose configuration is supplied; container execution and cloud deployment have not been verified. The GitHub Actions workflow checks unit/API tests, benchmark source locks, and Python compilation; see the CI badge for the latest status.

## Run V4

Build the prepared SQLite statements database using `python scripts/download_assets.py --financebench` (downloads pinned public PDFs and builds the database). The deterministic metric API does not need model weights. No raw filings, model weights, or database blobs are tracked. From the project directory in PowerShell:

```powershell
python -m pip install -r requirements-v4.txt
$env:STATEMENT_DB = "$PWD/data/statements.sqlite"
$env:ANALYTICS_CACHE = "$PWD/analytics-cache.sqlite"
python -m uvicorn api_v4:app --host 127.0.0.1 --port 8000
# In another terminal:
python -m streamlit run app_v4.py
```

To reproduce the live FinQA evaluation, download pinned files using `python scripts/download_assets.py --finqa --models --base-model`, and obtain the MiniLM reranker tokenizer and quantized ONNX file as described in the historical model-assets section below. Install `gguf` separately to run the conversion. Convert the adapter with `python convert_finqa_adapter.py --adapter assets/adapter --base assets/Qwen3-4B-Q4_K_M.gguf --output assets/finance-lora.gguf`. Launch llama.cpp with the quantized base and `--lora assets/finance-lora.gguf --port 8094 -c 4096 -np 1 -t 8 --reasoning off`. Configure `MODEL_URL=http://127.0.0.1:8094/v1` and `RERANKER_DIR` for the `/reason` endpoint. Evaluation:

```sh
python finqa_adapter_eval.py --dataset assets/finqa/test.json --assignments adapter-training-split.json --split test --reranker models/reranker --manifest finqa-holdout-manifest.json --lock finqa-lock.json --database finqa-reproduced.sqlite --output finqa-reproduced.json
python -m unittest discover -s tests -v
```

Do not regenerate frozen manifests/locks. Results: [finqa-holdout-results.json](benchmarks/finqa-holdout-results.json), [statement-final.json](benchmarks/statement-final.json), [load-results-v4.json](benchmarks/load-results-v4.json), [api-v4-live.json](benchmarks/api-v4-live.json), [ui-v4-smoke.json](benchmarks/ui-v4-smoke.json). The result JSON contains per-question predictions, traces, references, gold answers and scoring. Model weights are not bundled.

## Attribution and limits

- [FinQA](https://github.com/czyssrs/FinQA), Chen et al. (2021), MIT, pinned revision `0f16e2867befa6840783e58be38c9efb9229d742`; license in `FINQA_LICENSE.txt`.
- [Finance-specialized QLoRA](https://huggingface.co/sudiptoHaldar/qwen3-4b-finqa-program-qlora), sudiptoHaldar, pinned revision `789ee8536389db3f11402e787dacd068798b0fe4`; author license in `ADAPTER_LICENSE.txt`. This is a third-party pretrained adapter, not trained by this project. We converted it to a compatible GGUF and evaluated our own retrieval/execution pipeline. The original author split manifest is bundled for auditability. Adapter safetensors SHA-256: `a8c9561b4fc6e560a53d5104c0118e5d088fcfbb579b57b8bfb24714c559902b`; converted GGUF SHA-256: `f4d7cbe568bdd9df112851598cedfed8052ef250e5093683a52aa64871303ebe`.
- [Qwen3-4B-GGUF](https://huggingface.co/Qwen/Qwen3-4B-GGUF), pinned revision `bc640142c66e1fdd12af0bd68f40445458f3869b`, quantized base SHA-256 `7485fe6f11af29433bc51cab58009521f205840f5b4ae3a32fa7f92e8534fdf5`.
- General financial narrative QA remains unreliable, and deployment needs authentication, authorization, monitoring, abuse controls, and validation beyond this local research prototype.

---

# Historical development (V1–V3)
# Financial Intelligence & Agentic RAG

Research prototype for grounded financial question answering on real company annual filings. It combines PDF extraction, lexical/dense retrieval, cross-encoder reranking, a local LLM, and deterministic financial calculations. **This is not a validated financial advisory system.**

## Architecture

```mermaid
flowchart LR
    A[Annual filing PDFs] --> B[Layout-aware text extraction]
    B --> C[Page and chunk indexes]
    C --> D[BM25 / MiniLM / FAISS]
    D --> E[Cross-encoder rerank]
    Q[Question] --> R[Constrained model tool router]
    R --> F[Financial statement parser]
    R --> E
    F --> G[Validated fiscal-year column and arithmetic]
    E --> H[Grounded generation or abstain]
    G --> I[Answer plus document/page/evidence]
    H --> I
```

## Measured results

Evaluation used the public FinanceBench sample, pinned to GitHub commit cc39aeb4afdf33909ee1412188bf89035950c2eb. The filing name is supplied (known-document evaluation). No gold answer or annotated gold page was used in model prompts or retrieval. The experiments are exploratory; rule changes were informed by reviewing mistakes, so the final numeric numbers are **not independent held-out results**.

### Focused financial metric extraction

Fixed question-type selection covered 17 of 50 metrics-generated questions, from 16 annual filings, 2,473 nonempty PDF pages. The other 33 metrics questions are unsupported and not claimed as successes.

| Metric | Initial deterministic parser | Revised parser | Live model router + extraction replay |
|---|---:|---:|---:|
| Correct / all 17 | 11/17 (64.7%) | 16/17 (94.1%) | 14/17 (82.4%) |
| Answered | 13/17 | 17/17 | 15/17 |
| Model calls | 0 | 0 | 17 |
| Correct tool route | N/A | N/A | 15/17 (88.2%) |
| Median routing latency | N/A | N/A | 1.05 s |

The live model was Qwen2.5-3B-Instruct Q4_K_M. Its 17 real classifications used 2,993 total tokens. The benchmark replays deterministic extraction outputs from real PDFs after a route agreement gate. It does **not** measure live full-pipeline latency. A separate real end-to-end FastAPI smoke check parsed Amazon's full 2019 filing (83 pages), routed to net income, returned USD 11,588 million from PDF page 38, and produced HTTP 200 (model routing 0.80s).

The numeric scoring rule is relative tolerance 0.5% or absolute 0.015 in requested units, whichever is larger. PepsiCo capex was extracted as 4.625 billion vs reference 4.60 billion and is counted wrong under this rule. The two routing errors were confusing current assets/liabilities with total assets.

### General RAG experiment (21 questions; 3 companies; 570 nonempty pages)

| Retrieval | Gold-page Hit@3 | Hit@10 | Recall@10 |
|---|---:|---:|---:|
| Page BM25 | 23.8% | 33.3% | 33.3% |
| Page dense FAISS | 33.3% | 47.6% | 47.6% |
| Page hybrid RRF | 23.8% | 38.1% | 38.1% |
| Chunk hybrid (2,235 chunks) | 19.0% | 52.4% | 49.2% |
| Chunk cross-encoder reranking | 28.6% | 42.9% | 42.9% |

The cross-encoder did not improve Hit@10 on this subset. Finance-aware BM25 query expansion improved overall Hit@10 from 33.3% to 38.1%, but worsened retrieval on the two companies not used to develop the rules.

| Live generation | Qwen2.5-Coder-1.5B | Qwen2.5-3B-Instruct |
|---|---:|---:|
| Questions | 21 | 21 |
| Gold-page hit in supplied context | 5/21 | 10/21 |
| Literal normalized exact match | 0/21 | 0/21 |
| Abstentions | 9/21 | 17/21 |
| Median generation latency | 18.22s | 28.02s |
| Total prompt+completion tokens | 54,025 | 42,381 |

The stronger model was combined with multi-retriever context selection and shorter excerpts, so this is not an isolated model ablation. Literal exact-match is not a valid semantic metric for narrative answers, but reviewing predictions exposes hallucinations, truncation and many missed answers. General free-form QA is **not reliable yet**.

### Tool examples

- AMD FY2022 quick ratio: (4,835 + 1,020 + 4,126 + 2) / 6,369 = 1.5674, matches reference 1.57. Model selected the constrained formula tool in a live smoke test.
- AMD FY2022 cash flow: operating 3,565; investing 1,999; financing -3,264 (USD millions), correctly selects operating.
- The open-ended JSON calculator-planning smoke test failed parsing and abstained; this is retained in agent-smoke-results.json.

## Run and reproduce

Python 3.12+ recommended. The actual runs used Python 3.14.5, PyMuPDF 2.2, NumPy 2.5.5, ONNX Runtime 1.32.0, tokenizers 0.23.3, FAISS CPU 1.16.0, requests 2.34.2. Local inference used llama.cpp with 4 CPU threads and an 8192-token context.

```sh
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
python download_data.py data/financebench
python financial_rag.py --data data/financebench --embeddings models/minilm --url http://127.0.0.1:8091/v1 --output results-reproduced.json
python rerank_experiment.py --data data/financebench --embeddings models/minilm --reranker models/reranker --output rerank-reproduced.json
python retrieval_experiment.py --data data/financebench --output expanded-reproduced.json
python improved_run.py --data data/financebench --baseline results-reproduced.json --rerank rerank-reproduced.json --output improved-reproduced.json
python numeric_benchmark.py --questions data/financebench/questions.jsonl --data data/numeric --output numeric-reproduced.json
python numeric_agent_benchmark.py --numeric numeric-reproduced.json --output numeric-agent-reproduced.json
python formula_experiment.py --data data/financebench --output formula-reproduced.json
```

Model assets are not bundled. Obtain tokenizer.json and onnx/model.onnx from sentence-transformers/all-MiniLM-L6-v2 revision 1110a243fdf4706b3f48f1d95db1a4f5529b4d41; save ONNX as model.onnx. Obtain tokenizer.json and onnx/model_quint8_avx2.onnx from cross-encoder/ms-marco-MiniLM-L-6-v2 revision 233902d25c440f23af6f7d6e94d2946bac0bee0a; rename ONNX to model.onnx. Reranker ONNX SHA-256 c80a8b34256ea453093d612e3ac48d3d965a0c0a48c7906709af8b8e28461bf9.

Use llama.cpp server with Qwen2.5-Coder-1.5B-Instruct Q4_K_M (port 8091) or Qwen2.5-3B-Instruct Q4_K_M (port 8092). The 3B model revision is 7dabda4d13d513e3e842b20f0d435c732f172cbe, SHA-256 626b4a6678b86442240e33df819e00132d3ba7dddfe1cdc4fbb18e0a9615c62d.

### Local API and dashboard

Set FINANCE_PDFS to a folder of downloaded PDF filings, MINILM_DIR to the embedding model path, MODEL_URL to the local model endpoint (default 8092). Run:

```sh
uvicorn api:app --host 127.0.0.1
streamlit run app.py
```

Choose a filing and ask a supported metric question. The /agent endpoint routes supported numeric metrics through a constrained live model and executes deterministic parsing only when the route agrees with the supported metric. Formula routes can use deterministic arithmetic directly; other questions use the bounded experimental model planner. No arbitrary code or SQL execution. An API smoke test verifies actual model routing and extraction. The UI source exists but was not visually tested. No hosted deployment, Redis, PostgreSQL, LangGraph, OCR or cloud integration is claimed.

## Tests and results

13 local unit/API tests passed. GitHub Actions workflow is included but has not been run (this is a local deliverable). Result JSON files preserve raw traces, including failed experiments. numeric-initial.json, numeric-results.json and numeric-v3.json preserve each numeric parser iteration; numeric-agent-results.json is the live router replay using numeric-v3.json. The original baseline and improved generation traces are results.json and improved-results.json.

## Attribution and license

FinanceBench: Islam et al., *FinanceBench: A New Benchmark for Financial Question Answering* (2023), arXiv:2311.11944; https://github.com/patronus-ai/financebench. Dataset card: https://huggingface.co/datasets/PatronusAI/financebench, CC BY-NC 4.0. Benchmark question/answer records and result-derived excerpts remain attributed to their respective owners and subject to the dataset terms; this is a research/educational prototype. Source filings, full dataset and model weights are downloaded separately and are not bundled. Model licenses remain those of their publishers.

## Next steps

Expand the supported financial metric grammar, freeze rules and measure a genuinely untouched holdout, improve retrieval across multi-document queries, add independent human/LLM judging of narrative responses, validate citations and deploy only after accuracy and security testing.

---

# V2 frozen holdout upgrade (2026-12-10)

**Status:** infrastructure/retrieval upgrade implemented and tested; **general QA did not generalize and is not flagship-ready.** No further rule edits were made using these holdout results.

## Frozen evaluation protocol

- 50 eligible question IDs selected by a fixed SHA-256 ordering; excludes prior development document IDs, all previously inspected metrics-generated prompts and 3M preview examples. 73 eligible records, 50 selected.
- 31 distinct public FinanceBench PDF filings, 3,561 nonempty pages; 10,100 enriched chunks actually indexed.
- Frozen source hashes: holdout-lock.json. Selection: holdout-manifest.json. Source data revision remains cc39aeb4afdf33909ee1412188bf89035950c2eb. The benchmark stores all 50 predictions before scoring against gold evidence and answers. Public benchmark pretraining contamination remains unknown.
- The holdout has 47 open-ended RAG questions and only 3 recognized frozen arithmetic routes, unlike the 17-question numeric development subset. This is a deliberately harder different distribution, not an apples-to-apples score comparison.

### Historical tuned development set versus frozen holdout

| Metric | Tuned development (n=17) | Frozen holdout (n=50) |
|---|---:|---:|
| Known-document page BM25 Hit@10 | 9/17 (52.9%) | 29/50 (58.0%) |
| Upgraded metadata-predicted chunk RRF + rerank Hit@10, after retry | Not measured on historical dev | 35/50 (70.0%) |
| Correct document selection | Known filing supplied | 40/50 (80.0%) |
| Tool routing accuracy | 15/17 (88.2%) | 2/50 (4.0%) |
| Frozen deterministic extraction, correct document/full scan, supported cases | 16/17 (94.1%) | 0/3 (0%) |
| End-to-end QA accuracy (strict scoring) | 14/17 (82.4%, numeric tool replay) | 0/50 (0%) |
| Abstention | 2/17 (11.8%) | 49/50 (98.0%) |

Strict QA scoring is normalized literal exact match for narrative answers, and numeric tolerance for typed numerical answers. With just one non-abstention, the poor result is not merely an exact-match artifact: the answer stated zero restructuring costs whereas the benchmark reference was USD 411 million. Thus the false-answer rate was 1/50 overall (2%) and 1/1 among returned answers (100%). These are reference-based false-answer indicators, not a validated semantic hallucination classifier.

The post-run frozen extractor diagnostic (holdout-extraction-diagnostic.json) received the correct complete filing, without gold page locations, and abstained on all three eligible cases. It could not parse the two cash-flow variants or answer the multi-year ratio. This isolates a genuine extraction coverage limitation in addition to the routing bottleneck.

### Retrieval and retry outcomes

- First attempt: 32/50 (64.0%) Hit@10.
- Final attempt: 35/50 (70.0%) Hit@10; 49/50 queries retried. The 6 percentage point first-to-final lift came with extra latency.
- Among the 40 correctly selected filings, final Hit@10 was 35/40 (87.5%). Incorrect filing selection caused zero gold-page hits in ten cases.
- The prior 52.4% chunk Hit@10 came from a different 21-question development subset. It is not a valid direct comparison. The same-holdout known-document BM25 baseline achieved 58%. Target 75–85% overall Hit@10 was not met.
- Root failure: the model selected a direct metric such as net_income for most narrative questions rather than rag. It got 2/50 expected tool labels correct. The open-ended answer gate then abstained or rejected missing/invalid citations. This remains unresolved, and holdout results are retained rather than used for tuning.

### Latency measurements (milliseconds, 50 queries on CPU)

| Stage | p50 | p95 | p99 |
|---|---:|---:|---:|
| Routing | 2,812 | 3,650 | 6,107 |
| Lazy index construction | 1,483 | 39,788 | 60,404 |
| Retrieval | 28 | 78 | 98 |
| Cross-encoder reranking | 2,505 | 3,645 | 3,917 |
| Extraction / cache | 0.003 | 0.008 | 45.28 |
| Generation | 17,585 | 31,611 | 191,084 |
| Total | 30,953 | 88,485 | 197,925 |

The very low median extraction time reflects abstention/unsupported routes, not meaningful extraction throughput. Two generation calls may be made when the first response fails citation validation. Ingestion took 103.22 seconds, outside per-query timing. These are measured CPU timings with lazy indexing, not production service SLAs.

### Real cache/API benchmark

Two consecutive queries against Amazon's actual 2019 annual filing through the V2 FastAPI TestClient, live Qwen and real embedding/reranker:

| Metric | Cold | Warm |
|---|---:|---:|
| HTTP status | 200 | 200 |
| Answer (USD millions) | 11,588 | 11,588 |
| SQLite cache hit | No | Yes |
| End-to-end time | 17.54 s | 3.40 s |
| Extraction/cache stage | 19.61 ms | 3.45 ms |

The 80.6% total reduction includes both the warm in-memory FAISS index and the SQLite extraction cache; do not attribute the entire difference to SQLite. Only two requests measured. The service still routes and reranks on repeats.

## Upgraded components

- Qwen selects filing ID; validated company/year metadata is derived from it. Search is restricted to one filing.
- Metadata and section headings prefix chunks before BM25 and MiniLM embeddings; FAISS + BM25 rank fusion and top-20 cross-encoder reranking.
- Typed Pydantic quantity with signed value, multiplier, currency and unit; a separate deterministic formula endpoint takes identified operands, computes ratio/delta/percentage change/average in normalized units. Arbitrary multi-year statement-cell identification is not implemented and cannot be claimed.
- Bounded retry with accounting synonyms; explicit INSUFFICIENT_EVIDENCE; citation index gate (not entailment verification).
- SQLite extraction cache keyed on document text hash, metric, year, question/units and rule version; JSON timing logs and p50/p95/p99 benchmark report.
- FastAPI /query, /calculate, /health and Streamlit V2 dashboard source. 22 local tests passed; lightweight GitHub Actions CI configuration included, no remote CI run claimed. See docs/adr for decisions.

## Reproduce frozen V2

From the project directory, after installing dependencies and obtaining models as above:

```sh
python download_data.py data/financebench
python download_holdout.py --manifest holdout-manifest.json --data data/holdout
python holdout_eval.py --questions data/financebench/questions.jsonl --data data/holdout --embeddings models/minilm --reranker models/reranker --manifest holdout-manifest.json --lock holdout-lock.json --output holdout-reproduced.json --cache holdout-reproduced.sqlite
python -m unittest discover -s tests -v
```

The evaluator checks the frozen source hashes. Do not regenerate the lock for replication. Launch the Qwen 3B local server at port 8092. Set FINANCE_PDFS, MINILM_DIR, RERANKER_DIR, MODEL_URL, QUERY_CACHE, and run uvicorn api_v2:app --host 127.0.0.1 then streamlit run app_v2.py. No external deployment or public GitHub upload has been performed.

Raw evidence: holdout-results.json, holdout-results.json.predictions, holdout-extraction-diagnostic.json, dev-retrieval-results.json, cache-results.json, holdout-lock.json.

---

# V3 failure-focused recovery

V2 remains frozen; its 50-question score is unchanged. V3 is a separate implementation and evaluation of fixes developed after reviewing V2 errors. It is not a retest of an untouched V2 holdout.

## Changes

- Split filing selection from tool selection. Use explicit deterministic supported calculation routes; narrative questions default to RAG. Model selection is restricted to resolving filing ambiguity, not choosing arbitrary formulas.
- Added signed cash-flow subtotal variants and two-year quick-ratio comparison using consolidated balance-sheet rows. On the three V2 failed arithmetic regression cases, actual source parsing now returns the correct cash-flow categories for Nike and Best Buy and the reference trend/ratios for Amcor.
- Use Qwen3-4B Q4_K_M with reasoning disabled, structured answer + source-ID generation, and compact contiguous page excerpts retaining table lines. The application attaches the source; generated answers remain cited_unverified, since citation indices alone do not prove entailment.
- Bound FAISS dense search to a 60-chunk lexical shortlist and cross-encoder scores to the top 30 RRF candidates. This is a different retrieval algorithm from V2 and is faster to index but may lose recall.
- Preserve metadata/routing results and full source excerpts in audit traces. V3 local API and dashboard source added.

## Measured evaluation

12 regression cases (all 3 supported calculator failures and 9 narrative cases selected by deterministic hash) plus the remaining 23 eligible FinanceBench questions disjoint from the V2 50-question and original development IDs. Some fresh questions share filings with V2; this is question-disjoint, not document-disjoint. The 37-filing corpus has 4,528 nonempty pages. The V3 source and manifest were locked before predictions. Gold labels were used only after the 35 predictions, except prior V2 regression labels available during development.

| Metric | V2 same regression cases | V3 regression, n=12 | V3 fresh, n=23 |
|---|---:|---:|---:|
| Correct, evidence-supported (post-run semantic audit) | 0 | 5 (41.7%) | 4 (17.4%) |
| Answer matches reference including unsupported matches | 0 | 5 (41.7%) | 6 (26.1%) |
| Abstentions | 12 (100%) | 2 (16.7%) | 6 (26.1%) |
| Metadata correct | not compared | 10/12 (V2 replay) | 16/23 (69.6%) |
| Gold page hit | not compared | 8/12 (66.7%) | 11/23 (47.8%) |
| Literal normalized exact match | 0 | 0 | 0 |
| Median query wall time | not compared | 69.43 s | 35.08 s |

The audit is a subjective post-run assistant assessment, not independently blinded human evaluation. Criteria: essential answer and material figures align with the reference or directly supported source, correct filing, and sufficient relevant evidence. The two fresh answer-only matches lack adequate supporting evidence; they are excluded from grounded correctness. There are 10 wrong, 1 partial, 2 unsupported answer-only, 6 abstentions, and 4 grounded correct fresh answers. More responses now escape abstention, including incorrect or incomplete responses. A reduction in abstention is not a reduction in hallucination. Of 17 returned fresh answers, only 4 (23.5%) were judged grounded correct.

Examples of successful fresh cases: J&J 2022 sales-growth interpretation (1.3%), PepsiCo Q1 guidance increase rationale, J&J discontinued Consumer Health business, and Kenvue separation cash proceeds ($13.2 billion). Fresh Verizon quick-ratio calculation failed because the generic formula did not match the benchmark definition; do not claim generalized arithmetic reliability.

### Oracle evidence diagnosis

Five previously failed fresh cases were selected by fixed hash and supplied their annotated source PDF page locations (not gold answers). The 4B model answered only one correctly (AES restructuring cost zero on the correct income statement), one had a partially correct direction but wrong values, two wrong and one abstention. This is an oracle diagnostic, not a benchmark result. It demonstrates that retrieval is not the only bottleneck: arithmetic/financial interpretation remains weak even when the right evidence page is supplied.

## Tests and reproducibility

28 local unit/API tests passed; CI YAML is included but not remotely executed. V3 API and UI source are not production deployments. Original V2 hashes were verified unchanged. New lock: v3-lock.json. See v3-results.json, v3-results.json.predictions, v3-semantic-audit.json, v3-oracle-results.json.

The actual model was Qwen/Qwen3-4B-GGUF revision bc640142c66e1fdd12af0bd68f40445458f3869b, Q4_K_M SHA-256 7485fe6f11af29433bc51cab58009521f205840f5b4ae3a32fa7f92e8534fdf5. Run llama-server with port 8093, context 8192, four CPU threads, one slot, --reasoning off. Embedding and reranker weights are the same pinned assets previously documented.

```sh
python download_holdout.py --manifest holdout-manifest.json --data data/holdout
python download_holdout.py --manifest v3-manifest.json --data data/holdout
python v3_eval.py --data data/holdout --questions data/financebench/questions.jsonl --embeddings models/minilm --reranker models/reranker --output v3-reproduced.json --lock v3-lock.json
python -m unittest discover -s tests -v
```

Do not regenerate the V3 lock for replication. Run api_v3:app with the same env vars as V2, MODEL_URL=http://127.0.0.1:8093/v1, and streamlit run app_v3.py.

**Conclusion:** V3 resolves specific observed calculation defects and improves response coverage, but its fresh grounded QA accuracy is only 17.4%. This is not flagship-ready as general financial QA. The most credible next architecture is a verified, narrowly scoped financial analytics engine with explicit formulas and table/statement-cell provenance, tested on a genuinely new dataset rather than further tuning these exhausted public records. The previous numeric tool replay results remain valid as development results, not independent accuracy claims.
