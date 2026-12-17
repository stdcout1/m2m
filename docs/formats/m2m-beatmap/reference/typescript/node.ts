/**
 * Node adapter for the m2m-beatmap reader: a package directory on disk, SHA-256 from
 * node:crypto. Everything else is in m2m-beatmap.ts.
 *
 *     import { loadPackage, audioPath } from "./node.ts";
 *     const pkg = await loadPackage("out/pkg");
 *     const map = await pkg.loadMap("drums.kick.easy");
 *     await verifiedAudioPath("out/pkg", pkg);  // the audio to play (sha256 checked), or null
 *
 * Format 1.2: no file is read through a symbolic link that resolves outside the package, and
 * no document over LIMITS.documentBytes is read at all.
 */

import { createHash } from "node:crypto";
import { readFile, realpath, stat } from "node:fs/promises";
import { resolve, sep } from "node:path";
import { BeatmapError, checkRelativePath, LIMITS, openPackage } from "./m2m-beatmap.ts";
import type { Package, PackageSource, ReaderOptions } from "./m2m-beatmap.ts";

export function sha256Hex(bytes: Uint8Array): string {
  return createHash("sha256").update(bytes).digest("hex");
}

/**
 * Files of a package directory. Paths come from the manifest; the reader checks them first.
 * A file whose real path (symbolic links resolved) is outside the package's real directory is
 * refused, and a JSON document over the size limit is refused before it is read.
 */
export function directorySource(root: string): PackageSource {
  return {
    async read(rel) {
      const path = resolve(root, rel);
      const [real, base] = [await realpath(path), await realpath(root)];
      if (real !== base && !real.startsWith(base + sep)) {
        throw new BeatmapError(rel, "leaves the package through a symbolic link");
      }
      const size = (await stat(real)).size;
      if (rel.endsWith(".json") && size > LIMITS.documentBytes) {
        throw new BeatmapError(rel, `${size} bytes, over the limit of ${LIMITS.documentBytes}`);
      }
      return readFile(real);
    },
  };
}

/** Reads and checks root/manifest.json; maps and the song are read on demand. */
export function loadPackage(
  root: string,
  options: Omit<ReaderOptions, "sha256"> = {},
): Promise<Package> {
  return openPackage(directorySource(root), { ...options, sha256: sha256Hex });
}

/**
 * The audio file to play, as an absolute path; null when the package carries none. Its bytes
 * are not checked: before playing it, call verifiedAudioPath (format 1.2).
 */
export async function verifiedAudioPath(root: string, pkg: Package): Promise<string | null> {
  const rel = await pkg.verifyAudio();
  return rel === null ? null : resolve(await realpath(root), rel);
}

/** The audio file's absolute path, unchecked (see verifiedAudioPath); null when none. */
export function audioPath(root: string, pkg: Package): string | null {
  if (pkg.audioFile === null) return null;
  checkRelativePath(pkg.audioFile, "manifest.json audio.file");
  return resolve(root, pkg.audioFile);
}
