# AI Engine · tests

`test_matching.py` covers overlapping cars competing for one box, different classes, tie-breaking and empty sides. `test_evidence.py` covers original-only loss, unknown visibility, row order and the count rules. `test_tracking.py` replays hits `1,1,0,1,1` and checks persistence on step five, three-of-five rejection and separate identities. `test_detection.py` checks letterboxing, clipping and class filtering. `test_engine.py` drives the public `analyze`/`reset` surface with a stubbed detector.

Run from the repository root:

```bash
ai_engine/.venv/bin/python -m pytest ai_engine/tests
```

[Member 2 checklist](../README.md)
