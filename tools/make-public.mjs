// Make the public edition's pack sources: the same entries and stats as the full build, with no text
// taken from the books. Descriptions become a book and page reference, and the Core Rulebook's own
// characters (the npcs pack) are left out.
//
//   node tools/make-public.mjs <full packs/_source dir> <out dir>
import fs from "node:fs";
import path from "node:path";

const [inDir, outDir] = process.argv.slice(2);
const MODULE_ID = "runequestcompendiumfoundry";
const SKIP = new Set(["npcs", "summary"]);
const MAX_TEXT = 120; // no other text in the data is this long, so anything longer is a leak

const esc = (s) => String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
const refOf = (flags) => (flags?.book && flags.page ? `<p>See <em>${esc(flags.book)}</em>, p. ${flags.page}.</p>` : "");
/** The Runes / points / range line of a spell: game stats, not prose. */
const statLines = (html) => (String(html ?? "").match(/<p class="rqg-spell-(?:runes|stats)">.*?<\/p>/gs) ?? []).join("");

function clean(doc, inherited) {
  const flags = doc.flags?.[MODULE_ID];
  const ref = refOf(flags) || inherited || "";
  if (flags?.description) flags.description = statLines(flags.description) + ref;
  const s = doc.system;
  if (s) {
    if (s.description) s.description = ref;
    if (s.background?.biography) s.background.biography = ref;
    if (s.holyDays) s.holyDays = "";
    // the first paragraph is this module's own instruction; the rest quotes the homeland write-up
    if (s.wizardInstructions) s.wizardInstructions = s.wizardInstructions.match(/^<p>.*?<\/p>/s)?.[0] ?? "";
  }
  if (doc.text?.content) doc.text.content = statLines(doc.text.content) + ref;
  for (const coll of ["items", "pages"]) for (const child of doc[coll] ?? []) clean(child, ref);
}

function leaks(value, where, found) {
  if (typeof value === "string") {
    const text = value.replace(/<p class="rqg-spell-[^>]*>.*?<\/p>/gs, "").replace(/<[^>]+>/g, "");
    if (text.length > MAX_TEXT && !where.endsWith(".wizardInstructions")) found.push(`${where}: ${text.slice(0, 80)}`);
  } else if (value && typeof value === "object") for (const k of Object.keys(value)) leaks(value[k], `${where}.${k}`, found);
}

fs.mkdirSync(outDir, { recursive: true });
let total = 0;
const found = [];
for (const file of fs.readdirSync(inDir).filter((f) => f.endsWith(".json")).sort()) {
  const name = path.basename(file, ".json");
  if (SKIP.has(name)) continue;
  const docs = JSON.parse(fs.readFileSync(path.join(inDir, file), "utf8"));
  for (const doc of docs) clean(doc);
  leaks(docs, name, found);
  fs.writeFileSync(path.join(outDir, file), JSON.stringify(docs));
  total += docs.filter((d) => !d._key.startsWith("!folders")).length;
}
if (found.length) {
  console.error(`Possible book text left in ${found.length} places:\n${found.slice(0, 20).join("\n")}`);
  process.exit(1);
}
console.log(`public: ${total} documents, no book text`);
