// Compile the JSON pack sources in packs/_source/<pack>/ into Foundry LevelDB compendium packs.
//
//   npm install @foundryvtt/foundryvtt-cli     (once)
//   node tools/build-packs.mjs [moduleDir]
//
// packs/_source/<pack>.json holds every document of a pack (folders, items, actors with their
// embedded items, journal entries with their pages), each carrying its LevelDB `_key`.
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { compilePack } from "@foundryvtt/foundryvtt-cli";

const here = path.dirname(fileURLToPath(import.meta.url));
const moduleDir = path.resolve(process.argv[2] ?? path.join(here, ".."));
const manifest = JSON.parse(fs.readFileSync(path.join(moduleDir, "module.json"), "utf8"));
const srcRoot = path.join(moduleDir, "packs", "_source");

let total = 0;
for (const pack of manifest.packs) {
  const srcFile = path.join(srcRoot, `${pack.name}.json`);
  const dest = path.join(moduleDir, pack.path);
  if (!fs.existsSync(srcFile)) {
    console.warn(`No sources for ${pack.name}, skipped.`);
    continue;
  }
  const docs = JSON.parse(fs.readFileSync(srcFile, "utf8"));
  const tmp = fs.mkdtempSync(path.join(os.tmpdir(), `rqgc-${pack.name}-`));
  for (const doc of docs) {
    // drop repeated embedded documents (an NPC listing the same weapon twice)
    for (const coll of ["items", "pages", "effects"]) {
      if (!Array.isArray(doc[coll])) continue;
      const seen = new Set();
      doc[coll] = doc[coll].filter((e) => !seen.has(e._id) && seen.add(e._id));
    }
  }
  for (const doc of docs) fs.writeFileSync(path.join(tmp, `${doc._id}.json`), JSON.stringify(doc));
  fs.rmSync(dest, { recursive: true, force: true });
  await compilePack(tmp, dest, { log: false });
  fs.rmSync(tmp, { recursive: true, force: true });
  const count = docs.filter((d) => !d._key.startsWith("!folders")).length;
  total += count;
  console.log(`${pack.name.padEnd(16)} ${String(count).padStart(5)} documents`);
}
console.log(`Built ${manifest.packs.length} packs, ${total} documents.`);
