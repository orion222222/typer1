// Renames a TypeType-Frontend checkout to FluxTube. Runs on every build, so nothing renamed is
// ever stored: an update is a new upstream commit plus this script.
//
//   node scripts/rebrand.mjs <checkout>
//
// Only what people read is renamed. Package names, CSS classes, storage keys and API paths keep
// "typetype", because the code and the server depend on them. So do the places that talk about the
// TypeType project itself: who made it, who gets the donations, its TV app, its backup format, its
// plugins and its privacy notes.
import { cpSync, existsSync, readdirSync, readFileSync, writeFileSync } from "node:fs";
import { join, relative } from "node:path";

const NAME = "FluxTube";
const root = process.argv[2];
if (!root || !existsSync(join(root, "apps/web"))) {
  console.error("usage: rebrand.mjs <TypeType-Frontend checkout>");
  process.exit(1);
}
const web = join(root, "apps/web");
const brand = join(import.meta.dirname, "../brand");

const KEEP_MESSAGES = [
  /^shell_(built_by_community|support_typetype)$/,
  /^portability_guide_typetype_/,
  /^ui_typetype_backup$/,
  /^privacy_/,
  /^(admin|settings)_plugins_/,
  /^(tv_|device_link_|admin_device_login_|release_notice_tv_)/,
];
const KEEP_SOURCES = [
  "src/lib/portability-catalog.ts",
  "src/lib/privacy-links.ts",
  "src/routes/privacy.tsx",
  "src/hooks/use-sponsorblock-editor.ts",
];

// "TypeType" on its own, and not the start of a component's name such as TypeType-Server.
const WORD = /\bTypeType\b(?!-[A-Z])/g;

function edit(path, change) {
  const before = readFileSync(path, "utf8");
  const after = change(before);
  if (after !== before) writeFileSync(path, after);
  return after !== before;
}

function walk(dir) {
  return readdirSync(dir, { withFileTypes: true }).flatMap((entry) =>
    entry.isDirectory() ? walk(join(dir, entry.name)) : [join(dir, entry.name)],
  );
}

const changed = new Set();
const mark = (path, did) => did && changed.add(relative(web, path));

for (const file of readdirSync(join(web, "messages")).filter((name) => name.endsWith(".json"))) {
  const path = join(web, "messages", file);
  mark(path, edit(path, (text) => {
    const rename = (value, key) => {
      if (typeof value === "string") {
        return KEEP_MESSAGES.some((rule) => rule.test(key)) ? value : value.replace(WORD, NAME);
      }
      if (Array.isArray(value)) return value.map((item) => rename(item, key));
      if (value && typeof value === "object") {
        return Object.fromEntries(
          Object.entries(value).map(([name, item]) => [name, rename(item, key || name)]),
        );
      }
      return value;
    };
    return `${JSON.stringify(rename(JSON.parse(text), ""), null, 2)}\n`;
  }));
}

// In code, only a whole string or JSX text that is exactly the name.
for (const path of walk(join(web, "src"))) {
  const name = relative(web, path);
  if (!/\.tsx?$/.test(path) || /\.test\./.test(path) || KEEP_SOURCES.includes(name)) continue;
  mark(path, edit(path, (text) =>
    text
      .replace(/(["'`])TypeType\1/g, `$1${NAME}$1`)
      .replace(/^(\s*)TypeType(\s*)$/gm, `$1${NAME}$2`)
      .replace(/(["'`])TYPETYPE\1/g, `$1${NAME.toUpperCase()}$1`)
      .replace(/^(\s*)TYPETYPE(\s*)$/gm, `$1${NAME.toUpperCase()}$2`),
  ));
}

for (const name of ["index.html", "public/app.webmanifest"]) {
  mark(join(web, name), edit(join(web, name), (text) => text.replace(WORD, NAME)));
}

// Every picture in brand/ must still replace one of upstream's.
const missing = [];
for (const file of readdirSync(brand)) {
  const target = join(web, "public", file);
  if (!existsSync(target)) missing.push(`public/${file}`);
  cpSync(join(brand, file), target);
}

// If upstream moves one of these, stop: a failed update keeps the last good FluxTube online, and a
// half-renamed one would not.
for (const name of [
  "index.html",
  "public/app.webmanifest",
  "messages/en.json",
  "src/components/navbar.tsx",
  "src/hooks/use-document-title.ts",
]) {
  if (!changed.has(name)) missing.push(name);
}
if (missing.length) {
  console.error(`[rebrand] upstream changed, nothing to rename in: ${missing.join(", ")}`);
  process.exit(1);
}
console.log(`[rebrand] ${NAME}: ${changed.size} files renamed`);
