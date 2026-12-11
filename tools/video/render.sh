#!/bin/bash
# render.sh LANG ROOT [FIRST_STEP]: the demo video in LANG (en or ua), each step's output in its own folder under ROOT,
# the video ROOT/final/demo_LANG.mp4; then the site step copies it and its cards into site/ (and, for en, takes the
# page's screenshots). A step reruns from its inputs, so FIRST_STEP restarts a render at the step that failed or changed.
# EEG_PYTHON and EEG_VIDEO_WRAP pass through to run_scene.sh (tools/VIDEO.md).
set -e
here=$(cd "$(dirname "$0")" && pwd)
site=$(cd "$here/../.." && pwd)/site
lang=$1
case $lang in en|ua) ;; *) echo "usage: render.sh en|ua ROOT [FIRST_STEP]"; exit 2;; esac
[ -n "$2" ] || { echo "usage: render.sh en|ua ROOT [FIRST_STEP]"; exit 2; }
root=$(realpath -m "$2")
first=${3:-cards}
export EEG_VIDEO_LANG=$lang
steps=(cards demo_db s3_connect s5_tour s6_setup s7_session s8_history assemble site)
[[ " ${steps[*]} " == *" $first "* ]] || { echo "no step $first; the steps: ${steps[*]}"; exit 2; }

webp() {  # webp PNG WIDTH OUT: a page image
  ffmpeg -hide_banner -loglevel error -y -i "$1" -vf "scale=$2:-2:flags=lanczos" -c:v libwebp -quality 85 \
    -compression_level 6 "$3" </dev/null
}

go=
for step in "${steps[@]}"; do
  [ "$step" = "$first" ] && go=1
  [ -n "$go" ] || continue
  echo "=== $step $(date +%T)"
  case $step in
    cards) NO_RECORD=1 "$here/run_scene.sh" cards.py "$root/cards" ;;
    demo_db) NO_RECORD=1 "$here/run_scene.sh" demo_db.py "$root/demo_db" ;;
    s3_connect) "$here/run_scene.sh" scene_connect.py "$root/s3_connect" ;;
    s5_tour) "$here/run_scene.sh" scene_tour.py "$root/s5_tour" "$root/s3_connect/end.db" ;;
    s6_setup) "$here/run_scene.sh" scene_setup.py "$root/s6_setup" "$root/s5_tour/end.db" ;;
    s7_session) "$here/run_scene.sh" scene_session.py "$root/s7_session" "$root/s6_setup/end.db" ;;
    s8_history) "$here/run_scene.sh" scene_history.py "$root/s8_history" "$root/demo_db/end.db" ;;
    assemble) mkdir -p "$root/final"; $EEG_VIDEO_WRAP python3 "$here/assemble.py" "$root" "$root/final/demo_$lang.mp4" ;;
    site)
      mkdir -p "$site/video"
      cp "$root/final/demo_$lang.mp4" "$site/video/"
      webp "$root/cards/card_title.png" 720 "$site/img/poster-$lang.webp"
      webp "$root/cards/card_headset_5.png" 600 "$site/img/headset-$lang.webp"
      if [ "$lang" = en ]; then  # the app's screens are in English: one set of screenshots serves both pages
        NO_RECORD=1 "$here/run_scene.sh" scene_shots.py "$root/shots" "$root/demo_db/end.db"
        for shot in "$root"/shots/shot_*.png; do
          name=$(basename "$shot" .png)
          name=${name#shot_}
          webp "$shot" 600 "$site/img/${name//_/-}.webp"
        done
      fi ;;
  esac
done
echo "=== done $(date +%T)"
