#!/usr/bin/env bash
set -euo pipefail

rendercv_dir=assets/rendercv
output_dir="$rendercv_dir/rendercv_output"
pdf="$output_dir/Dinh_Xuan_Hung_CV.pdf"

rendercv render _data/cv.yml --settings "$rendercv_dir/settings.yaml" \
  --design "$rendercv_dir/design.yaml" --locale-catalog "$rendercv_dir/locale.yaml"
test -s "$pdf"
rm -f "$output_dir"/*.typ

# Preserve older download paths with copies of the published PDF.
mkdir -p assets/pdf cv_latex
cp "$pdf" assets/pdf/new-cv.pdf
cp "$pdf" cv_latex/new-cv.pdf
