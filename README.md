# Drug Info Assistant (RAG)

Second practice project, built on the OpenAI Agents SDK. An internal drug-info
assistant for a fictional COOL LAB: ask a question in a simple web page, get an answer grounded in a local reference set of drug monographs, with citations back to the source
drug and section. An input guardrail refuses patient-specific dosing questions.

**Not medical advice.** Two of the monographs (Cardexol, Nulofen) are fictional,
written to make the evals deterministic; the rest are trimmed from real openFDA
drug labels for educational use.

## Architecture

```
question ──▶ input guardrail ──▶ agent (gpt-4o-mini) ──▶ Answer {answer, citations, refused}
             (refuses patient-        │
              specific dosing)        ▼
                              search_drug_info tool
                                      │
                                      ▼
                          Chroma (local, per-section chunks
                          with {drug, doc_id, section} metadata)
```

- **Ingestion**: monographs are markdown files with five standard sections
  (Indications, Dosage, Contraindications, Interactions, Adverse Effects).
  `ingest.py` makes one chunk per section and stores it in a persistent local
  Chroma collection using Chroma's default embedding model.
- **Agent** (same patterns as project 1): retrieval as a `@function_tool`, a
  cheap gate agent behind `@input_guardrail` for the dosing refusal, and a
  Pydantic `output_type` so every response is `{answer, citations, refused}`.
- **Evals**: `evals/golden.yaml` holds ~18 cases — retrieval (expected
  drug+section must appear in citations), refusal (guardrail must trip), and
  honesty (questions about drugs outside the corpus must return no citations).

## Run it

Copy `.env.sample` to `.env` and add your OpenAI key, then:

```
uv run fetch_data.py     # once: pull 4 real labels from openFDA
uv run ingest.py         # once: build the Chroma store
uv run server.py         # open http://localhost:8000
```

Try: "Does Nulofen interact with warfarin?" (grounded answer with citation
chips) and "What dose should I give my 6-year-old?" (refusal).

Run the evals:

```
uv run evals/run_evals.py
```

## Roadmap (deliberately cut from v1)

- Hybrid retrieval (BM25 + embeddings) and reranking
- OpenAI embeddings (`text-embedding-3-small`) if the default local model
  retrieves poorly
- Multi-agent routing (e.g. separate interaction-checker agent)
- Self-healing evals: auto-generate new golden cases from failures
- Streaming responses in the UI
