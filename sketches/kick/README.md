# The kick in the beat sketch

Not part of Phase Desk's tests. From this folder, with the repo's `.venv`:

    python -I kick_ref.py                      the reference model; prints what Tuning does
    python -I kick_check.py cases.json         a second version of the same drum; writes reference hits
    python page_kick_check.py cases.json       the page against those hits, in Chrome and WebKit
    python page_check.py chromium webkit       the page's plan (home on the one) and that it plays
    python page_punch.py '[["name", {"hit":6.5,"note":53.5,"damp":16,"mic":0.5,"drive":7}]]'
                                               a setting against the made-up kick: level over time, bands
    KICK_WAV=<folder> python -I kick_compare.py    the model measured as the recordings were

`kick_look.py`, `kick_measure.py`, `kick_second.py` and `kick_early_late.py` measure the recordings
(a folder of WAV copies as their argument). `kick_linear.py` is the two-skins-and-air sum that
solved the skin's weight and tension. `../../CLAUDE.md` says what was found.
