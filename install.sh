#!/bin/sh
# Per-user binary installation. No sudo, compiler, shell profile edits or model downloads.
set -eu
umask 022
version=v4.2.0-beta.2
engine_sha=ed8b26168035c23abe4579660bfae738fd07b56e61271ed499068ebee536a015
frontend_sha=b9769f297f63d2bdad450464a9e56fdca4838e1800523083c9d513820bd8d377
prefix=${QWEN4M1_PREFIX:-"$HOME/.local"}
base="$prefix/share/qwen4m1"
dest="$base/$version"
bin="$prefix/bin/qwen4m1"
fail() { printf 'qwen4m1: %s\n' "$*" >&2; exit 1; }
case "$prefix" in /*) ;; *) fail "QWEN4M1_PREFIX must be an absolute path";; esac
[ "$(uname -s)-$(uname -m)" = Darwin-arm64 ] || fail "Requires Apple Silicon macOS."
sw_vers -productVersion | awk -F. '$1 > 26 || ($1 == 26 && $2 >= 4) { ok=1 } END {exit !ok}' || fail "Requires macOS 26.4 or later."
mkdir -p "$base" "$prefix/bin"
if [ -e "$bin" ] || [ -L "$bin" ]; then
    case "$(readlink "$bin" || true)" in "$base"/v*/qwen4m1) ;; *) fail "Refusing to replace $bin";; esac
fi
stage=$(mktemp -d "$base/.install.XXXXXXXX")
trap 'rm -rf "$stage"' EXIT
trap 'exit 1' HUP INT TERM
fetch() {
    if [ -n "${QWEN4M1_ARCHIVES:-}" ]; then
        cp "$QWEN4M1_ARCHIVES/$1" "$stage/$1"
    else
        curl -fLsS --retry 3 --proto '=https' --proto-redir '=https' "$2" -o "$stage/$1"
    fi
    [ "$(shasum -a 256 "$stage/$1" | awk '{print $1}')" = "$3" ] || fail "Checksum mismatch for $1"
}
if [ ! -d "$dest" ]; then
    echo "Downloading qwen4m1 $version for arm64..."
    fetch qwen4m1-arm64.tar.gz "https://github.com/semsturgut/qwen4m1/releases/download/$version/qwen4m1-arm64.tar.gz" "$engine_sha"
    echo "Downloading the pinned Splash-M1 Python frontend..."
    fetch frontend.tar.gz "https://github.com/paperniuk/splash/releases/download/1.8.0-m1/splash-1.8.0-m1-arm64-macos26.tar.gz" "$frontend_sha"
    mkdir -p "$stage/app/frontend"
    tar -xzf "$stage/qwen4m1-arm64.tar.gz" -C "$stage/app"
    tar -xzf "$stage/frontend.tar.gz" -C "$stage/app/frontend" --strip-components 1
    SPLASH_M1_RELEASE="$stage/app/frontend" "$stage/app/qwen4m1" --version
    mv "$stage/app" "$dest"
fi
SPLASH_M1_RELEASE="$dest/frontend" "$dest/qwen4m1" --version >/dev/null
ln -s "$dest/qwen4m1" "$stage/cli"
mv -fh "$stage/cli" "$bin"
printf 'Installed %s\n' "$bin"
case ":$PATH:" in *":$prefix/bin:"*) ;; *) printf 'Add to your PATH with  export PATH="%s/bin:$PATH"\n' "$prefix";; esac
echo "Next run qwen4m1 pull and then qwen4m1 serve."
