"""Audit 08b or 08c Play / return / Network Setup and a separate idle Play recording.

Use verify_intro independently for the strict audio check. Here all gaps
are reported, including any that touch the end of the observed interval.
"""
import argparse
from itertools import groupby

import numpy as np

from check_opening_pair import checked_run, paired_discs
from verify_intro import HZ, browser_info, recording, sample_index
from verify_release import check


def audit(name, expected, sha, revision="08b"):
    path, rows = checked_run("cinema"+revision, name, sha)
    samples = recording(path)
    groups = [(phase, list(values)) for phase, values in groupby(rows, key=lambda r: r["phase"])
              if phase in ("title", "client")]
    check([k for k, _ in groups] == ["title", "client"] * len(expected), "Unexpected sequence")
    for index, choice in enumerate(expected):
        title, client = groups[2*index][1], groups[2*index+1][1]
        button = ("Play", "Network Setup")[choice]
        check(title[-1]["selected"] == choice and not title[-1]["options"], "Expected " + button)
        info = browser_info(samples, client, title)
        check(info.get("loaded") and info["menu_observations"] >= 5, "No browser")
        check(info.get("restored") and not info["dropped"] and info["audio"]["rms"] > 1,
              "Unconfirmed music playback")
        started = next(r for r in client if r.get("sound", {}).get("active"))
        start = sample_index(started)
        chunk = samples[start:start + info["audio"]["frames"]]
        silent = ~(chunk != 0).any(axis=1)
        edges = np.flatnonzero(np.diff(np.r_[False, silent, False])).reshape(-1, 2)
        gaps = [(int(a), int(b)) for a, b in edges if (b-a)*1000 > HZ*5]
        print(name, button, "tick", info["resumed_tick"], "switch silence ms",
              info["switch_longest_zero_ms"], "stereo frames", len(chunk),
              "silent spans over 5 ms [start,end)", gaps)
        if len(expected) == 1:
            check(not gaps, "Idle music interrupted")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("return_run", help="Capture with Play, B and Network Setup")
    parser.add_argument("idle_run", help="Independent capture left in Play")
    parser.add_argument("--revision", choices=("08b", "08c"), default="08b")
    args = parser.parse_args()
    disc = paired_discs(args.revision)
    audit(args.return_run, [0, 1], disc, args.revision)
    audit(args.idle_run, [0], disc, args.revision)
