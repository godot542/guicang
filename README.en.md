# Guicang · 归藏
A local-first memory layer for long-lived personal AI agents. Evidence-linked episodes, time-versioned facts, persona-specific interpretations, contextual surfacing and an optional DSH integration. See the Chinese README for current configuration and scope.

Requires Python 3.11+ with SQLite FTS5; Node 22+ for the DSH plugin. Start with synthetic fixtures:
```bash
python examples/demo.py
python -m unittest discover -s tests -p "test_*.py"
npm test
```

Do not point the plugin at a broad or untrusted archive, or upload any persona documents, raw chats, secrets or memory databases. The initial alpha tests verify local contracts, not real-world conversation quality or autonomous model execution. Scope filtering is not an authentication boundary. Do not expose the local system to untrusted clients or multiple tenants.


Alpha.4 contract: full exact curated user utterances are eligible for automatic surfacing in standard mode; caller-reported exact quotes are attributed but not authenticated. Paraphrases/partial quotes are pending candidates and cannot overwrite host-backed version chains. facts_current groups host-backed exact utterances in confirmed and reports/pending in candidates; facts is only a compatibility exact-attribution view. A stop-recall cue (including compound refusals) vetoes automatic surfacing and DSH host memory-tool reads for the turn, including in-flight results. A subsequent real user turn can resume recall; a second message in the same turn cannot clear a veto. The stand-alone MCP client lacks host turn context. Derived summaries may carry curated long-term material but cannot expose uncurated session-scoped evidence; user_reported appraisals require full-source exact text. Standard-mode curated recall is cross-session within the same user, persona and world; alpha.3 owner policy remains optional; explicit retirement suppresses the record and direct structured relationships by default while retaining explicit history. Current and historical time boundaries share the same effective interval. The local audit-confirmation command returns read-only counts, not source text. See ALPHA2-REVIEW.md for concrete tests, compatibility changes and limitations.

Version numbers remain monotonic after retiring a future revision. New committed updates close overlapping non-retired intervals without widening old time bounds; a retired record is not automatically reinstated. A fresh key requires expected_revision zero or omitted. A pending proposal is not a committed revision. Explicit date changes are not treated as duplicate retries.

Alpha.3 adds an opt-in, owner-controlled private-session long-term recall scope: eligible curated memories may surface across approved sessions of the same persona/user/world, while raw chat and provenance remain session-bound. Legacy caller-reported exact memories require a separate fixed-time compatibility opt-in and stay explicitly unverified. The experimental DSH mode does not enable unscoped legacy archive/profile tools or global chat-understanding caching. Standard mode now follows alpha.4, without a session allowlist. See ALPHA3-REVIEW.md for configuration, revocation, host ACL requirements, limitations and 44 synthetic regression tests.

Alpha.4 separates AI-native subjective reflection, hypothesis and relationship threads from factual claims. Curated episodes can be reappraised across sessions; source IDs, evidence and URIs of other-session raw host sources are not exposed. User-reported feelings require the complete original; unverified factual/episode paraphrases are pending rather than subjective memory. The DSH host can use memorySurface without owner policy. Curated content and structured evidence references are not semantic truth proofs, nor a security boundary against arbitrary local file access. See ALPHA4-REVIEW.md.
