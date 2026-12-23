# Contributing

AgentMesh is local first and currently single machine. Keep the coordinator bound to loopback by default. Do not add device enrollment or remote worker support as part of V2.2.

Use a Python 3.11+ environment and install `.[test]`. Run `PYTHONPATH=. python3 tests/smoke_store.py` for dependency free storage and worker checks, and `python -m pytest -q` for the optional API suite. Keep provider integration changes bounded, avoid handling provider secrets, and update the protocol docs when request or event shapes change.

Changes that alter task transitions, checkpoint retention, migration behavior, or restoration must include focused regression coverage. Never commit local tokens, provider output that may contain credentials, or generated database files.
