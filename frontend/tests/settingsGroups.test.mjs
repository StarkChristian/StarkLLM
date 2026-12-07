import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { SETTINGS_GROUPS, groupSections, groupOf, searchSections } from "../src/utils/settingsGroups.js";

// the ids of the SECTIONS list of Settings.jsx
const src = readFileSync(new URL("../src/components/Settings.jsx", import.meta.url), "utf8");
const IDS = [...src.slice(src.indexOf("const SECTIONS"), src.indexOf("];", src.indexOf("const SECTIONS"))).matchAll(/id: \x27([\w-]+)\x27/g)].map((m) => m[1]);

test("every settings page is in exactly one group", () => {
  assert.ok(IDS.length > 15);
  const placed = SETTINGS_GROUPS.flatMap((g) => g.items);
  assert.equal(new Set(placed).size, placed.length);
  assert.deepEqual([...placed].sort(), [...IDS].sort());
});

test("a page left out on this machine is left out of its group; an empty group is left out", () => {
  const sections = IDS.filter((id) => id !== "about" && id !== "account").map((id) => ({ id, label: id }));
  const groups = groupSections(sections);
  assert.equal(groups.some((g) => g.id === "about"), false);
  assert.equal(groups.flatMap((g) => g.sections).length, sections.length);
  assert.equal(groupOf(groups, "ocr").id, "documents");
});

test("a page without a group still shows (in the first group)", () => {
  const groups = groupSections([{ id: "ui", label: "Appearance" }, { id: "new-page", label: "New" }]);
  assert.deepEqual(groups[0].sections.map((s) => s.id), ["ui", "new-page"]);
});

test("the search finds pages by their name or their group name", () => {
  const groups = groupSections(IDS.map((id) => ({ id, label: id === "ocr" ? "Reading photos and scans" : id })));
  const label = (g) => ({ safety: "Privacy and safety" })[g] || g;
  assert.deepEqual(searchSections(groups, label, "scans").map((h) => h.section.id), ["ocr"]);
  assert.deepEqual(searchSections(groups, label, "safety").map((h) => h.section.id), ["privacy", "protection", "system"]);
  assert.equal(searchSections(groups, label, "  "), null);
});
