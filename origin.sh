#!/bin/sh
# Driver for Origin's native C11 target. Source and output names are caller-relative.
set -eu
root=$(CDPATH= cd -P "$(dirname -- "$0")" && pwd)
compiler="$root/build/originc"

# Anchor relative paths before bootstrapping or testing in the project root.
# A bare CC name still resolves through PATH.
case ${CC:-cc} in /*) ;; */*) export CC="$PWD/$CC" ;; esac
case ${TMPDIR:-/tmp} in /*) ;; *) export TMPDIR="$PWD/$TMPDIR" ;; esac

usage() {
    cat <<'HELP'
Origin 0.1
  ./origin.sh build                Bootstrap the compiler and check reproducibility
  ./origin.sh check FILE           Parse and type check an Origin program
  ./origin.sh emit-c FILE          Print generated C11 source
  ./origin.sh compile FILE OUTPUT  Build a native executable
  ./origin.sh run FILE [ARG...]    Compile and run, forwarding arguments and stdin
  ./origin.sh test                 Rebuild the compiler and run the tests

The compiler builds automatically on first use or after source changes.
Set CC to one C11 compiler executable. Example: ./origin.sh run examples/hello.ori
HELP
}

die() { printf 'origin: %s\n' "$1" >&2; exit 1; }
bad_usage() { usage >&2; exit 2; }
bootstrap() (cd "$root" && sh "$root/tools/bootstrap.sh" </dev/null)

command=${1:-}
case "$command" in
    help|-h|--help) usage; exit 0 ;;
    build|test)
        [ "$#" -eq 1 ] || bad_usage
        bootstrap
        if [ "$command" = test ]; then
            cd "$root"
            exec sh tools/test.sh
        fi
        exit 0 ;;
    check|emit-c) [ "$#" -eq 2 ] || bad_usage ;;
    compile) [ "$#" -eq 3 ] || bad_usage ;;
    run) [ "$#" -ge 2 ] || bad_usage ;;
    *) bad_usage ;;
esac

source_file=$2
shift 2
[ -f "$source_file" ] && [ -r "$source_file" ] || die "cannot read $source_file"
workspace=${TMPDIR:-/tmp}
if [ "$command" = compile ]; then
    [ -n "$1" ] || die "missing output filename"
    case "$1" in /*) output=$1 ;; *) output=$PWD/$1 ;; esac
    [ ! "$source_file" -ef "$output" ] || die "input and output are the same file"
    [ ! -e "$output" ] || [ -f "$output" ] || die "invalid output file: $output"
    # Build beside the destination so a successful rename publishes the whole file.
    workspace=${output%/*}
fi

# Include the directory to notice removed or renamed compiler units.
for file in "$root/origin/compiler" "$root"/origin/compiler/*.ori "$root/origin/runtime/origin.h" \
            "$root/origin/bootstrap/seed.py" "$root/tools/bootstrap.sh"; do
    if [ ! -x "$compiler" ] || [ ! -e "$file" ] || [ "$file" -nt "$compiler" ]; then
        bootstrap >/dev/null
        break
    fi
done

if [ "$command" = check ]; then
    exec "$compiler" < "$source_file" >/dev/null
fi

# A private directory keeps a stray origin.h in the caller's directory out
# of the C compiler's quoted include search and discards partial translations.
tmp=$(mktemp -d -- "$workspace/.origin.XXXXXXXX")
trap 'rm -rf -- "$tmp"' EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
trap 'exit 129' HUP
"$compiler" < "$source_file" > "$tmp/program.c"
if [ "$command" = emit-c ]; then
    cat "$tmp/program.c"
    exit 0
fi
"${CC:-cc}" -std=c11 -O2 -I"$root/origin/runtime" "$tmp/program.c" -o "$tmp/program" \
    || die "native compilation failed"
if [ "$command" = compile ]; then
    mv -f -- "$tmp/program" "$output"
else
    "$tmp/program" "$@"
fi
