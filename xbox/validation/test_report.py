"""Make a private offline listening and picture sheet from reviewed emulator evidence."""
import argparse
import base64
import hashlib
import io
import json
import os
import re
import struct
import wave
from html import escape
from pathlib import Path
from urllib.parse import quote

HERE = Path(__file__).resolve().parent
RUNS = HERE / "runs"
REPORTS = HERE / "reports"
RATE = 48000


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def check(value, reason):
    if not value:
        raise ValueError(reason)


def source(spec):
    path = (RUNS / spec).resolve()
    check(path.is_relative_to(RUNS), "Choose a capture inside validation/runs")
    return path


def sha(data):
    return hashlib.sha256(data).hexdigest()


def link(path, title):
    check(path.is_file(), "Missing evidence " + path.name)
    href = quote(Path(os.path.relpath(path, REPORTS)).as_posix())
    return f'<a href="{href}">{escape(title)}</a>'


def embed(kind, data):
    return f'data:{kind};base64,{base64.b64encode(data).decode("ascii")}'


def figure(path, title):
    data = path.read_bytes()
    check(data.startswith(b'\x89PNG\r\n\x1a\n') and struct.unpack_from(">II", data, 16) == (640, 480),
          "Expected an original 640 × 480 screenshot")
    return (f'<figure><img width="640" height="480" alt="{escape(title)}" data-sha256="{sha(data)}" '
            f'src="{embed("image/png",data)}"><figcaption>{link(path, title)}</figcaption></figure>')


def play(folder, start, seconds, label):
    # Preserve the mixed output, including quiet sections and transitions.
    check(start >= 0, "Clip starts before the recording")
    with wave.open(str(folder / "output.wav"), "rb") as src:
        check(src.getparams()[:3] == (2, 2, RATE), "Need 16 bit stereo at 48 kHz")
        src.setpos(start)
        frames = src.readframes(RATE * seconds)
    check(len(frames) == 4 * RATE * seconds, "Truncated clip")
    buf = io.BytesIO()
    with wave.open(buf, "wb") as dst:
        dst.setparams((2, 2, RATE, 0, 'NONE', 'not compressed'))
        dst.writeframes(frames)
    data = buf.getvalue()
    return (f'<div class="listen"><b>{escape(label)}</b><span>{seconds} s</span>'
            f'<audio controls preload="none" aria-label="{escape(label)}" data-sha256="{sha(data)}" '
            f'data-frame="{start}" src="{embed("audio/wav",data)}"></audio></div>')


