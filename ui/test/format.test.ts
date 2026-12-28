import assert from "node:assert/strict";
import { test } from "node:test";

import { esc, fmt, money } from "../src/format.js";

test("fmt prints each kind the way the dashboard does", () => {
  assert.equal(fmt(99441, "num"), "99,441");
  assert.equal(fmt(1234.5, "money"), "1,234.50");
  assert.equal(fmt(0.0712, "pct"), "7.1%");
  assert.equal(fmt(4.09, ""), "4.09");
  assert.equal(fmt(null, "num"), "-");
  assert.equal(fmt(undefined, "money"), "-");
});

test("money prints whole reais for the notes panel", () => {
  assert.equal(money(987654.32), "R$987,654");
  assert.equal(money(0), "R$0");
});

test("esc closes the three characters that would break the markup", () => {
  assert.equal(esc("<b>&</b>"), "&lt;b&gt;&amp;&lt;/b&gt;");
  assert.equal(esc("SP"), "SP");
});
