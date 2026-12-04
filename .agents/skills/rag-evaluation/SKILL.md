---
name: rag-evaluation
description: Evaluate retrieval quality of the Multi-Department Agentic RAG pipeline using Precision@K, Recall@K, Hit Rate@K, MRR, and nDCG@K with K=4, namespace isolation, and human-verified ground-truth chunk IDs.
---

# RAG Retrieval Evaluation Skill

Evaluate the retrieval layer (`backend/app/services/vector_store.py` and `backend/app/services/ingestion.py`) using deterministic, reproducible Information Retrieval metrics grounded in human-verified labels.

## 1. Architecture Alignment

- **Embedding Model:** `fastembed` (`BAAI/bge-small-en-v1.5`, 384 dimensions, local ONNX). Do NOT introduce PyTorch or `sentence-transformers`.
- **Vector Index:** Pinecone Serverless (`cosine` metric) with 4 strictly isolated namespaces: `it`, `hr`, `finance`, `legal`.
- **Primary Cutoff:** `K = 4` (`query_namespace(..., top_k=4)`).
- **Chunking Strategy:** `chunk_size=1200` chars, `chunk_overlap=150` chars.
- **Deterministic Vector ID Format:** `{sanitized_filename}#p{page_number}_c{chunk_index}` (1-based chunk index per PDF).
- **Audit Note on `query_namespace`:** `vector_store.query_namespace()` returns `source_file`, `page_number`, `department`, `chunk_text`, and `score`, omitting Pinecone `match.id` in the normalized dict. Evaluation harnesses must either match via `(source_file, page_number, chunk_text)` / deterministic chunk IDs or inspect raw Pinecone match IDs without breaking production callers.

## 2. Core Retrieval Metrics (K = 4 Primary)

Let $R_q$ be the non-empty set of human-verified relevant chunk IDs for query $q$, and $L_q = [d_1, d_2, \dots, d_K]$ be the top-$K$ retrieved chunk IDs ordered by descending similarity score (deduplicated per query).

1. **Precision@K:**
   $$\text{Precision@}K(q) = \frac{|L_q[:K] \cap R_q|}{K}$$
   Edge case: if $K \le 0$, raise `ValueError`; if fewer than $K$ items are returned, divide by $K$ (standard fixed-cutoff Precision@K) and record actual returned count separately.

2. **Recall@K:**
   $$\text{Recall@}K(q) = \frac{|L_q[:K] \cap R_q|}{|R_q|}$$
   Edge case: if $|R_q| = 0$ (e.g., unanswerable/out-of-context queries), exclude the query from Recall@K averages and track it separately as a negative-rejection / unanswerable case.

3. **Hit Rate@K:**
   $$\text{HitRate@}K(q) = \mathbb{I}\left(|L_q[:K] \cap R_q| > 0\right) \in \{0, 1\}$$
   Averaged across all answerable evaluation queries with $|R_q| > 0$.

4. **Mean Reciprocal Rank (MRR@K):**
   $$\text{RR}(q) = \begin{cases} \frac{1}{\text{rank}_q} & \text{if first relevant item appears at 1-based rank } \le K \\ 0 & \text{otherwise} \end{cases}$$
   $$\text{MRR} = \frac{1}{|Q|} \sum_{q \in Q} \text{RR}(q)$$

5. **Normalized Discounted Cumulative Gain (nDCG@K):**
   Supports binary ($rel_i \in \{0, 1\}$) or graded relevance ($rel_i \ge 0$):
   $$\text{DCG@}K(q) = \sum_{i=1}^{\min(K, |L_q|)} \frac{2^{rel_i} - 1}{\log_2(i + 1)}$$
   $$\text{IDCG@}K(q) = \sum_{i=1}^{\min(K, |R_q^*|)} \frac{2^{rel_i^*} - 1}{\log_2(i + 1)}$$
   $$\text{nDCG@}K(q) = \frac{\text{DCG@}K(q)}{\text{IDCG@}K(q)}$$
   Edge case: if $\text{IDCG@}K(q) = 0$, return `0.0` (do not divide by zero).

## 3. Analysis Dimensions

- **Top-K Retrieval Sensitivity:** Compare $K \in \{1, 2, 4\}$ (with $K=4$ as primary production baseline) to measure early precision vs recall ceiling within Groq's 8,000 TPM budget.
- **Embedding Retrieval Quality:** Evaluate cosine similarity separation between positive (same-department relevant) and hard-negative (same-department irrelevant / cross-department) chunks using `fastembed` (`BAAI/bge-small-en-v1.5`) when local fixtures or ingested PDFs are available.
- **Department-Wise Breakdown:** Compute every metric per namespace (`it`, `hr`, `finance`, `legal`) as well as macro-averaged across departments.
- **Chunk Relevance Evaluation:** Verify retrieved chunks actually contain the evidence span needed to answer the query, not merely keyword overlap, and check chunk boundary splits (`1200/150`).

## 4. Ground-Truth Integrity Rules

- **NEVER fabricate ground-truth relevance labels, fake PDFs, or synthetic chunk IDs disguised as production ground truth.**
- Only mark a dataset item `ground_truth_status: "human_verified"` when backed by actual inspected KB documents and human-reviewed chunk IDs.
- When actual KB PDFs are absent, use `ground_truth_status: "template_pending_kb"` or `"synthetic_fixture_test"` (for deterministic unit verification of metric math) and explicitly report the distinction in all reports and `results.json`.
