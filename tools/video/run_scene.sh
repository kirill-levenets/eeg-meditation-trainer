#!/bin/bash
# run_scene.sh SCRIPT OUT [DB]: run a video tool (a scene, or demo_db.py) on a virtual 1080x2344 screen at the phone's
# 2.75 px per dp, with a scratch HOME, Kivy home and data folder under OUT/run (DB copied in as the app's database, or
# an empty one). A scene is recorded: the screen by ffmpeg (OUT/screen.mkv), the app's sound by SDL's disk driver
# (OUT/audio.raw, s16le 44.1 kHz stereo), its timeline (OUT/events.jsonl). NO_RECORD=1 records nothing. The
# database as the run left it is copied to OUT/end.db, for the next scene to start on.
# EEG_PYTHON: the interpreter (default: the repo's venv); EEG_VIDEO_WRAP: a command to run it under (a memory cap).
# The app runs in the C locale whatever the host's: its help, for one, follows the locale, and the scenes read it.
set -e
here=$(cd "$(dirname "$0")" && pwd)
repo=$(cd "$here/../.." && pwd)
script=$1
out=$(realpath -m "$2")
db=$3
[ -n "$script" ] && [ -n "$2" ] || { echo "usage: run_scene.sh SCRIPT OUT [DB]"; exit 2; }
case $(realpath -m "${db:-/}") in "$out"/*) echo "DB is inside OUT, which this run clears: copy it elsewhere"; exit 2;; esac
python=${EEG_PYTHON:-$repo/venv/bin/python}
run=$out/run
rm -rf "$run" "$out/screen.mkv" "$out/audio.raw" "$out/events.jsonl" "$out/end.db"
mkdir -p "$run/home" "$run/kivy" "$run/data/EEGMeditation"
if [ -n "$db" ]; then cp "$db" "$run/data/EEGMeditation/meditation.db"; else : > "$run/data/EEGMeditation/meditation.db"; fi

display=
xvfb=
ffmpeg_pid=
cleanup() {
  if [ -n "$ffmpeg_pid" ]; then kill -INT "$ffmpeg_pid" 2>/dev/null; wait "$ffmpeg_pid" 2>/dev/null || true; fi
  if [ -n "$xvfb" ]; then kill "$xvfb" 2>/dev/null; wait "$xvfb" 2>/dev/null || true; fi
}
trap cleanup EXIT
# A free display is ours once its lock file holds our Xvfb's pid: two runs that pick the same one at once leave one
# Xvfb without it, and that run tries the next.
for n in $(seq 90 130); do
  [ -e "/tmp/.X11-unix/X$n" ] || [ -e "/tmp/.X$n-lock" ] && continue
  Xvfb ":$n" -screen 0 1080x2344x24 -nolisten tcp </dev/null >"$run/xvfb.log" 2>&1 &
  xvfb=$!
  for _ in $(seq 50); do
    [ -S "/tmp/.X11-unix/X$n" ] || ! kill -0 "$xvfb" 2>/dev/null && break
    sleep 0.1
  done
  if kill -0 "$xvfb" 2>/dev/null && [ "$(tr -d ' \n' <"/tmp/.X$n-lock" 2>/dev/null)" = "$xvfb" ]; then display=:$n; break; fi
  kill "$xvfb" 2>/dev/null || true; wait "$xvfb" 2>/dev/null || true; xvfb=
done
[ -n "$display" ] || { echo "no free X display in :90-:130"; exit 1; }

if [ -z "$NO_RECORD" ]; then
  date +%s.%N > "$out/video_start_epoch"
  ffmpeg -hide_banner -nostdin -loglevel warning -stats -f x11grab -draw_mouse 0 -framerate 30 -video_size 1080x2344 \
    -i "$display.0+0,0" -c:v libx264 -preset ultrafast -crf 16 -pix_fmt yuv420p "$out/screen.mkv" \
    </dev/null >"$run/ffmpeg.log" 2>&1 &
  ffmpeg_pid=$!
  # A background job starts with SIGINT ignored, until ffmpeg sets its handler, which it does before creating the
  # file: a SIGINT before that (an app that fails at once) is lost, and cleanup's wait never ends.
  for _ in $(seq 50); do [ -e "$out/screen.mkv" ] && break; sleep 0.1; done
fi

cd "$repo"
status=0
EEG_VIDEO_RUN=$run EEG_VIDEO_DISPLAY=$display DISPLAY=$display HOME=$run/home KIVY_HOME=$run/kivy \
  XDG_DATA_HOME=$run/data LC_ALL=C.UTF-8 LANGUAGE= PYTHONPATH="$repo:$here" KIVY_NO_ARGS=1 KIVY_METRICS_DENSITY=2.75 LP_NUM_THREADS=4 \
  SDL_AUDIODRIVER=disk SDL_DISKAUDIOFILE="$out/audio.raw" \
  $EEG_VIDEO_WRAP "$python" "$here/$script" "$out" </dev/null >"$run/run.log" 2>&1 || status=$?
[ -s "$run/data/EEGMeditation/meditation.db" ] && "$python" "$here/dbcopy.py" "$run/data/EEGMeditation/meditation.db" "$out/end.db"
grep -E '^\[scene|^\[demo_db|^\[cards|MEMORY PEAK|CPU TIME|Error|Traceback' "$run/run.log" | grep -v 'Logging error' | tail -40
[ "$status" -eq 0 ] || { echo "exit $status; the end of $run/run.log:"; tail -5 "$run/run.log"; }
exit $status
