# Qdrant blog series

Each post in the series completes the sentence "Qdrant is a ___ engine." The last post, "Putting it all together," ties the parts into "Qdrant is a Search Engine."

## Posts

1. **Storage Engine**: published 2026-11-16 ([post](blogs/qdrant-is-a-storage-engine.html)). Dimensions, distance, quantization, payload types, and strict mode.
2. **Distribution Engine**: published 2026-12-29 ([post](blogs/qdrant-is-a-distribution-engine.html)). Shards, nodes, replicas, Raft, and the trade-offs, with a cluster to break and fix.
3. **Semantic Engine**: finding things by what they mean, on 48,606 recipes, with a small demo. What meaning is good at, and then where it stops: "without", exact words, and questions that have no answer.
4. **Lexical Engine**: finding the exact words people type, on the same 48,606 recipes, with a small demo. What words are good at (names, codes, and rare ingredients), and then where they stop: people who use other words than the recipe.
5. **Hybrid Engine**: meaning and words together, with a small demo. It shows that each one covers the other's gaps. How to build the whole thing is left for the next post.
6. **Recipe Search**: the full demo, in the [demos repo](https://github.com/sachinfrayne/demos). Meaning, words, both together, and rules found in a plain sentence ("dinner without meat"), with Python and a web page, solving every problem the three posts before it left open.
7. **Compression Engine**: quantization and TurboQuant trade-offs.
8. **Relevance Engine**: scoring, fusion, and reranking.
9. **Vector Engine**: dense, sparse, and multivector overview.
10. **Faceting Engine**: counts and grouped results from payload fields.
11. **Retrieval Engine**: feeding search results into RAG pipelines.
12. **Recommendation Engine**: recommend and discover queries from examples.
13. **Filter Engine**: payload indexes, filter performance, and strict mode.
14. **Ranking Engine**: fusion and reranking results.
15. **Cloud Engine**: running managed Qdrant clusters, including built-in inference.
16. **Deployment Engine**: the operating models: Managed Cloud, Hybrid Cloud, Private Cloud, and open source. Serverless to be added once it is confirmed.
17. **Operations Engine**: snapshots, monitoring, upgrades, and access control.
18. **Multitenant Engine**: keeping many users' data separate in one collection or cluster.
19. **Search Engine**: closing post, putting it all together.

Posts 3 to 6 are one story in four parts, all on recipes. Each post links to its own demo: `guides/semantic-recipes`, `guides/lexical-recipes`, and `guides/hybrid-recipes` each open a search page with one command, and the full one lives in the demos repo.

Order after post 6 is not fixed yet.

## Deep dives

Each engine post gets a follow-up deep dive that goes further into the same part.

- **Storage Engine**: how segments, the write-ahead log, and the optimizer decide what your writes cost.
- **Distribution Engine**: sharding, replication, and what happens to a point during a node failure.
- **Semantic Engine**: how embedding models place words in space, and how to test whether a model fits your data.
- **Lexical Engine**: how text becomes tokens, how BM25 scores them, and what stemming, stop words, and language settings change.
- **Hybrid Engine**: running dense and sparse search together, and how the results are merged.
- **Compression Engine**: when each quantization setting is worth its recall cost, measured on your own data.
- **Relevance Engine**: how fusion and reranking combine rankings, and how to tell when a change helped.
- **Vector Engine**: dense, sparse, and multivector search side by side, with the cost of each.
- **Faceting Engine**: counts and grouped results from payload fields, and how the indexes support them.
- **Retrieval Engine**: feeding Qdrant results into a RAG pipeline, and what to measure in retrieval quality.
- **Recommendation Engine**: the recommend and discover APIs, with examples of when each one fits.
- **Filter Engine**: payload index choices, filter cost, and tuning the query planner.
- **Ranking Engine**: fusion methods and reranking models, with latency trade-offs.
- **Cloud Engine**: running a managed cluster day to day, from inference to scaling.
- **Deployment Engine**: choosing between Managed, Hybrid, Private Cloud, and open source for a team.
- **Operations Engine**: snapshots, monitoring, upgrades, and access control for a self-hosted cluster.
- **Multitenant Engine**: separating tenants with shard keys versus payload filters, with the trade-offs.

## Other ideas

Posts outside the Qdrant series.

- **Do you even English**: two people can both speak English and still misunderstand each other, as if they spoke different languages. When one speaks English and the other Spanish, we expect it. The post makes the case that we should expect it between two English speakers too. It needs two or three real examples from life or work first ([issue 3](https://github.com/sachinfrayne/sachinfrayne.com/issues/3)).
- **Right answer, wrong document**: a search can match brute force perfectly and still miss what people were looking for. Brute force only shows what the model thinks is closest. The post compares many embedding models on real questions with answers marked by experts. It needs the jingra embedding benchmark first.
- **Better, or just lucky?**: you changed something and the score went up by two points. With 50 test questions, that can be chance. The post shows how to tell with a few lines of code, and how many questions you need. It uses the results of the same benchmark, and it helps with every engine post that says "test it on your own questions".
