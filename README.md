# AV1 remote desktop challenge

Improve SVT-AV1 for remote desktop streaming on a small CPU budget: 1080p at 30 fps, strictly one frame in, one frame out.

## Hard limits (limits.json)
An entry that breaks one of them on any clip is rejected, however good its picture is.

| Limit | How it is checked |
|---|---|
| 4 CPU cores | Linux: the process is pinned to 4 cores. macOS cannot pin, so CPU time beyond 4 cores is charged as extra time |
| Median frame under 10 ms | Checked separately for every clip and bandwidth |
| No frame over 33.3 ms | Every single frame, not an average. Median of 3 runs, because SVT-AV1 with several threads is not exactly repeatable |
| Bandwidth | Total size, plus the delay each frame would have on a link of exactly that speed (first second excluded) |
| Size of every frame | No frame may take longer than 150 ms to send on that link (first frame: 500 ms) |
| No look-ahead | A frame must come out before the next goes in |
| Standard AV1 | dav1d, an independent decoder, must decode every frame |

## Score
0.7 x average PSNR + 0.3 x worst 5% of frames, over 4 clip types and all bandwidths. Accepted: more than 0.3 dB better (three times the chance variation) than the
baseline on public **and** hidden clips, and not clearly worse in any single test:
at most 1 dB, 0.01 SSIM, 0.01 text clarity (0.03 in the worst 5% of frames). Bitstreams may differ from the baseline.

Text clarity is SSIM measured only on blocks with sharp, high-contrast edges, so blurred letters cannot hide behind a clean background.
Before a winner is adopted, someone should still look at the decoded video.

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

## Autoresearch loop
    python3 judge.py baseline          # once per machine
    python3 attempt.py --init          # creates work/, the copy that gets changed
Then give an AI coding agent `PROGRAM.md`. It edits `work/Source/Lib` and runs `python3 attempt.py "idea"`, which tests the change and keeps
it only if it is accepted. Accepted changes become the new baseline. `results.tsv` lists every attempt, including the failed ones.

Baseline on an Apple M4 Pro: SVT-AV1 real-time mode (`rtc=1`, which supports presets 7-13), preset 9, median at most 5.2 ms, 0 of 24 tests break a limit, public score 32.41.
