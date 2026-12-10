"""assemble.py ROOT OUT.mp4: cuts the cards and the recorded scenes under ROOT into the demo video, with short fades
through black between them, generated music, and the app's own sound under it where it played. ROOT
holds cards/ (cards.py) and one folder per scene (run_scene.sh's OUT). Each clip is rendered on its own, then they are
joined and encoded once: one pass over every clip kept the later clips' frames queued until the memory cap killed it.
Runs ffmpeg only; imports nothing of the app."""
import json
import os
import subprocess
import sys
from dataclasses import dataclass, field

from tool_log import tool_log

log = tool_log("assemble")
FPS = 30
DIP = 0.35  # the fade through black at each end of a clip, s
REVEAL = 0.3  # the crossfade between the headset card's stills, each adding a row
AUDIO_RATE = 176400  # SDL's disk driver: s16le, 44.1 kHz, stereo
# The app's sound only shows that feedback exists, under the music (RMS -29 dB before loudnorm, 2026-12-10): 0.2 puts
# the session's rain at -38..-41 dB; the ceiling (-34 dB) compresses the Test Audio alerts, which reached -23 dB.
APP_GAIN = 0.2
APP_CEILING = 0.02
# A card: (PNG, seconds); stills crossfaded into one clip: [(PNG, seconds), ...]; a scene: (folder,), cut from its
# first to its last logged moment.
PLAN = [
    ("cards/card_title.png", 4.5),
    [("cards/card_headset_1.png", 4.5), ("cards/card_headset_2.png", 4.0), ("cards/card_headset_3.png", 4.0),
     ("cards/card_headset_4.png", 2.5), ("cards/card_headset_5.png", 3.5)],
    ("s3_connect",), ("s5_tour",), ("s6_setup",), ("s7_session",), ("s8_history",),
    ("cards/card_end.png", 6.0),
]
ENCODE = ["-c:v", "libx264", "-preset", "ultrafast", "-crf", "12", "-pix_fmt", "yuv420p", "-r", str(FPS), "-an"]
# The final picture is mostly still screens of text: frames with no visible change are dropped (variable frame rate),
# keyframes come every 20 s, and 720 px keeps small text sharp at half the 1080 file's size.
WIDTH = 720
VIDEO_CHAIN = f"mpdecimate=hi=64:lo=32:frac=0.02:max={FPS},scale={WIDTH}:-2:flags=lanczos"
FINAL = ["-vsync", "vfr", "-c:v", "libx264", "-preset", "veryslow", "-tune", "animation", "-crf", "30",
         "-x264-params", f"keyint={20 * FPS}:min-keyint={FPS}", "-pix_fmt", "yuv420p",
         "-c:a", "aac", "-b:a", "64k", "-movflags", "+faststart"]
# Chords crossfading every 8 s (Am, F, C, G): three notes and a bass each, Hz.
CHORDS = [(220.0, 261.63, 329.63, 110.0), (174.61, 220.0, 261.63, 87.31), (261.63, 329.63, 392.0, 130.81),
          (196.0, 246.94, 293.66, 98.0)]


@dataclass
class Clip:
    stills: list[tuple[str, float]] = field(default_factory=list)  # a card's PNGs and their seconds
    recording: str = ""  # or a scene's screen recording
    start: float = 0.0  # where the scene starts in its recording, s
    seconds: float = 0.0
    audio: str = ""  # the scene's sound (raw PCM), if any
    audio_at: float = 0.0  # where that sound starts, s from the clip's start (negative: before it)

    def render(self, path: str, fade_in: float, fade_out: float) -> None:
        """The clip alone, at the video's size and rate, faded in and out through black."""
        fades = f"fade=t=in:d={fade_in},fade=t=out:st={self.seconds - fade_out:.3f}:d={fade_out}"
        norm = f"fps={FPS},format=yuv420p,setsar=1,settb=AVTB"
        args = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y"]
        if self.recording:
            args += ["-ss", f"{self.start:.3f}", "-t", f"{self.seconds:.3f}", "-i", self.recording, "-vf", f"{norm},{fades}"]
        else:
            graph, last, at = [], "", 0.0
            for i, (png, seconds) in enumerate(self.stills):
                args += ["-loop", "1", "-framerate", str(FPS), "-t", f"{seconds:.3f}", "-i", png]
                graph.append(f"[{i}:v]{norm}[v{i}]")
                if i == 0:
                    last, at = "v0", seconds
                    continue
                graph.append(f"[{last}][v{i}]xfade=transition=fade:duration={REVEAL}:offset={at - REVEAL:.3f}[x{i}]")
                last, at = f"x{i}", at + seconds - REVEAL
            graph.append(f"[{last}]{fades}[out]")
            args += ["-filter_complex", ";".join(graph), "-map", "[out]"]
        subprocess.run(args + ENCODE + [path], check=True)


