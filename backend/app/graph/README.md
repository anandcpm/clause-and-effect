# GraphRAG — placeholder, Phase 4

`data/seed/entities.json` already models customers, products, employees, competitors and their
relationships, and every seed document lists the `customers` and `products` it mentions.

Plan: build an entity graph (NetworkX first, a graph DB later), link chunks to entities, and for
relationship questions ("which at-risk customers use Counsel, and who owns them?") expand
retrieval along graph edges before assembling context.
