"""Judge for encoder entries. An entry is a folder with an optional patch.diff (against encoder/) and optional params.txt.
  python3 judge.py baseline            measure the unmodified encoder
  python3 judge.py entries/<name>      build, check every limit, score against the baseline
Options: --public (skip hidden clips), --params "a=1 b=2" (override), --quick (1 repeat, not valid for ranking)"""
import argparse, hashlib, json, os, re, shutil, subprocess, sys, tempfile, time
from pathlib import Path
import numpy as np
ROOT = Path(__file__).resolve().parent; LIM = json.loads((ROOT / "limits.json").read_text()); W, H, FPS = 1920, 1080, 60
CLIPS = ["code", "office", "web", "video"]; CACHE = Path(os.environ.get("AV1_CACHE", tempfile.gettempdir())) / "av1-judge"
class Rejected(Exception): pass
def run(cmd, **k): return subprocess.run([str(c) for c in cmd], check=True, **k)

def build(entry):
    """Returns a bench program linked with the entry's encoder. Only files in Source/Lib may be changed."""
    patch = entry / "patch.diff" if entry else None
    if not patch or not patch.exists() or not patch.read_text().strip(): return ROOT / "bin/bench_base"
    text = patch.read_text()
    for f in re.findall(r"^(?:\+\+\+|---) (?:[ab]/)?(\S+)", text, re.M):
        if f != "/dev/null" and (not f.startswith("Source/Lib/") or ".." in f): raise Rejected(f"patch touches a forbidden file: {f}")
    if re.search(r"^\+.*(\bsystem\s*\(|\bpopen\s*\(|\bexec[lv]|\bsocket\s*\(|getrusage|CLOCK_|gettimeofday|\bgetenv\s*\()", text, re.M): raise Rejected("patch adds forbidden calls (processes, network, clocks, environment)")
    d = CACHE / ("build-" + hashlib.sha256(text.encode()).hexdigest()[:16]); out = d / "bench"
    if out.exists(): return out
    shutil.rmtree(d, ignore_errors=True); d.mkdir(parents=True); shutil.copytree(ROOT / "encoder", d / "src", ignore=shutil.ignore_patterns(".git", "Bin"))
    p = subprocess.run(["patch", "-p1", "--batch", "-s", "-i", str(patch.resolve())], cwd=d / "src", capture_output=True, text=True)
    if p.returncode: raise Rejected("patch does not apply: " + (p.stdout + p.stderr)[:300])
    with open(d / "build.log", "w") as log:
        ok = subprocess.run(["cmake", "-S", d / "src", "-B", d / "b", "-G", "Ninja", "-DCMAKE_BUILD_TYPE=Release", "-DBUILD_SHARED_LIBS=OFF", "-DBUILD_APPS=OFF", "-DBUILD_TESTING=OFF"], stdout=log, stderr=log).returncode == 0 and subprocess.run(["nice", "ninja", "-C", d / "b"], stdout=log, stderr=log).returncode == 0
    if not ok: raise Rejected("does not compile, see " + str(d / "build.log"))
    run(["clang" if shutil.which("clang") else "cc", "-O2", f"-I{ROOT}/encoder/Source/API", ROOT / "bench.c", d / "src/Bin/Release/libSvtAv1Enc.a", "-o", out, "-lpthread", "-lm"], capture_output=True); return out

def raw(group, clip):
    f = CACHE / f"{group}-{clip}.yuv"
    if not f.exists():
        CACHE.mkdir(parents=True, exist_ok=True); t = f.with_suffix(".tmp"); run(["ffmpeg", "-v", "error", "-y", "-i", ROOT / f"clips/{group}/{clip}.mkv", "-f", "rawvideo", t]); t.rename(f)
    return f

def test(bench, group, clip, kbps, params, repeats):
    src = raw(group, clip); times = []; sig = None; name = f"{group}/{clip}@{kbps}" if group == "public" else f"hidden@{kbps}"
    with tempfile.TemporaryDirectory(dir=CACHE) as t:
        for _ in range(repeats):
            with open(src, "rb") as f: p = subprocess.run([bench, str(W), str(H), str(FPS), str(kbps), f"{t}/o.ivf", f"{t}/l.csv", *params], stdin=f, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, env={"SVT_LOG": "1", "CORES": str(LIM["cores"]), "PATH": os.environ["PATH"]}, timeout=120)
            if p.returncode: raise Rejected(f"{name}: encoder failed: " + p.stderr.decode()[-200:])
            s = hashlib.sha256(Path(f"{t}/o.ivf").read_bytes()).hexdigest()
            if sig not in (None, s): raise Rejected(f"{name}: output differs between identical runs")
            sig = s; d = np.loadtxt(f"{t}/l.csv", delimiter=",")
            times.append(np.maximum(d[:, 1], d[:, 2] / LIM["cores"]))   # work spread over more cores than allowed is charged as if it ran on 4
        ms = np.min(times, 0)                                            # identical work each time: the minimum removes interruptions by other programs
        if run(["dav1d", "-q", "-i", f"{t}/o.ivf", "-o", f"{t}/d.yuv"], stderr=subprocess.DEVNULL).returncode: raise Rejected(f"{name}: not decodable")
        p = subprocess.run([ROOT / "bin/compare", str(W), str(H), src, f"{t}/d.yuv"], capture_output=True, text=True)
        if p.returncode: raise Rejected(f"{name}: decoded video is incomplete")
    q = np.array([[float(x) for x in l.split(",")] for l in p.stdout.split()]); bits = d[:, 0] * 8; back = 0; delay = []
    for b in bits: back = max(0, back - kbps * 1000 / FPS) + b; delay.append(back / kbps)
    psnr = np.minimum(q[:, 0], 50)                                       # beyond 50 dB nobody sees a difference
    return dict(clip=clip, group=group, kbps=kbps, max_ms=float(ms[1:].max()), p50_ms=float(np.median(ms[1:])), first_ms=float(ms[0]), used=float(bits.sum() / (kbps * 1000 * len(bits) / FPS)), link_ms=float(max(delay[FPS:])),
                psnr=float(psnr.mean()), p5=float(np.percentile(psnr, 5)), ssim=float(q[:, 1].mean()), block=float(np.minimum(q[:, 2], 50).mean()), score=float(.7 * psnr.mean() + .3 * np.percentile(psnr, 5)))

