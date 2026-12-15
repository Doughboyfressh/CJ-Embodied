#!/bin/sh
# Driver for the native C11 and Fabric targets. Paths are caller-relative.
set -eu
root=$(CDPATH= cd -P "$(dirname -- "$0")" && pwd)
compiler="$root/build/originc"
fabric="$root/build/fabric"

# Anchor relative paths before bootstrapping or testing in the project root.
# A bare CC name still resolves through PATH.
case ${CC:-cc} in /*) ;; */*) export CC="$PWD/$CC" ;; esac
case ${TMPDIR:-/tmp} in /*) ;; *) export TMPDIR="$PWD/$TMPDIR" ;; esac

usage() {
    cat <<'HELP'
Origin 0.1
  ./origin.sh build                       Bootstrap Origin and Fabric
  ./origin.sh check FILE                  Parse and type check an Origin program
  ./origin.sh emit-c FILE                 Print generated C11 source
  ./origin.sh compile FILE OUTPUT         Build a native executable
  ./origin.sh run FILE [ARG...]           Compile and run natively
  ./origin.sh emit-fabric FILE            Write binary FAB1 bytecode to stdout
  ./origin.sh run-fabric FILE [ARG...]    Compile and run on Fabric
  ./origin.sh exec-fabric IMAGE [ARG...]  Run an existing FAB1 image on Fabric
  ./origin.sh test                        Rebuild and run the tests

Use cj/kernel as FILE to compile all parts of the learning kernel.
Tools build automatically on first use or after source changes.
Set CC to one C11 compiler executable. Use FABRIC_FUEL to limit guest steps
and FABRIC_STATS=1 to report counts. Example: ./origin.sh run-fabric examples/hello.ori
HELP
}

die() { printf 'origin: %s\n' "$1" >&2; exit 1; }
bad_usage() { usage >&2; exit 2; }
bootstrap() (cd "$root" && sh "$root/tools/bootstrap.sh" </dev/null)

fresh() {
    binary=$1
    shift
    [ -x "$binary" ] || return 1
    for file in "$@" "$root/cj/origin/runtime/origin.h" "$root/tools/bootstrap.sh"; do
        [ -e "$file" ] || return 1
        [ ! "$file" -nt "$binary" ] || return 1
    done
}

compiler_ready() {
    fresh "$compiler" "$root/cj/origin/compiler" "$root"/cj/origin/compiler/*.ori \
        "$root/cj/origin/bootstrap/seed.py"
}

fabric_ready() {
    fresh "$fabric" "$root/cj/fabric" "$root"/cj/fabric/*.c "$root"/cj/fabric/*.h
}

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
    check|emit-c|emit-fabric) [ "$#" -eq 2 ] || bad_usage ;;
    compile) [ "$#" -eq 3 ] || bad_usage ;;
    run|run-fabric|exec-fabric) [ "$#" -ge 2 ] || bad_usage ;;
    *) bad_usage ;;
esac

source_file=$2
shift 2
# Keep the earlier single-file command lines working after the source move.
kernel_dir=
if [ "$command" != exec-fabric ]; then
    if [ ! -e "$source_file" ] && [ "$(dirname -- "$source_file")" -ef "$root/cj" ]; then
        case ${source_file##*/} in
            kernel.ori) source_file="$root/cj/kernel" ;;
            terra.ori) source_file="$root/cj/terra/world.ori" ;;
        esac
    fi
    if [ "$source_file" -ef "$root/cj/kernel" ]; then kernel_dir=$source_file; fi
fi
[ -n "$kernel_dir" ] || { [ -f "$source_file" ] && [ -r "$source_file" ]; } || die "cannot read $source_file"
workspace=${TMPDIR:-/tmp}
if [ "$command" = compile ]; then
    [ -n "$1" ] || die "missing output filename"
    case "$1" in /*) output=$1 ;; *) output=$PWD/$1 ;; esac
    [ ! "$source_file" -ef "$output" ] || die "input and output are the same file"
    if [ -n "$kernel_dir" ]; then
        for part in "$kernel_dir"/*.ori; do
            [ ! "$part" -ef "$output" ] || die "cannot overwrite a kernel source"
        done
    fi
    [ ! -e "$output" ] || [ -f "$output" ] || die "invalid output file: $output"
    # Build beside the destination so a successful rename publishes the whole file.
    workspace=${output%/*}
fi

# Once Fabric is built, running an image has no compiler dependency.
case "$command" in
    exec-fabric)
        fabric_ready || bootstrap >/dev/null
        exec "$fabric" "$source_file" "$@"
        ;;
    run-fabric)
        if ! compiler_ready || ! fabric_ready; then bootstrap >/dev/null; fi
        ;;
    *) compiler_ready || bootstrap >/dev/null ;;
esac

if [ "$command" = check ] && [ -z "$kernel_dir" ]; then
    exec "$compiler" < "$source_file" >/dev/null
fi

# A private directory keeps a stray origin.h in the caller's directory out
# of the C compiler's quoted include search and discards partial translations.
tmp=$(mktemp -d -- "$workspace/.origin.XXXXXXXX")
trap 'rm -rf -- "$tmp"' EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
trap 'exit 129' HUP
if [ -n "$kernel_dir" ]; then
    source_file="$tmp/kernel.ori"
    python3 -I "$root/cj/host/sources.py" "$kernel_dir" > "$source_file"
fi
case "$command" in
    check) "$compiler" < "$source_file" >/dev/null; exit 0 ;;
    emit-fabric|run-fabric)
        "$compiler" --fabric < "$source_file" > "$tmp/program.fab"
        if [ "$command" = emit-fabric ]; then
            cat "$tmp/program.fab"
        else
            "$fabric" "$tmp/program.fab" "$@"
        fi
        exit 0
        ;;
esac
"$compiler" < "$source_file" > "$tmp/program.c"
if [ "$command" = emit-c ]; then
    cat "$tmp/program.c"
    exit 0
fi
"${CC:-cc}" -std=c11 -O2 -I"$root/cj/origin/runtime" "$tmp/program.c" -o "$tmp/program" \
    || die "native compilation failed"
if [ "$command" = compile ]; then
    mv -f -- "$tmp/program" "$output"
else
    "$tmp/program" "$@"
fi
