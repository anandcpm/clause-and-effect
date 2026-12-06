"""The enterprise context layer: what sits between "a vector search" and "an answer you can trust".

Plain RAG ranks passages by similarity alone and trusts whatever it retrieves. Enterprise Work AI
platforms (Glean is a well-known example) wrap retrieval in a context layer:

* ranking.py    - rank by enterprise signals, not just similarity: freshness, authority,
                  document lifecycle (superseded/draft), engagement and team affinity
* guardrails.py - screen what goes in (PII, prompt injection), what the model sees (untrusted
                  passages) and what comes out (PII, grounding, legal-advice disclaimer)
* governance.py - explain why each source was allowed, record lineage, write an audit trail

Permission-aware retrieval (app/permissions) is the fourth pillar and is always on.
"""
