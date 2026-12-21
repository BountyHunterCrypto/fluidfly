# core.record

Gate 1 ships `event_log.py`: canonical JSONL events with sorted keys and compact
separators, byte-stable SHA-256 hashing, and a writer that fails on non-finite
numbers. Gate 4 adds snapshots, content-addressed storage, and the replay reader.

Must never: write to a terminal or depend on display/network concerns.