def first_frame(rows, key, val):
    return next((row["wav_bytes"] - 44) // 4 for row in rows if row.get(key) == val)


def report(spec):
    build = spec["build"]
    check(re.fullmatch(r"Build-\d+", build), "Bad build name")
    release = HERE.parent / "dist" / "playtests" / build
    cold, session, grid, replay, base = (source(spec[key]) for key in
                                         ("cold", "session", "grid", "replay", "baseline"))
    orig = read(cold / "intro-report.json")
    intro = read(session / "intro-report.json")
    field = read(session / "client-report.json")
    package = read(source(spec["package"]))
    packed = read(source(spec["client"]))
    extra = read(grid / "picture-report.json")
    stress = read(grid / "intro-report.json")
    ab = read(replay / "replay.json")
    old = read(base / "replay.json")
    pics = {key: source(name) for key, name in spec["pictures"].items()}
    check(orig["cold_start"]["unchanged_choice"], "Check the consent screen manually")
    check(packed["xbe"] == package["xbe"] == sha((release / "EQOA" / "client.xbe").read_bytes()),
          "Tested client differs from the release")
    check(package["boot"] == sha((release / "EQOA" / "default.xbe").read_bytes()), "Release changed")
    check(all(p.parent == session for k, p in pics.items() if k not in ("old","agreement")), "Mixed session images")
    check(pics["agreement"].parent == cold, "Mixed agreement captures")
    for folder, data in [(session, intro), (cold, orig)]:
        check(data["capture"] == folder.name and data["wav_sha256"] == sha((folder / "output.wav").read_bytes()),
              "Recording differs from the measured output")
    check(field["recording_sha256"] == intro["wav_sha256"], "Different field recording")
    rows = [json.loads(line) for line in (session / "startup.jsonl").read_text().splitlines()]
    shots, movie, soundtrack = intro["scanout"], intro["movie"], intro["soundtrack"]
    switch, world = intro["browser"], field["scenes"]["field"]
    check(switch["restored"] and all(s["black_bars"] for s in shots), "Review film and Play transition")
    check(ab["baseline"] == base.name and len(ab["views"]) == len(old["views"]) == 4, "Wrong replay")
    ab_rows = ""
    for i, (a, b) in enumerate(zip(old["views"], ab["views"]), 1):
        check(a["name"] == b["name"], "Mismatched cameras")
        ab_rows += (f'<tr><th>{link(replay/b["image"], "View "+str(i))}</th>'
                    f'<td>{a["fps"]:.2f}</td><td>{b["fps"]:.2f}</td><td>{b["difference"]["count"]:,}</td></tr>')
    evidence = [link(path, text) for path, text in [
        (cold/"intro-report.json", "Cold boot"), (session/"intro-report.json", "Movie & title"),
        (grid/"picture-report.json", "Picture grid"), (grid/"picture-time.csv", "Timing table"),
        (session/"client-report.json", "Game session"), (replay/"replay.json", "Replay"),
        (source(spec["package"]), "Release hashes")]]
    logo = cold / orig["cold_start"]["matching_logo"][0]
    average = max(s["mean_error"] for s in shots)
    game = first_frame(rows, "scene", 5)
    ms = switch["switch_longest_zero_ms"]
    audio = soundtrack["full_track_correlation"]
    film = soundtrack["offset_frames"]
    track = intro["title_reference"]["offset_frames"]
    check("analog-stereo" == package["audio"], "Review output format")
    style = (HERE / "report.css").read_text(encoding="utf-8")
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="referrer" content="no-referrer"><title>Frontiers • {build} • Playback test</title>
<style>{style}</style></head>
<body><main>
<header><p class="kicker">ORIGINAL XBOX &nbsp; / &nbsp; {build.upper()} &nbsp; / &nbsp; PRIVATE PLAYTEST</p>
<h1>Frontiers <i>in motion</i></h1>
<p class="lead">From the SOE logo to the forge in Halas. Actual pictures and stereo output from a 64 MiB xemu console, {escape(spec["date"])}.</p>
<div class="stats">
<div><strong>{movie["visible"]:,}</strong>Movie pictures</div>
<div><strong>{movie["targets"]["missed"]:,}</strong>Missed refresh targets</div>
<div><strong>{ms / 1000:.2f} s</strong>Pause after Play</div>
<div><strong>{world["fps"]:.2f}</strong>Field frames per second</div>
</div><nav>{link(release/"START-HERE.md","Installation guide")} {link(release/"EQOA-Frontiers.iso","Xbox image")} 
{link(release/"Frontiers-Xbox.zip","Xbox folder ZIP")}</nav></header>
<section><h2><span>01</span> Starting from a fresh drive</h2>
<p>The released disc image started on a private virtual hard drive. The original logo has no sound cue.
The D-pad scrolled the agreement {orig["cold_start"]["max_scroll"]} lines and returned to the top. Its selection was left untouched.</p>
<div class="pair">{figure(logo,"SOE logo · original Xbox image")}{figure(pics["agreement"],"Agreement · controller test")}</div>
{play(cold,26*RATE,5,"Agreement sounds")}
</section>
<section><h2><span>02</span> The full opening movie</h2>
<p>A separate test disc starts at the film. Its 96-second movie used the disc footage and both sound channels.
The client file was identical to the release. The test disc used a private server list. These captures document two tests with different starting points.</p>
<div class="pair">{figure(session/shots[6]["capture"],"Opening movie · early frame")}{figure(session/shots[-7]["capture"],"Opening movie · late frame")}</div>
{play(session,film+8*RATE,12,"Movie soundtrack")}
<p>Across {len(shots)} displayed frames, the largest frame-average color difference from the independent decoder was {average:.5f} on a scale of 0 to 255.
Stereo correlations were {audio[0]:.6f} and {audio[1]:.6f}. The middle 93 seconds contained {soundtrack["body_1_94"]["gaps_over_5ms"]} two-channel silences over 5 ms.</p>
<details><summary>Checking for stutter</summary>
<p>The display held {movie["refresh_intervals"]["two"]:,} pictures for two refreshes and {movie["refresh_intervals"]["three"]} for three to match the movie clock.
In another instrumented run, the reader waited up to {stress["movie"]["reader"]["max_ms"]} ms under simulated delays.
The player missed {extra["clock"]["missed"]} targets. The probe compared {extra["rgb_samples"]:,} RGB samples across the visible pictures. A sample grid cannot rule out every visual defect.</p></details>
</section>
<section><h2><span>03</span> From the title to Play</h2>
<div class="pair">{figure(pics["title"],"Title menu · save prepared")}{figure(pics["browser"],"Server browser · private entry")}</div>
{play(session,track+RATE,14,"Title music")}
{play(session,first_frame(rows,"phase","client")-3*RATE,7,"Play and the server browser")}
<p>The front end passed music tick {switch["received_tick"]} to the second executable. The browser resumed at tick {switch["resumed_tick"]}.
The recording contains a {ms:.0f} ms pause during the switch. The clips keep their original levels. The title is quieter than the movie.</p>
</section>
<section><h2><span>04</span> Repairing the portrait</h2>
<p>The same Freeport Rogue settings exposed a depth error. The old renderer could draw the back of the head over the face.
The corrected depth test keeps the closest surface visible. These are two live sessions with different idle poses.</p>
<div class="pair">{figure(pics["old"],"Before · hair visible through the face")}{figure(pics["portrait"],"After · Freeport Rogue")}</div>
</section>
<section><h2><span>05</span> Walking through Halas</h2>
<p>A newly created Barbarian Warrior walked from the inn to the forge on the rebuilt local server. After camp and a server restart, Oriel returned to the same area.</p>
<div class="pair">{figure(pics["town"],"Oriel at the forge")}{figure(pics["rejoin"],"After restarting the server")}</div>
{play(session,game+5*RATE,10,"In-game audio in Halas")}
<p>The {link(pics["status"],"World Status screen")} showed 24 nearby actors and 10,188 KiB free.
The field average covers {world["frames"]:,} frames across {world["measured_seconds"]:.1f} seconds of measured intervals. Dense views can be slower.</p>
<details><summary>Performance with four fixed camera views</summary>
<p>These separate replays reuse the exact same camera, lighting, character poses and scenery. They exclude the network and HUD.</p>
<table><thead><tr><th>Camera</th><th>Before, fps</th><th>After, fps</th><th>Changed pixels</th></tr></thead>
<tbody>{ab_rows}</tbody></table></details>
</section>
<aside><h2>Still open</h2>
<p>Some character names show through buildings, and a creation notice can briefly cover button hints. The Play pause and slower town views remain visible.
This run does not establish real Xbox performance, television overscan, 50 Hz playback, digital sound or internet multiplayer.</p></aside>
<footer><h2>Source records</h2><p>The pictures and sound are embedded for private playback. Links open local files in the project. All {package["player_files"]} player files matched between the Xbox folder, image and ZIP.</p>
<nav>{" ".join(evidence)}</nav><p class="hash">Xbox image · SHA-256<br>{package["packages"]["EQOA-Frontiers.iso"]}</p>
</footer></main></body></html>"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("spec", type=Path)
    spec = read(parser.parse_args().spec)
    html = report(spec)
    REPORTS.mkdir(exist_ok=True)
    out = REPORTS / (spec["build"] + ".html")
    out.write_text(html, encoding="utf-8")
    print(out, out.stat().st_size, "bytes")


if __name__ == "__main__":
    main()
