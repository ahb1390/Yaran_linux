# Releases and CI artifacts

**English** ([releases.md](releases.md)) | فارسی ([releases.fa.md](releases.fa.md))

This guide explains how Yaran Linux images are built, published, downloaded,
and verified.

## Build and release artifacts

| Type | Contents | Purpose |
|---|---|---|
| **Local build** | Original ISO and its SHA-256 file | Local testing |
| **CI artifact** | Original ISO, checksum, and build log | Testing a specific workflow run |
| **GitHub release** | Multi-volume 7z archive, archive-volume checksums, and original ISO checksum | Official public distribution |

CI artifacts keep the original ISO so testers can inspect or boot it directly.
Official releases use multi-volume 7z archives to keep every individual
GitHub asset below the 2 GiB per-file limit. After the archive assets are
uploaded, the workflow appends the Windows and Linux extraction instructions
to the release description automatically.

## How release packaging works

The [Release Build workflow](https://github.com/ahb1390/Yaran_linux/actions/workflows/release.yml)
runs when a GitHub Release is published. It builds the four public editions
from the commit referenced by the release tag.

For each ISO, the packaging script:

1. Verifies the original ISO using its SHA-256 checksum.
2. Creates a multi-volume 7z archive in **Store** mode (no recompression).
3. Uses a volume size of 1800 MiB, safely below GitHub's 2 GiB asset limit.
4. Tests the archive and checks that the ISO data inside it matches the
   original ISO checksum.
5. Writes a SHA-256 manifest for every archive volume.
6. Removes the standalone ISO from the release output only after all checks
   pass. The original .iso.sha256 file is retained.

A release edition therefore publishes files like these:

- Yaran-2.0-amd64-minimal.7z.001, Yaran-2.0-amd64-minimal.7z.002,
  and any additional volume files;
- Yaran-2.0-amd64-minimal.7z.parts.sha256 — SHA-256 checksums for all
  downloaded 7z volumes;
- Yaran-2.0-amd64-minimal.iso.sha256 — SHA-256 checksum of the ISO after
  extraction.

All volumes belonging to one archive must be downloaded into the same
directory. Do not rename them or mix volumes from different editions or
releases. The workflow rejects oversized files, standalone ISO files,
missing volume manifests, broken archives, and archive payloads that do not
match the original ISO checksum.

## Downloading and extracting on Windows

1. Download every volume for the edition you want (for example,
   .7z.001, .7z.002, and so on), plus both checksum files.
2. Put all downloaded files in the same folder. Keep their original names.
3. Install or open [7-Zip](https://www.7-zip.org/).
4. In File Explorer, right-click the first volume ending in .7z.001,
   choose **7-Zip → Extract Here** or **Extract to...**. Do not try to extract
   volume .002 or later on its own.
5. After extraction, verify the ISO:
   
   ~~~cmd
   certutil -hashfile Yaran-2.0-amd64-minimal.iso SHA256
   ~~~

   Compare the printed SHA-256 value with the first value in
   Yaran-2.0-amd64-minimal.iso.sha256. Use the actual filename of the
   edition you downloaded.

The archive is already split into volumes; you do not need to join them
manually with a CMD command. 7-Zip reads the remaining volumes when they are
beside the first .7z.001 file.

## Downloading and extracting on Linux

Download all volumes and both checksum files into one directory, then run:

~~~bash
sha256sum --check Yaran-2.0-amd64-minimal.7z.parts.sha256
7z x Yaran-2.0-amd64-minimal.7z.001
sha256sum --check Yaran-2.0-amd64-minimal.iso.sha256
~~~

The first command verifies each downloaded archive volume. The second
extracts the ISO by reading the complete volume set. The final command
checks that the extracted ISO is byte-for-byte identical to the built image.
Replace the example filename with the edition you downloaded.

## Older releases that use raw ISO parts

Releases published before the 7z packaging change (including v2.1.4)
contain files named NAME.iso.part001, NAME.iso.part002, and so on.
Those older files are not 7z archives.

For those legacy releases, download all numbered ISO parts and both checksum
files. On Linux, use the compatibility helper from the repository:

~~~bash
bash scripts/join-iso-parts.sh Yaran-2.0-amd64-minimal.iso
~~~

On Windows CMD, for a two-part legacy ISO, the equivalent is:

~~~cmd
copy /b Yaran-2.0-amd64-minimal.iso.part001+Yaran-2.0-amd64-minimal.iso.part002 Yaran-2.0-amd64-minimal.iso
~~~

Then verify the reconstructed ISO with its .iso.sha256 file. This legacy
procedure is not used for new releases.

## CI and release matrices

The [Build & Validate workflow](https://github.com/ahb1390/Yaran_linux/actions/workflows/build.yml)
builds the desktop and server editions on pushes and pull requests. The
[Release Build workflow](https://github.com/ahb1390/Yaran_linux/actions/workflows/release.yml)
publishes the four public editions when a release is published.

| Image config | Build & Validate | Release Build |
|---|---|---|
| Yaran-2.0-amd64-minimal.json | ✅ | ✅ |
| Yaran-2.0-amd64-extended.json | ✅ | ✅ |
| Yaran-2.0-arm64.json | ✅ | ✅ |
| Yaran-Server-2.0-amd64.json | ✅ | ✅ |
| Yaran-2.0-amd64.json (legacy desktop) | ✅ | ❌ intentionally excluded |

The legacy desktop manifest remains built and tested on every push to
main, but is intentionally not published. It was not part of the public
edition set in the earlier releases.

The workflow and release matrix are covered by
tests/test_release_workflows.py; the real 7z packaging and extraction
round-trip are covered by tests/test_release_packages.py.

## Cutting a release (maintainers)

1. Confirm the target commit is green and all four release image builds pass.
2. Check that the release tag points at the intended commit.
3. Create and publish the GitHub Release. Draft releases do not trigger the
   workflow.
4. Wait for the Release Build workflow to finish and confirm each edition
   has all numbered .7z.00N volumes plus both checksum files.
5. Download one complete archive set, extract it, and verify its ISO
   checksum before announcing the release.

For CI artifacts, open the successful workflow run and use its **Artifacts**
section. Those artifacts contain the original ISO and checksum; GitHub
Release assets are the permanent public download channel.