def scene_clip(folder: str) -> Clip:
    """A scene from its first logged moment to its last; its sound ends when the scene's process does."""
    events = [json.loads(line) for line in open(os.path.join(folder, "events.jsonl"))]
    moment = {e["event"]: e["t"] for e in events if e["event"] in ("scene_start", "scene_end")}
    video_start = float(open(os.path.join(folder, "video_start_epoch")).read())
    start = moment["scene_start"] - video_start - 0.2
    clip = Clip(recording=os.path.join(folder, "screen.mkv"), start=start,
                seconds=moment["scene_end"] - video_start - start)
    raw = os.path.join(folder, "audio.raw")
    if os.path.exists(raw) and os.path.getsize(raw) > 0:
        clip.audio = raw
        clip.audio_at = moment["scene_end"] - os.path.getsize(raw) / AUDIO_RATE - video_start - start
    return clip


def clips(root: str) -> list[Clip]:
    out = []
    for entry in PLAN:
        if isinstance(entry, list):
            stills = [(os.path.join(root, png), seconds) for png, seconds in entry]
            out.append(Clip(stills=stills, seconds=sum(sec for _, sec in entry) - REVEAL * (len(entry) - 1)))
        elif len(entry) == 2:
            out.append(Clip(stills=[(os.path.join(root, entry[0]), entry[1])], seconds=entry[1]))
        else:
            out.append(scene_clip(os.path.join(root, entry[0])))
    return out


def chord_note(index: str, note: int) -> str:
    """The expression for one note of the chord numbered by the expression `index`."""
    f = [c[note] for c in CHORDS]
    return f"if(eq({index},0),{f[0]},if(eq({index},1),{f[1]},if(eq({index},2),{f[2]},{f[3]})))"


def music_expr(detune: float) -> str:
    """One channel of the music: two pad layers 4 s apart, each fading its chord in and out over 8 s (so the chords
    crossfade at a constant level), and a soft arpeggio an octave up, a note every 2 s."""
    layers = []
    for shift, var in ((0, 0), (4, 1)):
        index = f"ld({var})"
        notes = "+".join(f"(sin(2*PI*{chord_note(index, n)}*{detune}*t)+0.25*sin(4*PI*{chord_note(index, n)}*t))"
                         for n in range(3))
        bass = f"0.8*sin(2*PI*{chord_note(index, 3)}*t)"
        layers.append(f"pow(sin(PI*mod(t+{shift},8)/8),2)*({notes}+{bass})")
    arp_note = "if(eq(ld(3),0),ld(4),if(eq(ld(3),1),ld(5),if(eq(ld(3),2),ld(6),ld(5))))"
    setup = (f"st(0,mod(floor(t/8),4));st(1,mod(floor((t+4)/8),4));st(2,mod(floor((t+2)/8),4));"
             f"st(3,mod(floor(t/2),4));st(4,2*{chord_note('ld(2)', 0)});st(5,2*{chord_note('ld(2)', 1)});"
             f"st(6,2*{chord_note('ld(2)', 2)});")
    bell = f"0.9*sin(2*PI*{arp_note}*t)*(1-exp(-30*mod(t,2)))*exp(-2.2*mod(t,2))"
    return setup + f"0.07*({layers[0]}+{layers[1]}+{bell})"


