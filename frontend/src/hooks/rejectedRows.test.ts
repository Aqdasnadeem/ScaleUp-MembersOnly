import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";

import { shownRejectedRows } from "./rejectedRows";

test("rejected rows that arrive after the card mounted are shown", () => {
  assert.equal(shownRejectedRows(50, 0), 0); // job still pending
  assert.equal(shownRejectedRows(50, 1), 1); // same limit, rows have now arrived
  assert.equal(shownRejectedRows(50, 120), 50); // first page
  assert.equal(shownRejectedRows(100, 120), 100); // after "Show more"
});

test("the upload result card derives the count from the limit and does not freeze it at mount", () => {
  const card = readFileSync("src/components/UploadResultCard.tsx", "utf8");
  assert.match(card, /shownRejectedRows\(limit, storedCount\)/);
  assert.doesNotMatch(card, /useState\(Math\.min\(PAGE_SIZE, storedCount\)\)/);
});
