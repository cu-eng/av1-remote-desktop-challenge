#!/bin/sh
# Fetches and builds the pinned SVT-AV1 revision, then the test programs.
set -e
cd "$(dirname "$0")"
REV=e3d63405f9ba8219913a7276c2c47d10e5d022fe
[ -d encoder ] || { git init -q encoder; git -C encoder fetch -q --depth 1 https://gitlab.com/AOMediaCodec/SVT-AV1.git $REV; git -C encoder checkout -q FETCH_HEAD; }
cmake -S encoder -B bau/basis -G Ninja -DCMAKE_BUILD_TYPE=Release -DBUILD_SHARED_LIBS=OFF -DBUILD_APPS=OFF -DBUILD_TESTING=OFF
ninja -C bau/basis
mkdir -p bin clips/public clips/hidden entries
cp encoder/Bin/Release/libSvtAv1Enc.a bin/base.a
cc -O3 compare.c -o bin/compare -lm
cc -O2 -Iencoder/Source/API bench.c bin/base.a -o bin/bench_base -lpthread -lm
