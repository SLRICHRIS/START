# Contributing to START

This repository is a methodological testbed. Contributions should preserve data provenance, reproducibility and strict separation of measured, estimated and simulated values.

## Before proposing a change

1. Read `README.md`, `docs/CAUSAL_PROTOCOL.md`, and `docs/PUBLISHING_AND_DATA_POLICY.md`.
2. Never add real personal information, API keys, unconsented chats, protected business logs or company billing records.
3. Keep the original immutable `inputs/` snapshots untouched. New datasets require a new provenance manifest and clearly named evidence class.
4. Run `python scripts/verify_inputs.py`, `python pipeline/build.py --root .`, `python -m unittest discover -s tests -v`, and `python scripts/verify_outputs.py`.
5. For a causal-method contribution, state the estimand, intervention, assignment unit, uncertainty assumptions, and identification limitations.

Issues should include steps to reproduce, expected vs actual behaviour, and the relevant table grain. If proposing a feature, explain what question it helps a reader answer.