def as_wav(raw: str) -> str:
    """The raw sound as a WAV beside it: a raw input's channel layout is guessed mid-stream, which made ffmpeg rebuild
    the filter graph and fail."""
    wav = raw[:-len(".raw")] + ".wav"
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "s16le", "-ar", "44100", "-ac", "2",
                    "-i", raw, "-channel_layout", "stereo", wav], check=True)
    return wav


def render_parts(parts: list[Clip], work: str) -> str:
    """Each clip rendered on its own, then joined (no re-encode); returns the joined video."""
    listing = os.path.join(work, "parts.txt")
    with open(listing, "w") as f:
        for i, clip in enumerate(parts):
            path = os.path.join(work, f"part_{i:02d}.mkv")
            clip.render(path, 0.8 if i == 0 else DIP, 1.2 if i == len(parts) - 1 else DIP)
            f.write(f"file '{path}'\n")
            log.info(f"part {i + 1}/{len(parts)}: {clip.seconds:.1f} s")
    joined = os.path.join(work, "joined.mkv")
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "concat", "-safe", "0", "-i", listing,
                    "-c", "copy", joined], check=True)
    return joined


def sound_graph(parts: list[Clip], starts: list[float], total: float, first_input: int) -> tuple[list[str], list[str]]:
    """The inputs and filter graph of the sound track: the music, with the scenes' sounds under it where they played."""
    inputs, graph, sounds = [], [], []
    for clip, at_clip in zip(parts, starts):
        if not clip.audio:
            continue
        n = first_input + len(sounds)
        inputs += ["-i", as_wav(clip.audio)]
        skip, at = max(0.0, -clip.audio_at), at_clip + max(0.0, clip.audio_at)
        ms = round(at * 1000)
        graph.append(f"[{n}:a]atrim=start={skip:.3f}:duration={clip.seconds - max(0.0, clip.audio_at):.3f},"
                     f"asetpts=PTS-STARTPTS,adelay={ms}|{ms}[s{len(sounds)}]")
        sounds.append(f"[s{len(sounds)}]")
    graph.append(f"{''.join(sounds)}amix=inputs={len(sounds)}:normalize=0,apad,atrim=duration={total:.3f},"
                 f"volume={APP_GAIN},acompressor=threshold={APP_CEILING}:ratio=8:attack=5:release=200[app]")
    graph.append(f"aevalsrc=exprs='{music_expr(1.0)}|{music_expr(1.003)}':s=44100:c=stereo:d={total:.3f},lowpass=f=2400,"
                 f"aecho=0.8:0.6:90|170|260:0.3|0.22|0.15,volume=0.9,afade=t=in:d=2,"
                 f"afade=t=out:st={total - 3:.3f}:d=3[music]")
    graph.append("[music][app]amix=inputs=2:normalize=0,loudnorm=I=-18:TP=-2:LRA=11,aresample=44100[aout]")
    return inputs, graph


def build(root: str, out: str) -> None:
    parts = clips(root)
    starts = [sum(c.seconds for c in parts[:i]) for i in range(len(parts))]
    total = starts[-1] + parts[-1].seconds
    log.info(f"{len(parts)} clips, {total:.1f} s")
    work = os.path.abspath(out) + ".parts"  # absolute: the join's listing resolves names against its own folder
    os.makedirs(work, exist_ok=True)
    joined = render_parts(parts, work)
    inputs, graph = sound_graph(parts, starts, total, first_input=1)
    script = os.path.join(work, "sound.graph")
    with open(script, "w") as f:
        f.write(";\n".join([f"[0:v]{VIDEO_CHAIN}[vout]", *graph]))
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "warning", "-stats", "-y", "-i", joined, *inputs,
                    "-filter_complex_script", script, "-map", "[vout]", "-map", "[aout]", *FINAL, out], check=True)


if __name__ == "__main__":
    build(sys.argv[1], sys.argv[2])
