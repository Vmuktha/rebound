"""Versioned adjudication of implementation_v1 (v1.1).

This package never modifies implementation_v1. It reads the frozen pair and
event datasets, verifies their hashes and identities, and writes only under
``results/research_extensions/recovery_memory/implementation_v1_1/``.
"""

from __future__ import annotations

SEED = 20261211
BOOTSTRAP = 2000
