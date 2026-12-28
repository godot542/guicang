# Guicang · 归藏
A local-first memory layer for long-lived personal AI agents. Evidence-linked episodes, time-versioned facts, persona-specific interpretations, contextual surfacing and an optional DSH integration. See the Chinese README for current configuration and scope.

Requires Python 3.11+ with SQLite FTS5; Node 22+ for the DSH plugin. Start with synthetic fixtures:
```bash
python examples/demo.py
python -m unittest discover -s tests -p "test_*.py"
npm test
```

Do not point the plugin at a broad or untrusted archive, or upload any persona documents, raw chats, secrets or memory databases. The initial alpha tests verify local contracts, not real-world conversation quality or autonomous model execution. Scope filtering is not an authentication boundary. Do not expose the local system to untrusted clients or multiple tenants.

