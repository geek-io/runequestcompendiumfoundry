// Build the installable public edition in dist/public from public/_source (see make-public.mjs).
//
//   npm install && npm run build:public
import { execFileSync } from "node:child_process";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const root = path.join(path.dirname(fileURLToPath(import.meta.url)), "..");
const out = path.join(root, "dist", "public");
const src = path.join(root, "public", "_source");

fs.rmSync(out, { recursive: true, force: true });
fs.mkdirSync(out, { recursive: true });
for (const f of ["README.md", "LICENSE", "assets", "lang", "scripts", "styles", "templates"]) {
  fs.cpSync(path.join(root, f), path.join(out, f), { recursive: true });
}

// The manifest lists only the packs the public edition has.
const manifest = JSON.parse(fs.readFileSync(path.join(root, "module.json"), "utf8"));
const has = (name) => fs.existsSync(path.join(src, `${name}.json`));
manifest.packs = manifest.packs.filter((p) => has(p.name));
const prune = (folder) => {
  folder.packs = (folder.packs ?? []).filter(has);
  for (const f of folder.folders ?? []) prune(f);
};
manifest.packFolders.forEach(prune);
fs.writeFileSync(path.join(out, "module.json"), JSON.stringify(manifest, null, 2) + "\n");

fs.cpSync(src, path.join(out, "packs", "_source"), { recursive: true });
execFileSync(process.execPath, [path.join(root, "tools", "build-packs.mjs"), out], { stdio: "inherit" });
fs.rmSync(path.join(out, "packs", "_source"), { recursive: true });
