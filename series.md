# Qdrant Blog Series

Each post completes the sentence **"Qdrant is a \_\_\_ engine."** The last one puts all the parts together: **Qdrant is a search engine.**

Every engine before that gets two posts: a main post, and later a deep dive that goes further into the same part.

**On this page:** [Published](#published) · [Next: the recipe story](#next-the-recipe-story) · [Planned](#planned) · [Other ideas](#other-ideas) · [Forwarding pages](#forwarding-pages)

## Published

| # | Engine | What it covers | Deep dive to come |
|--:|---|---|---|
| 1 | [**Storage**](blogs/qdrant-is-a-storage-engine.html)<br>2026-11-16 | Dimensions, distance, quantization, payload types, and strict mode. | How segments, the write-ahead log, and the optimizer decide what your writes cost. |
| 2 | [**Distribution**](blogs/qdrant-is-a-distribution-engine.html)<br>2026-12-29 | Shards, nodes, replicas, Raft, and the trade-offs, with a cluster to break and fix. | Sharding, replication, and what happens to a point during a node failure. |

## Next: the recipe story

Three posts that search the same 48,606 recipes. Each one has a small demo that opens a search page with one command.

### 3. Semantic Engine

Finding things by what they mean.

- **Good at:** people who describe what they want in their own words.
- **Stops at:** "without", exact words, and questions that have no answer.
- **Demo:** `guides/semantic-recipes`
- **Deep dive:** how embedding models place words in space, and how to test whether a model fits your data.

### 4. Lexical Engine

Finding the exact words people type.

- **Good at:** names, codes, and rare ingredients.
- **Stops at:** people who use other words than the recipe.
- **Demo:** `guides/lexical-recipes`
- **Deep dive:** how text becomes tokens, how BM25 scores them, and what stemming, stop words, and language settings change.

### 5. Hybrid Engine

Meaning and words together.

- **Good at:** letting each one cover the other's gaps.
- **Leaves open:** how to build the whole thing, which is the [Recipe Search](#recipe-search) post.
- **Demo:** `guides/hybrid-recipes`
- **Deep dive:** running dense and sparse search together, and how the results are merged.

## Planned

The order is not fixed yet, except that Search comes last.

| # | Engine | What it covers | Deep dive |
|--:|---|---|---|
| 6 | **Compression** | Quantization and TurboQuant trade-offs. | When each quantization setting is worth its recall cost, measured on your own data. |
| 7 | **Relevance** | Scoring, fusion, and reranking. | How fusion and reranking combine rankings, and how to tell when a change helped. |
| 8 | **Vector** | Dense, sparse, and multivector overview. | Dense, sparse, and multivector search side by side, with the cost of each. |
| 9 | **Faceting** | Counts and grouped results from payload fields. | How the indexes support counts and grouped results. |
| 10 | **Retrieval** | Feeding search results into RAG pipelines. | What to measure in retrieval quality. |
| 11 | **Recommendation** | Recommend and discover queries from examples. | The recommend and discover APIs, with examples of when each one fits. |
| 12 | **Filter** | Payload indexes, filter performance, and strict mode. | Payload index choices, filter cost, and tuning the query planner. |
| 13 | **Ranking** | Fusion and reranking results. | Fusion methods and reranking models, with latency trade-offs. |
| 14 | **Cloud** | Running managed Qdrant clusters, including built-in inference. | Running a managed cluster day to day, from inference to scaling. |
| 15 | **Deployment** | The operating models: Managed Cloud, Hybrid Cloud, Private Cloud, and open source. Serverless to be added once it is confirmed. | Choosing between Managed, Hybrid, Private Cloud, and open source for a team. |
| 16 | **Operations** | Snapshots, monitoring, upgrades, and access control. | The same four for a self-hosted cluster. |
| 17 | **Multitenant** | Keeping many users' data separate in one collection or cluster. | Separating tenants with shard keys versus payload filters, with the trade-offs. |
| 18 | **Search** | The closing post, putting it all together. | |

## Other ideas

Posts outside the Qdrant series.

### Recipe Search

The full demo, in the [demos repo](https://github.com/sachinfrayne/demos): meaning, words, both together, and rules found in a plain sentence ("dinner without meat"), with Python and a web page. It solves every problem that the Semantic, Lexical, and Hybrid posts leave open.

It comes after those three, but it is not part of the series, because it has many more parts than Qdrant.

### Do you even English

Two people can both speak English and still misunderstand each other, as if they spoke different languages. When one speaks English and the other Spanish, we expect it. The post makes the case that we should expect it between two English speakers too.

**Needs first:** two or three real examples from life or work ([issue 3](https://github.com/sachinfrayne/sachinfrayne.com/issues/3)).

### Right answer, wrong document

A search can match brute force perfectly and still miss what people were looking for, because brute force only shows what the model thinks is closest. The post compares many embedding models on real questions with answers marked by experts.

**Needs first:** the jingra embedding benchmark.

### Better, or just lucky?

You changed something and the score went up by two points. With 50 test questions, that can be chance. The post shows how to tell with a few lines of code, and how many questions you need. It helps with every engine post that says "test it on your own questions".

**Needs first:** the jingra embedding benchmark.

## Forwarding pages

Each demo is called `<topic>-search`, and `blogs/<topic>-vector.html` forwards to the first post about it. Later demos, such as painting and people, follow the same pattern.

| Address | Forwards to | Status |
|---|---|---|
| `blogs/movie-vector.html` | [Movie Search](blogs/movie-search.html) | Live |
| `blogs/recipe-vector.html` | The first Recipe Search post | Create it together with that post |
| `blogs/music-vector.html` | The first Music Search post | Create it together with that post |

Never publish a forwarding page before its post, because it would lead to a missing page.
