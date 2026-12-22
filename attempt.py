"""One step of the autoresearch loop. Edit files in work/Source/Lib, then:
  python3 attempt.py "what I changed and why"
Builds, tests and either keeps the change (commit in work/, new baseline) or puts work/ back. Everything is logged in results.tsv.
  python3 attempt.py --init      create work/ from the pinned encoder"""
import json, shutil, subprocess, sys, time
from pathlib import Path
ROOT = Path(__file__).resolve().parent; WORK = ROOT / "work"; LOG = ROOT / "results.tsv"; START = "start"
def git(*a): return subprocess.run(["git", "-C", str(WORK), *a], check=True, capture_output=True, text=True).stdout
def judge(entry, *a): return subprocess.run([sys.executable, str(ROOT / "judge.py"), str(entry), *a], capture_output=True, text=True)
def init():
    if WORK.exists(): sys.exit("work/ exists already")
    shutil.copytree(ROOT / "encoder", WORK, ignore=shutil.ignore_patterns(".git", "Bin")); subprocess.run(["git", "init", "-q", str(WORK)], check=True)
    git("config", "user.name", "autoresearch"); git("config", "user.email", "autoresearch@localhost"); git("add", "-A"); git("commit", "-qm", "SVT-AV1 as pinned"); git("tag", START); print("work/ is ready")
def main():
    if sys.argv[1:] == ["--init"]: return init()
    if len(sys.argv) != 2 or not sys.argv[1].strip(): sys.exit(__doc__)
    if not (ROOT / "baseline.json").exists(): sys.exit("run: python3 judge.py baseline")
    git("add", "-A")
    if not git("diff", "--cached", "--name-only").strip(): sys.exit("nothing changed in work/")
    n = len(LOG.read_text().splitlines()) if LOG.exists() else 1; e = ROOT / f"entries/{n:04d}"; e.mkdir(parents=True); note = " ".join(sys.argv[1].split()); t = time.time()
    (e / "patch.diff").write_text(git("diff", "--cached", "--no-color", START)); (e / "note.txt").write_text(note + "\n")
    p = judge(e, "--public", "--quick", "--prefilter")                  # cheap check first: most ideas fail here
    if p.returncode == 0: p = judge(e, "--save", str(e / "result.json"))
    out = p.stdout + p.stderr; (e / "judge.txt").write_text(out); print(out); last = out.strip().splitlines()[-1] if out.strip() else "judge crashed"; ok = p.returncode == 0 and last.startswith("ACCEPTED")
    if ok:
        git("commit", "-qm", f"{n:04d}: {note}"); r = json.loads((e / "result.json").read_text()); (ROOT / "baseline.json").write_text(json.dumps(r, indent=1)); shutil.copy(e / "patch.diff", ROOT / "champion.diff")
    else: git("reset", "-q", "--hard")
    if not LOG.exists(): LOG.write_text("nr\tkept\tpublic_gain_db\tseconds\tnote\tverdict\n")
    g = next((l.split("gain over baseline in dB:")[1].strip() for l in out.splitlines() if "gain over baseline" in l), "")
    with LOG.open("a") as f: f.write(f"{n:04d}\t{'yes' if ok else 'no'}\t{g}\t{time.time() - t:.0f}\t{note}\t{last}\n")
    print("KEPT: this is the new baseline" if ok else "DISCARDED: work/ is back at the last kept version")
if __name__ == "__main__": main()
