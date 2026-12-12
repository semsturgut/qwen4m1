#!/bin/sh
# Run in the compiled source tree. Specialize upstream's bitwise test to the production MoE geometry.
set -eu
test -f build/engine/libsplash.a
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
sed -e 's/const Model m = makeModel(backend, shape, f, true);/auto formats4 = modelFormats(shape, f, true, false); formats4[3] = formats4[4] = Q80; const Model m = makeModel(backend, shape, formats4);/' \
    -e 's/constexpr uint32_t cycleRows = 32;/constexpr uint32_t cycleRows = 16;/' \
    -e 's/rows <= cycleRows ? places/rows <= 95 ? places/' \
    -e '/for (const MoeShape \&shape : kShapes)/,/failures += streamedExperts(backend, kFlashNextExperts/c\
      failures += streamedExperts(backend, MoeShape{2048,256,8,512}, directory.path(), {{GGUF_FMT_IQ2XXS, false}});' \
    dev/tests/engine/expert_store_test.mm > "$tmp/m1.mm"
xcrun -sdk macosx clang++ -std=c++20 -O2 -Iruntime -Idev -Idev/tests/engine -mmacosx-version-min=26.4 -fobjc-arc "$tmp/m1.mm" build/engine/libsplash.a -framework Foundation -framework Metal -framework IOKit -framework IOSurface -o "$tmp/m1"
Q4_M1_V2=1 Q4_DIRECT=1 Q4_PROFILE=1 "$tmp/m1" build/splash.metallib 2>"$tmp/profile" || { cat "$tmp/profile"; exit 1; }
grep 'qwen4m1 routed9 active' "$tmp/profile"
if [ "${Q4_SYNC_PROFILE:-}" = 1 ]; then
    python3 m1/tests/sync.py "$tmp/profile"
fi
