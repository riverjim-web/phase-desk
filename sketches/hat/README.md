# The hi-hat in the beat sketch

Not part of Phase Desk's tests. From this folder, with the repo's `.venv`:

    python -I hat_ref.py                         the reference model; prints its own checks (first modes against Leissa, mode count against the plate formula)
    python -I hat_converge.py                    does the reference hold still when its grids are doubled; the listener's gain against a direct sum
    python -I hat_cases.py cases.json            writes the modes and reference hits for the page's checks
    python page_hat_check.py cases.json          the page's solver against the reference: Bessel functions, every mode, whole hits
    python page_hat_play.py cases.json           the page as played: worked out in a worker, the open hat against the reference, the knobs
    HAT_WAV=<folder> python -I hat_compare.py    the model measured as the recordings were (third octaves, ring by band)
    python -I hat_early.py "[('as set', {})]"    the first milliseconds, band by band, beside the recorded open and closed hits
    python -I hat_stickscan.py                   the stick's tip weight and stiffness against the recorded spectrum
    python -I hat_rimscan.py "(3.5,)" "(0.6,)"   the held rim's two numbers against the recorded closed hit
    HAT_WAV=<folder> python -I hat_listen.py out.wav    recorded hits then the model's, to listen to
    python inline.py                             copy hatlib.js into ../beat.html (hatlib.js is the source of the page's copy)

`hh_measure.py`, `hh_detail.py`, `hh_lines.py` and `hh_early.py` measure the recordings (a folder of WAV copies
as their argument). `../../CLAUDE.md` says what was found, what is fitted and what is not modelled.
