/**
 * Node adapter for the m2m-beatmap reader: a package directory on disk, SHA-256 from
 * node:crypto. Everything else is in m2m-beatmap.ts.
 *
 *     import { loadPackage, audioPath } from "./node.ts";
 *     const pkg = await loadPackage("out/pkg");
 *     const map = await pkg.loadMap("drums.kick.easy");
 *     audioPath("out/pkg", pkg);  // absolute path of the audio to play, or null
 */

import { createHash } from "node:crypto";
import { readFile } from "node:fs/promises";
import { resolve } from "node:path";
import { checkRelativePath, openPackage } from "./m2m-beatmap.ts";
import type { Package, PackageSource, ReaderOptions } from "./m2m-beatmap.ts";

export function sha256Hex(bytes: Uint8Array): string {
  return createHash("sha256").update(bytes).digest("hex");
}

/** Files of a package directory. Paths come from the manifest; the reader checks them first. */
export function directorySource(root: string): PackageSource {
  return { read: (rel) => readFile(resolve(root, rel)) };
}

/** Reads and checks root/manifest.json; maps and the song are read on demand. */
export function loadPackage(
  root: string,
  options: Omit<ReaderOptions, "sha256"> = {},
): Promise<Package> {
  return openPackage(directorySource(root), { ...options, sha256: sha256Hex });
}

/** The audio file to play, as an absolute path; null when the package carries none. */
export function audioPath(root: string, pkg: Package): string | null {
  if (pkg.audioFile === null) return null;
  checkRelativePath(pkg.audioFile, "manifest.json audio.file");
  return resolve(root, pkg.audioFile);
}
