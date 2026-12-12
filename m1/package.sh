#!/bin/sh
# Package only the native runtime, client, and notices. Run at the repo root.
set -eu
out=${1:?Specify an output tar.gz path}
test -x build/splash
test -s build/splash.metallib
test -s build/host-step.metallib
COPYFILE_DISABLE=1 tar -czf "$out" LICENSE THIRD_PARTY_NOTICES UPSTREAM.md qwen4m1 \
  m1/start.py m1/ud.py build/engine/BuildIdentity.hpp build/splash \
  build/splash.metallib build/host-step.metallib
shasum -a 256 "$out"
