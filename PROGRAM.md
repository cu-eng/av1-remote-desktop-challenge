# Instructions for the research agent

Goal: make SVT-AV1 better for remote desktop streaming (1080p at 30 fps, low delay, 4 cores, hard cap on every frame's size) as measured by `judge.py`.

Loop:
1. Read `results.tsv` and the notes and `judge.txt` of recent entries. Do not repeat failed ideas unless you know why it would work now.
2. Choose **one** idea. Look at the clips and bandwidths where the baseline is weakest and form a reason why your change helps there.
3. Edit only `work/Source/Lib`. Keep the change small enough that its effect can be explained.
4. Run `python3 attempt.py "idea, and why it should help"`. It builds, tests, and keeps or discards the change by itself.
5. Learn from the result and start again. If five attempts in a row fail in one area, move to another.

Rules:
- Never change or work around judge.py, bench.c, compare.c, attempt.py, limits.json, the clips or the baseline. Never open `clips/hidden`.
- No special treatment of the test clips: no detecting them, their size, length or frame numbers.
- The output must remain standard AV1. It may differ from the baseline's output in any way.
- Use free time per frame sensibly: the starting point needs about 27 of 33.3 ms in its slowest frame, but its median is only 2-5 ms and may rise to 10. Always stay in real-time mode (`rtc=1`, presets 7-13).
- Run nothing else heavy during a test, it distorts the times.

Where to look first:
- Wasted bandwidth: at 2000 and 4000 kbit/s the baseline often uses only 12-60 % of the link while the picture stays blurry (see `used`). After a large change the quantizer seems to stay stuck near its worst value.
- Preset 8 scores far higher than 9 (sharper text) but needs up to 47 ms. Find out which of its tools matters for desktops and make that one affordable.
- `rc_rtc_cbr.c`: how many bits a frame gets after a page jump or window switch, and how quickly the picture sharpens afterwards
- `enc_mode_config.c`: which tools preset 9 switches off compared with 8 (palette, block copy, transform choices) and might be affordable
- motion search for exact scrolling, detection of unchanged blocks, splitting work between threads
