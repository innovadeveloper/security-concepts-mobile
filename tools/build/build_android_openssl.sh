#!/bin/sh
# Build OpenSSL from an already verified source archive. Outputs stay outside git.
set -eu

archive=${1:?Usage: build_android_openssl.sh ARCHIVE OUTPUT_DIR}
output=${2:?Usage: build_android_openssl.sh ARCHIVE OUTPUT_DIR}
ndk=${ANDROID_NDK_HOME:?Set ANDROID_NDK_HOME to an installed Android NDK}
expected=809c73022dfbda5dc7c6c6908cb838d59cbbace61c02f4e6b5cbf0b3c456ca03
actual=$(shasum -a 256 "$archive" | awk '{print $1}')
[ "$actual" = "$expected" ] || { echo 'OpenSSL archive digest mismatch' >&2; exit 1; }
mkdir -p "$output"
output=$(cd "$output" && pwd)
work=$(mktemp -d "${TMPDIR:-/tmp}/adjoe-openssl.XXXXXXXX")
trap 'rm -rf "$work"' EXIT HUP INT TERM
export ANDROID_NDK_ROOT="$ndk"
toolchain="$ndk/toolchains/llvm/prebuilt/darwin-x86_64/bin"
[ -d "$toolchain" ] || { echo 'Android NDK macOS toolchain not found' >&2; exit 1; }
export PATH="$toolchain:$PATH"
for pair in 'arm64-v8a:android-arm64' 'armeabi-v7a:android-arm'; do
    abi=${pair%%:*}
    target=${pair#*:}
    mkdir -p "$work/$abi"
    tar -xzf "$archive" -C "$work/$abi" --strip-components 1
    (
        cd "$work/$abi"
        ./Configure "$target" -D__ANDROID_API__=29 no-shared no-tests no-apps --prefix="$output/$abi"
        make -j4 build_libs
        make install_dev
    )
done
