import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { SETTINGS_GROUPS, groupSections, groupOf, searchItems } from "../src/utils/settingsGroups.js";
import { searchSettings } from "../src/utils/settingsSearch.js";
import { SETTINGS } from "../src/utils/settingsRegister.js";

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

const TEXTS = Object.fromEntries(SETTINGS.map((x) => [x.id, [x.id === "drive-encryption" ? "Windows drive encryption" : `the ${x.id}`, "", x.id === "drive-encryption" ? "BitLocker" : ""]]));

test("the search finds single settings and pages, and knows which page to open", () => {
  const groups = groupSections(IDS.map((id) => ({ id, label: id === "ocr" ? "Reading photos and scans" : id })));
  const label = (g) => ({ safety: "Privacy and safety" })[g] || g;
  const items = searchItems(groups, label, SETTINGS, TEXTS);
  assert.deepEqual(searchSettings(items, "bitlocker").map((h) => [h.page, h.setting]), [["protection", "drive-encryption"]]);
  assert.deepEqual(searchSettings(items, "photos").map((h) => [h.page, h.setting]), [["ocr", undefined], ["ocr", "reading-languages"]]);
  assert.ok(searchSettings(items, "privacy and safety").length > 10);
  // every page and every setting can be found
  assert.deepEqual(new Set(items.map((i) => i.page)), new Set(IDS));
  assert.deepEqual(items.filter((i) => i.setting).map((i) => i.setting).sort(), SETTINGS.map((x) => x.id).sort());
});

test("a setting whose page is not there on this machine is not found", () => {
  const items = searchItems(groupSections([{ id: "ui", label: "Appearance" }]), (g) => g, SETTINGS, TEXTS);
  assert.deepEqual(items.filter((i) => i.setting).map((i) => i.setting), ["theme", "font-size", "lucy"]);
});
