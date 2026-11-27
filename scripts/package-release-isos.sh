#!/usr/bin/env bash
# Package every built ISO as a Store-mode, multi-volume 7z archive.
# Keep every uploaded volume below GitHub's 2 GiB per-asset limit.
# Verify the archive and the ISO data before deleting the source ISO.
#
# Usage: scripts/package-release-isos.sh [OUTPUT_DIR]
#
# Environment:
#   VOLUME_BYTES      maximum size requested for each volume
#                     (default 1887436800 = 1800 MiB)
#   MAX_ASSET_BYTES   GitHub per-asset limit (default 2147483648)
#   SEVEN_ZIP         7-Zip executable (default: 7z)
set -euo pipefail
shopt -s nullglob

readonly DEFAULT_ASSET_LIMIT=2147483648
readonly DEFAULT_VOLUME_BYTES=1887436800

MAX_ASSET_BYTES=${MAX_ASSET_BYTES:-$DEFAULT_ASSET_LIMIT}
VOLUME_BYTES=${VOLUME_BYTES:-$DEFAULT_VOLUME_BYTES}
SEVEN_ZIP=${SEVEN_ZIP:-7z}

die() {
    echo "package-release-isos: $*" >&2
    exit 1
}

is_positive_integer() {
    [[ $1 =~ ^[1-9][0-9]*$ ]]
}

is_positive_integer "$MAX_ASSET_BYTES" ||
    die "MAX_ASSET_BYTES must be a positive integer, got: $MAX_ASSET_BYTES"
is_positive_integer "$VOLUME_BYTES" ||
    die "VOLUME_BYTES must be a positive integer, got: $VOLUME_BYTES"
(( VOLUME_BYTES < MAX_ASSET_BYTES )) ||
    die "VOLUME_BYTES ($VOLUME_BYTES) must be strictly below MAX_ASSET_BYTES ($MAX_ASSET_BYTES)"
command -v "$SEVEN_ZIP" >/dev/null 2>&1 ||
    die "7-Zip executable not found: $SEVEN_ZIP"
command -v sha256sum >/dev/null 2>&1 || die "sha256sum is required"

script_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
out_dir=${1:-${OUTPUT_DIR:-"$script_dir/../output"}}
[[ -d $out_dir ]] || die "output directory not found: $out_dir"
cd -- "$out_dir"

isos=( *.iso )
(( ${#isos[@]} > 0 )) || die "no ISO files found in $out_dir"

for iso in "${isos[@]}"; do
    checksum_file=${iso}.sha256
    archive=${iso%.iso}.7z
    manifest=${archive}.parts.sha256

    [[ -f $checksum_file ]] ||
        die "missing original ISO checksum file: $checksum_file"
    original_hash=$(awk 'NR == 1 { print $1 }' "$checksum_file")
    [[ $original_hash =~ ^[0-9a-f]{64}$ ]] ||
        die "could not read a SHA-256 digest from $checksum_file"
    echo "==> Verifying original ISO checksum: $iso"
    sha256sum --check -- "$checksum_file" ||
        die "original ISO checksum mismatch; refusing to package $iso"

    size=$(stat -c%s -- "$iso")
    (( size > 0 )) || die "refusing to package an empty ISO: $iso"

    # Remove stale output from an earlier attempt without touching the ISO.
    stale=( "${archive}."[0-9]* "$archive" "$manifest" )
    if (( ${#stale[@]} > 0 )); then
        rm -f -- "${stale[@]}"
    fi

    echo "==> Creating Store-mode 7z volumes for $iso"
    "$SEVEN_ZIP" a -t7z -mx=0 -mmt=on -v"$VOLUME_BYTES" \
        "$archive" "$iso"

    volumes=()
    for candidate in "${archive}."[0-9]*; do
        [[ -f $candidate ]] || continue
        suffix=${candidate##*.}
        [[ $suffix =~ ^[0-9]{3,}$ ]] || continue
        volumes+=("$candidate")
    done
    (( ${#volumes[@]} > 0 )) ||
        die "7-Zip did not create numbered volumes for $iso"

    for volume in "${volumes[@]}"; do
        volume_size=$(stat -c%s -- "$volume")
        (( volume_size > 0 )) || die "volume is empty: $volume"
        (( volume_size < MAX_ASSET_BYTES )) ||
            die "$volume is $volume_size bytes; it reaches GitHub's asset limit"
    done

    echo "==> Testing archive integrity using ${volumes[0]}"
    "$SEVEN_ZIP" t "${volumes[0]}"
    echo "==> Verifying archived ISO data against $checksum_file"
    archive_hash=$("$SEVEN_ZIP" e -so "${volumes[0]}" "$iso" | sha256sum | awk '{print $1}')
    [[ $archive_hash == "$original_hash" ]] ||
        die "archived ISO checksum $archive_hash does not match $original_hash"

    echo "==> Writing SHA-256 manifest for ${#volumes[@]} archive volume(s)"
    manifest_tmp=$(mktemp -- ".${manifest}.XXXXXX")
    sha256sum -- "${volumes[@]}" > "$manifest_tmp"
    chmod 0644 -- "$manifest_tmp"
    mv -- "$manifest_tmp" "$manifest"

    # Validate the just-written manifest before removing the source ISO.
    sha256sum --check -- "$manifest"

    rm -- "$iso"
    echo "    packaged $iso into ${#volumes[@]} verified volume(s); original checksum kept"
done

echo "==> Checking all release assets against the GitHub per-file limit"
for file in *; do
    [[ -f $file ]] || continue
    file_size=$(stat -c%s -- "$file")
    (( file_size < MAX_ASSET_BYTES )) ||
        die "$file is $file_size bytes, which is not below $MAX_ASSET_BYTES"
done

remaining_isos=( *.iso )
(( ${#remaining_isos[@]} == 0 )) ||
    die "unpackaged ISO files remain: ${remaining_isos[*]}"

for checksum_file in *.iso.sha256; do
    base=${checksum_file%.iso.sha256}
    archive=${base}.7z
    volumes=( "${archive}."[0-9]* )
    (( ${#volumes[@]} > 0 )) || die "no numbered 7z volumes found for $base"
    [[ -f ${archive}.parts.sha256 ]] ||
        die "missing archive volume checksum manifest: ${archive}.parts.sha256"
done

echo "==> Release archives are ready in $out_dir"
for file in *.7z.[0-9]* *.7z.parts.sha256 *.iso.sha256; do
    [[ -f $file ]] || continue
    printf '      %-48s %s bytes\n' "$file" "$(stat -c%s -- "$file")"
done
