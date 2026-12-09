#!/usr/bin/env bash
set -euo pipefail

output_dir=assets/rendercv/rendercv_output
pdf="$output_dir/Dinh_Xuan_Hung_CV.pdf"
build_dir=$(mktemp -d)
trap 'rm -rf -- "$build_dir"' EXIT

cp cv_latex/cv-llt.tex cv_latex/settings.sty cv_latex/photo.jpg "$build_dir/"
LC_ALL=C python3 bin/prepare_cv_latex.py "$build_dir"

export FORCE_SOURCE_DATE=1 SOURCE_DATE_EPOCH=0 TZ=UTC
args=(-pdf -interaction=nonstopmode -file-line-error -halt-on-error -no-shell-escape cv-llt.tex)
if [[ -z ${CV_TEXLIVE_IMAGE:-} ]] && command -v latexmk >/dev/null; then
  (cd "$build_dir" && latexmk "${args[@]}")
else
  docker run --rm --user "$(id -u):$(id -g)" --network none \
    -e FORCE_SOURCE_DATE -e SOURCE_DATE_EPOCH -e TZ -e HOME=/tmp -e TEXMFVAR=/tmp/texmf-var \
    -v "$build_dir:/cv" -w /cv --entrypoint latexmk \
    "${CV_TEXLIVE_IMAGE:-ghcr.io/xu-cheng/texlive-alpine:latest}" "${args[@]}"
fi
test -s "$build_dir/cv-llt.pdf"

# Preserve older download paths with copies of the published PDF.
mkdir -p "$output_dir" assets/pdf
cp "$build_dir/cv-llt.pdf" "$pdf"
cp "$pdf" assets/pdf/new-cv.pdf
cp "$pdf" cv_latex/new-cv.pdf
