"use strict";
// Acta T20DIC-H8 (20-dic-2026): proxy FRED con lista blanca; titular H.8 coherente con las series.
const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");

const root = path.join(__dirname, "..");
const proxy = require(path.join(root, "netlify", "functions", "fred-proxy.js"));
const h8 = fs.readFileSync(path.join(root, "index.html"), "utf8");
const h41 = fs.readFileSync(path.join(root, "Panel_1_H41_Liquidity.html"), "utf8");

const ev = (p, q, m) => ({ path: p, queryStringParameters: q, httpMethod: m || "GET" });

test("proxy: acepta las 9 series del panel por las dos rutas", () => {
  const ids = [];
  for (const m of h8.matchAll(/\["H(?:8|15)","[A-Z0-9]+","([A-Z0-9]+)"/g)) ids.push(m[1]);
  assert.equal(ids.length, 9);
  for (const id of ids) {
    assert.ok(proxy.ALLOWED_SERIES.has(id), id);
    const v = proxy.validate(ev("/fred-proxy/series/observations", { series_id: id, file_type: "json", sort_order: "asc", observation_start: "2024-01-01" }));
    assert.equal(v.error, undefined, id);
    assert.equal(v.params.get("api_key"), null);
  }
  assert.equal(proxy.validate(ev("/.netlify/functions/fred-proxy/series/observations", { series_id: "dgs10" })).error, undefined);
});

test("proxy: rechaza otras series, endpoints, parámetros y métodos", () => {
  assert.equal(proxy.validate(ev("/fred-proxy/series/observations", { series_id: "GDP" })).error[0], 403);
  assert.equal(proxy.validate(ev("/fred-proxy/series/search", { search_text: "x" })).error[0], 403);
  assert.equal(proxy.validate(ev("/fred-proxy/series/observations", { series_id: "DFF", realtime_start: "x" })).error[0], 400);
  assert.equal(proxy.validate(ev("/fred-proxy/series/observations", { series_id: "DFF" }, "POST")).error[0], 405);
});

test("proxy: la api_key del cliente se ignora", () => {
  const v = proxy.validate(ev("/fred-proxy/series/observations", { series_id: "DFF", api_key: "robada" }));
  assert.equal(v.params.get("api_key"), null);
});

test("H.8: el detalle del semáforo ya no afirma 'borrowings contained' y nombra las series en rojo", () => {
  assert.doesNotMatch(h8, /borrowings contained/);
  assert.match(h8, /⚠ en rojo: /);
  assert.match(h8, /GREEN — Healthy Transmission \(con aviso\)/);
});

test("H.4.1: reservas con 3 decimales (2,996T no se lee 3.00T)", () => {
  const m = h41.match(/function fmtM\(v\)\{[^\n]*\}/);
  const fmtM = new Function("v", m[0].replace(/^function fmtM\(v\)\{/, "").replace(/\}$/, ""));
  assert.equal(fmtM(2995713), "$2.996T");
  assert.equal(fmtM(849676), "$850B");
});
