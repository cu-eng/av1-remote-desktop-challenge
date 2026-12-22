# AV1 remote desktop challenge

Improve SVT-AV1 for remote desktop streaming on a small CPU budget: 1080p60, strictly one frame in, one frame out.

## Hard limits (limits.json)
An entry that breaks one of them on any clip is rejected, however good its picture is.

| Limit | How it is checked |
|---|---|
| 4 CPU cores | Linux: the process is pinned to 4 cores. macOS cannot pin, so CPU time beyond 4 cores is charged as extra time |
| Time per frame | Every single frame, not an average. Best of 3 identical runs, so other programs cannot spoil it |
| Bandwidth | Total size, plus the delay each frame would have on a link of exactly that speed (first second excluded) |
| No look-ahead | A frame must come out before the next goes in |
| Standard AV1 | dav1d, an independent decoder, must decode every frame |

## Score
0.7 x average PSNR + 0.3 x worst 5% of frames, over 4 clip types and all bandwidths. Accepted: more than 0.05 dB better than the
baseline on public **and** hidden clips, and not clearly worse in any single test.

## Entries
`entries/<name>/patch.diff` (changes to `encoder/Source/Lib` only) and optionally `params.txt`. Then `python3 judge.py entries/<name>`.

## Setup
Needs cmake, ninja, ffmpeg, dav1d, Python with numpy and Pillow. SVT-AV1 revision: e3d63405f9ba8219913a7276c2c47d10e5d022fe.

    ./setup.sh
    python3 make_clips.py public 1
    python3 make_clips.py hidden <secret number>

## Known gaps
- Clips are synthetic. Real screen recordings should be added.
- Entries run in the same process as the stopwatch and are not isolated. Read a patch before running it; do not run strangers' patches outside a sandbox.
- The clip generator uses macOS system fonts; on Linux the font paths in make_clips.py must be changed.
- Times only compare on the same machine.
