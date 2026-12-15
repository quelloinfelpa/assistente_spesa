// Prove delle chiamate al back-end: fetch è simulata, nessuna rete.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { afterEach, test } from "node:test";

import * as api from "../../frontend/statico/api.js";

const { ErroreApi, OPERAZIONI } = api;
const CONTRATTO = JSON.parse(
  readFileSync(new URL("../../frontend/contratto/openapi-backend.json", import.meta.url), "utf8"),
);
const fetchVera = globalThis.fetch;
afterEach(() => { globalThis.fetch = fetchVera; });

// Sostituisce fetch e restituisce l'elenco delle chiamate ricevute.
function simula(codice, corpo) {
  const chiamate = [];
  globalThis.fetch = async (percorso, opzioni) => {
    chiamate.push({ percorso, ...opzioni });
    return new Response(corpo, { status: codice });
  };
  return chiamate;
}

// ---------------- Contratto ----------------

test("le operazioni sono quelle del contratto, salute esclusa", () => {
  const attese = Object.entries(CONTRATTO.paths)
    .flatMap(([percorso, metodi]) => Object.keys(metodi).map((m) => `${m.toUpperCase()} ${percorso}`))
    .filter((o) => o !== "GET /salute");
  assert.deepEqual(Object.values(OPERAZIONI).map((o) => o.join(" ")).sort(), attese.sort());
});

test("una funzione per ogni operazione", () => {
  for (const nome of Object.keys(OPERAZIONI)) {
    assert.equal(typeof api[nome], "function", nome);
  }
});

// ---------------- Richieste ----------------

const JSON_ = { "Content-Type": "application/json" };
const casi = [
  ["elencaChat", [], "GET", "/api/chat", {}, undefined],
  ["creaChat", [], "POST", "/api/chat", {}, undefined],
  ["leggiChat", [7], "GET", "/api/chat/7", {}, undefined],
  ["rinominaChat", [7, "Nuovo è"], "PATCH", "/api/chat/7", JSON_, '{"titolo":"Nuovo è"}'],
  ["eliminaChat", [7], "DELETE", "/api/chat/7", {}, undefined],
  ["inviaMessaggio", [7, "ciao"], "POST", "/api/chat/7/messaggi", JSON_, '{"messaggio":"ciao"}'],
  ["leggiAvanzamento", [7], "GET", "/api/chat/7/avanzamento", {}, undefined],
];
for (const [nome, argomenti, method, percorso, headers, body] of casi) {
  test(`richiesta di ${nome}`, async () => {
    const chiamate = simula(200, '{"id": 7}');
    assert.deepEqual(await api[nome](...argomenti), { id: 7 });
    assert.equal(chiamate.length, 1);
    assert.deepEqual({ body: undefined, ...chiamate[0] }, { percorso, method, headers, body });
  });
}

test("i corpi hanno i campi del contratto", () => {
  const schemi = CONTRATTO.components.schemas;
  assert.deepEqual(schemi.RichiestaTitolo.required, ["titolo"]);
  assert.deepEqual(schemi.RichiestaMessaggio.required, ["messaggio"]);
});

test("un id strano non cambia il percorso", async () => {
  const chiamate = simula(200, "{}");
  await api.leggiChat("7/messaggi?x#y");
  assert.equal(chiamate[0].percorso, "/api/chat/7%2Fmessaggi%3Fx%23y");
});

// ---------------- Risposte ----------------

test("204 senza corpo", async () => {
  simula(204, null);
  assert.equal(await api.eliminaChat(7), null);
});

test("errore scritto dal server", async () => {
  simula(409, '{"errore": "Una risposta è già in corso."}');
  await assert.rejects(api.inviaMessaggio(7, "x"), (e) => {
    assert.ok(e instanceof ErroreApi && e instanceof Error);
    assert.deepEqual([e.message, e.codice], ["Una risposta è già in corso.", 409]);
    return true;
  });
});

test("errore non JSON", async () => {
  simula(502, "<html>guasto</html>");
  await assert.rejects(api.elencaChat(), { message: "Errore imprevisto (codice 502).", codice: 502 });
});

test("risposta riuscita ma non leggibile", async () => {
  for (const corpo of ["<html></html>", "", "null", "3", "{"]) {
    simula(200, corpo);
    await assert.rejects(api.elencaChat(), (e) => {
      assert.ok(e instanceof ErroreApi);
      assert.deepEqual([e.message, e.codice], ["Risposta del server non leggibile.", 200]);
      return true;
    }, corpo);
  }
});

const ASSENTE = { message: "Il front-end non risponde: controllare che sia avviato.", codice: null };

test("rete assente", async () => {
  globalThis.fetch = async () => { throw new TypeError("Failed to fetch"); };
  await assert.rejects(api.elencaChat(), (e) => e instanceof ErroreApi && e.message === ASSENTE.message && e.codice === null);
});

test("collegamento caduto a metà della risposta", async () => {
  globalThis.fetch = async () => new Response(new ReadableStream({ start(c) { c.error(new TypeError("terminated")); } }));
  await assert.rejects(api.elencaChat(), ASSENTE);
});
