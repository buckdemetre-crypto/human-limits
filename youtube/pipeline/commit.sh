#!/usr/bin/env bash
# Commit pipeline output (youtube/) straight to main, re-applying it on top of the latest main if someone else pushed meanwhile.
# usage: commit.sh none|ok|fail [step] [run url]
set -u
mode=$1; shift || true
keep=$(mktemp -d)
[ -d "youtube/batches/$BATCH_DATE" ] && cp -r "youtube/batches/$BATCH_DATE" "$keep/batch"
[ -f youtube/assets/ref_michael.wav ] && cp youtube/assets/ref_michael.wav "$keep/"
git config user.name "hub-bot"; git config user.email "hub-bot@users.noreply.github.com"
for i in 1 2 3 4 5; do
  git fetch -q origin main && git reset -q --hard origin/main
  if [ -d "$keep/batch" ]; then mkdir -p "youtube/batches/$BATCH_DATE" && cp -r "$keep/batch/." "youtube/batches/$BATCH_DATE/"; fi
  [ -f "$keep/ref_michael.wav" ] && cp "$keep/ref_michael.wav" youtube/assets/
  if [ "$mode" != none ]; then python3 youtube/pipeline/hub.py "$mode" "$@" || exit 1; fi
  python3 youtube/pipeline/lessons.py || true   # rebuild youtube/lessons.md for the next night's story task
  git add -A youtube
  git diff --cached --quiet && { echo "nothing to commit"; exit 0; }
  git commit -qm "Human Limits $BATCH_DATE: $mode" && git push -q origin HEAD:main && exit 0
  sleep $((i * 7))
done
echo "push failed"; exit 1
