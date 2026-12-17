#!/usr/bin/env bash
# Build the Windows GNU static libraries from the same openssl-src as Cargo.
# Run under Linux with x86_64-w64-mingw32-gcc, binutils, Perl and GNU make.
set -euo pipefail
if [ "$#" -ne 2 ]; then
    echo "Usage: $0 /path/to/openssl-src-300.6.1+3.6.3/openssl /new/prefix" >&2
    exit 2
fi
src=$(realpath "$1")
dest=$(realpath -m "$2")
test -f "$src/Configure"
test ! -e "$dest"
command -v x86_64-w64-mingw32-gcc >/dev/null
build=$(mktemp -d)
cd "$build"
perl "$src/Configure" --prefix="$dest" --openssldir=SYS\$MANAGER:\[OPENSSL\] no-shared no-module no-tests no-comp no-zlib no-zlib-dynamic --libdir=lib no-ssl3 no-md2 no-rc5 no-weak-ssl-ciphers no-camellia no-idea no-seed no-capieng mingw64 --cross-compile-prefix=x86_64-w64-mingw32- -O2 -ffunction-sections -fdata-sections -m64 -w -Wa,-mbig-obj
make -j"${JOBS:-4}" build_libs
make install_dev
test -s "$dest/lib/libcrypto.a"
test -s "$dest/lib/libssl.a"
echo "Installed static archives in $dest from $build"
