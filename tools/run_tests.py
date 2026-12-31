"""
run_tests.py - every test file with one command, each in its own process and several at once.

    python tools/run_tests.py              the quick files (the slow ones in SLOW are left out)
    python tools/run_tests.py --all        every file in tests/
    python tools/run_tests.py --ui         and the screen click-through (tools/ui_test.py) as well
    python tools/run_tests.py revenue tenders    only the files whose names contain these words
    -j N                                   files run at once (default: the number of cores)

A file runs in a process of its own, so no test depends on what another file did before it. Each runs with
PYTHONHASHSEED=0: a league's sim depends on the order of sets of names, which Python otherwise shuffles in every
process, so a test on a close threshold could pass or fail at random.
Prints one line a file (passed or failed, seconds), the output of each failure, and exits 1 if any failed.
"""
import os
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TESTS = os.path.join(ROOT, "tests")
# Files that take 20 seconds or more on their own: run with --all
SLOW = {"test_inactives.py", "test_reputation.py", "test_playoffs.py", "test_season_form.py"}


def run(cmd):
    start = time.time()
    env = {**os.environ, "PYTHONHASHSEED": os.environ.get("PYTHONHASHSEED", "0")}
    p = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, env=env)
    return p.returncode == 0, time.time() - start, (p.stdout + p.stderr)[-4000:]


def main(argv):
    words, jobs, every, ui = [], os.cpu_count() or 2, False, False
    i = 0
    while i < len(argv):
        a = argv[i]
        if a == "--all":
            every = True
        elif a == "--ui":
            ui = True
        elif a == "-j":
            i += 1
            jobs = max(1, int(argv[i]))
        else:
            words.append(a)
        i += 1
    files = sorted(f for f in os.listdir(TESTS) if f.startswith("test_") and f.endswith(".py"))
    if words:
        files = [f for f in files if any(w in f for w in words)]
    elif not every:
        files = [f for f in files if f not in SLOW]
    cmds = {f: [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", os.path.join("tests", f)]
            for f in files}
    if ui:
        cmds["ui_test.py"] = [sys.executable, os.path.join("tools", "ui_test.py")]
    start, failed = time.time(), []
    with ThreadPoolExecutor(max_workers=jobs) as pool:
        for name, (ok, secs, out) in zip(cmds, pool.map(run, cmds.values())):
            print(f"{'passed' if ok else 'FAILED'}  {secs:5.1f} s  {name}", flush=True)
            if not ok:
                failed.append((name, out))
    for name, out in failed:
        print(f"\n===== {name} =====\n{out}")
    print(f"\n{len(cmds) - len(failed)} of {len(cmds)} passed in {time.time() - start:.0f} s"
          + ("" if every or words else f" ({len(SLOW)} slow files left out: --all runs them)"))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
