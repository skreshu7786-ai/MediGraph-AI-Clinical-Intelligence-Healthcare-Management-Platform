import assert from "node:assert/strict";
import test from "node:test";
import { SUPPORTED_LANGUAGES, TRANSLATIONS } from "../src/i18n/translations.js";

test("supports all 5 required languages: en, te, hi, ta, ml", () => {
  const codes = SUPPORTED_LANGUAGES.map((l) => l.code).sort();
  assert.deepEqual(codes, ["en", "hi", "ml", "ta", "te"]);
});

test("all 5 languages have identical non-empty translation key sets", () => {
  const baseKeys = Object.keys(TRANSLATIONS.en).sort();
  assert.ok(baseKeys.length > 80, `Expected comprehensive dictionary, got ${baseKeys.length} keys`);

  for (const { code } of SUPPORTED_LANGUAGES) {
    const dict = TRANSLATIONS[code];
    assert.ok(dict, `Missing dictionary for ${code}`);
    const keys = Object.keys(dict).sort();
    assert.deepEqual(keys, baseKeys, `Key parity mismatch for ${code}`);

    for (const k of keys) {
      assert.equal(typeof dict[k], "string", `${code}.${k} must be a string`);
      assert.ok(dict[k].trim().length > 0, `${code}.${k} must be non-empty`);
    }
  }
});

test("non-English dictionaries include native Unicode script strings", () => {
  const scriptChecks = {
    te: /[\u0C00-\u0C7F]/, // Telugu
    hi: /[\u0900-\u097F]/, // Devanagari (Hindi)
    ta: /[\u0B80-\u0BFF]/, // Tamil
    ml: /[\u0D00-\u0D7F]/, // Malayalam
  };

  for (const [code, regex] of Object.entries(scriptChecks)) {
    const sample = TRANSLATIONS[code].navDashboard;
    assert.match(sample, regex, `${code}.navDashboard should contain native script characters`);
  }
});