def broken(r):
    b = []
    for k, lim, t in (("max_ms", "max_frame_ms", "slowest frame {:.1f} ms"), ("first_ms", "max_first_frame_ms", "first frame {:.1f} ms"), ("used", "max_total_over_cap", "{:.2f}x the bandwidth"), ("link_ms", "max_link_delay_ms", "{:.0f} ms network delay")):
        if r[k] > LIM[lim]: b.append(t.format(r[k]) + f" (limit {LIM[lim]})")
    return b

def main():
    a = argparse.ArgumentParser(); a.add_argument("entry"); a.add_argument("--public", action="store_true"); a.add_argument("--quick", action="store_true"); a.add_argument("--params"); a = a.parse_args()
    base = a.entry == "baseline"; e = None if base else Path(a.entry); t0 = time.time(); bl = ROOT / "baseline.json"
    f = e / "params.txt" if e else None
    params = a.params.split() if a.params is not None else f.read_text().split() if f and f.exists() else LIM["baseline_params"]
    try:
        for p in params:
            if not re.fullmatch(r"[a-z0-9-]+=-?[0-9.]+", p) or p.split("=")[0] in ("tbr", "rc", "pred-struct", "lookahead", "width", "height", "fps", "fps-num", "fps-denom", "mbr", "resize-mode"): raise Rejected("forbidden parameter " + p)
        bench = build(e); res = [test(bench, g, c, k, params, 1 if a.quick else LIM["repeats"]) for g in (["public"] if a.public else ["public", "hidden"]) for c in CLIPS for k in LIM["bandwidths_kbps"]]
    except Rejected as x: print("REJECTED:", x); return 1
    print(f"{'clip':8}{'kbit/s':>7}{'used':>6}{'max ms':>8}{'p50':>6}{'first':>7}{'link ms':>8}{'PSNR':>7}{'worst5%':>8}{'SSIM':>8}{'block':>7}")
    for r in res:
        if r["group"] == "public": print(f"{r['clip']:8}{r['kbps']:7}{r['used']:6.2f}{r['max_ms']:8.1f}{r['p50_ms']:6.1f}{r['first_ms']:7.1f}{r['link_ms']:8.0f}{r['psnr']:7.2f}{r['p5']:8.2f}{r['ssim']:8.4f}{r['block']:7.2f}   {'; '.join(broken(r))}")
    bad = [r for r in res if broken(r)]; S = {g: float(np.mean([r["score"] for r in res if r["group"] == g])) for g in {r["group"] for r in res}}
    print("score:", {k: round(v, 3) for k, v in sorted(S.items())}, f"| {len(bad)} of {len(res)} tests break a limit | {time.time() - t0:.0f} s")
    if base:
        if not (a.public or a.quick or a.params): bl.write_text(json.dumps(dict(params=params, limits=LIM, results=res), indent=1)); print("saved as baseline")
        return 0
    if bad: print("REJECTED: limits broken" + (" (also on hidden clips)" if any(r["group"] == "hidden" for r in bad) else "")); return 1
    if not bl.exists(): print("no baseline yet"); return 1
    B = {(r["group"], r["clip"], r["kbps"]): r for r in json.loads(bl.read_text())["results"]}; g = {k: float(np.mean([r["score"] - B[(k, r["clip"], r["kbps"])]["score"] for r in res if r["group"] == k])) for k in S}
    drop = [r for r in res if r["score"] < B[(r["group"], r["clip"], r["kbps"])]["score"] - 1 or r["ssim"] < B[(r["group"], r["clip"], r["kbps"])]["ssim"] - .01]
    print("gain over baseline in dB:", {k: round(v, 3) for k, v in sorted(g.items())}); 
    if drop: print("REJECTED: clearly worse in", len(drop), "tests"); return 1
    ok = not a.quick and not a.public and min(g.values()) > .05; print("ACCEPTED" if ok else "NOT ACCEPTED: needs a full run and more than 0.05 dB gain on both clip sets"); return 0 if ok else 1
if __name__ == "__main__": sys.exit(main())
