import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";

test("the how-it-works page describes what the code really runs", () => {
  const page = readFileSync("src/app/how-it-works/page.tsx", "utf8");
  assert.doesNotMatch(page, /Isolation Forest|Gemini \(planned\)|not currently connected|scripted answers/);
  assert.match(page, /z-score of 3 or more against the previous 28 days/);
  assert.match(page, /at least 50% and 10 units/);
  assert.match(page, /Sales time-series forecasting \(planned\)/);
});
