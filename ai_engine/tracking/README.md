# AI Engine · tracking

`tracker.py` keeps one ByteTrack and one five-frame history per session. Enhanced-only hits are recorded by track over the last five processed frames, including misses, and persistence needs four hits plus the current frame. History is keyed by track ID, so different people are never combined to reach persistence. `SessionTrackers.reset` releases a session on stop or failure.

[Member 2 checklist](../README.md)
