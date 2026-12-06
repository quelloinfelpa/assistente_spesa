// Prove delle funzioni pure della pagina: solo dati e testo, niente pagina né rete.
import assert from "node:assert/strict";
import { test } from "node:test";

import {
  dataElenco, descriviFonte, descriviStrumento, domandaValida, MASSIMO_DOMANDA, testoErrore, urlSicuro,
} from "../../frontend/statico/logica.js";

// Le ore si mostrano nel fuso del PC: qui si fissa, così le prove danno lo stesso esito ovunque.
process.env.TZ = "UTC";

// ---------------- Date dell'elenco ----------------

test("data di oggi e di ieri a cavallo della mezzanotte", () => {
  const adesso = new Date("2026-11-30T00:05:00Z");
  assert.equal(dataElenco("2026-11-30T00:01:00Z", adesso), "oggi, 00:01");
  assert.equal(dataElenco("2026-11-29T23:59:00Z", adesso), "ieri, 23:59");
  assert.equal(dataElenco("2026-11-29T00:00:00Z", adesso), "ieri, 00:00");
  assert.equal(dataElenco("2026-11-28T23:59:00Z", adesso), "28 novembre");
});

test("data di quest'anno e di un altro anno", () => {
  const adesso = new Date("2026-11-30T12:00:00Z");
  assert.equal(dataElenco("2026-11-18T08:00:00Z", adesso), "18 novembre");
  assert.equal(dataElenco("2025-11-18T08:00:00Z", adesso), "18 novembre 2025");
  assert.equal(dataElenco("2026-01-01T08:00:00Z", adesso), "1 gennaio");
  assert.equal(dataElenco("2026-10-30T08:00:00Z", adesso), "30 ottobre");
  assert.equal(dataElenco("2025-11-30T08:00:00Z", adesso), "30 novembre 2025");
});

test("ieri a cavallo di capodanno", () => {
  assert.equal(dataElenco("2025-12-31T22:00:00Z", new Date("2026-01-01T09:00:00Z")), "ieri, 22:00");
  assert.equal(dataElenco("2025-12-30T22:00:00Z", new Date("2026-01-01T09:00:00Z")), "30 dicembre 2025");
});

test("ieri è il giorno di calendario anche quando dura 23 o 25 ore", () => {
  process.env.TZ = "Europe/Rome";
  try {
    // 30 marzo, 00:30: 24 ore prima era il 28.
    assert.equal(dataElenco("2026-03-29T10:00:00Z", new Date("2026-03-29T22:30:00Z")), "ieri, 12:00");
    // 25 ottobre, 23:30: 24 ore prima era ancora il 25.
    assert.equal(dataElenco("2026-10-24T10:00:00Z", new Date("2026-10-25T22:30:00Z")), "ieri, 12:00");
  } finally {
    process.env.TZ = "UTC";
  }
});

test("data nel formato con fuso di Python", () => {
  const adesso = new Date("2026-11-30T12:00:00Z");
  assert.equal(dataElenco("2026-11-30T09:02:03.123456+00:00", adesso), "oggi, 09:02");
});

test("data assente o illeggibile", () => {
  const adesso = new Date("2026-11-30T12:00:00Z");
  for (const iso of [null, undefined, "", "boh"]) {
    assert.equal(dataElenco(iso, adesso), "");
  }
});

// ---------------- Errori ----------------

test("errore scritto dal server", () => {
  assert.equal(testoErrore(404, { errore: "Conversazione non trovata." }), "Conversazione non trovata.");
});

test("nessuna risposta", () => {
  assert.equal(testoErrore(null, null), "Il front-end non risponde: controllare che sia avviato.");
});

test("errore senza un testo utilizzabile", () => {
  for (const corpo of [null, "testo", 3, {}, { errore: " " }, { errore: { codice: "x" } }, { detail: "x" }]) {
    assert.equal(testoErrore(500, corpo), "Errore imprevisto (codice 500).");
  }
});

// ---------------- Indirizzi ----------------

test("ammessi solo http e https completi", () => {
  assert.equal(urlSicuro("https://www.crea.gov.it/a?b=1"), "https://www.crea.gov.it/a?b=1");
  assert.equal(urlSicuro("HTTP://esempio.it"), "http://esempio.it/");
});

test("ogni altro indirizzo scartato", () => {
  const cattivi = [
    "javascript:alert(1)", "JaVaScRiPt:alert(1)", "javascript:alert('https://x.it')", " javascript:alert(1)", "java\nscript:alert(1)",
    "data:text/html,x", "vbscript:x", "file:///c:/x", "mailto:a@b.it", "//esempio.it", "/api/chat", "http:esempio",
    "pagina", "http://", "", "  ", null, undefined, 3, {},
  ];
  for (const url of cattivi) {
    assert.equal(urlSicuro(url), null, String(url));
  }
});

// ---------------- Fonti ----------------

test("fonte completa", () => {
  const fonte = {
    numero: 1, documento: "Linee guida CREA 2018", direttiva: "Zuccheri", sezione: "Come comportarsi",
    pagina: 45, url: "https://esempio.it/doc.pdf", estratto: "Limita il consumo...",
  };
  assert.deepEqual(descriviFonte(fonte), {
    etichetta: "[1]", testo: "Linee guida CREA 2018 – Zuccheri – Come comportarsi, p. 45",
    url: "https://esempio.it/doc.pdf", estratto: "Limita il consumo...",
  });
});

test("fonte senza direttiva, pagina, url ed estratto", () => {
  const attesa = { etichetta: "[7]", testo: "D – S", url: null, estratto: null };
  assert.deepEqual(descriviFonte({ numero: 7, documento: "D", sezione: "S" }), attesa);
  assert.deepEqual(descriviFonte({
    numero: 7, documento: "D", direttiva: null, sezione: "S", pagina: null, url: null, estratto: null,
  }), attesa);
  assert.deepEqual(descriviFonte({
    numero: 7, documento: "D", direttiva: " ", sezione: "S", pagina: null, url: "", estratto: " ",
  }), attesa);
});

test("url javascript scartato", () => {
  assert.equal(descriviFonte({ numero: 1, documento: "D", sezione: "S", url: "javascript:alert(1)" }).url, null);
});

// ---------------- Strumenti ----------------

const strumento = (modifiche) => descriviStrumento({
  nome: "cerca_prodotto", argomenti: {}, esito: "ok", codice: null, durata_ms: 120, risultato: null, ...modifiche,
});

test("strumento riuscito", () => {
  assert.deepEqual(strumento({ argomenti: { testo: "biscotti", limite: 5 } }), {
    nome: "cerca_prodotto", argomenti: "testo: biscotti, limite: 5", esito: "ok", durata: "120 ms", risultato: null,
  });
});

test("argomenti vuoti, elenchi e oggetti", () => {
  assert.equal(strumento({}).argomenti, "");
  assert.equal(strumento({ argomenti: { allergeni: ["latte", "frutta a guscio"], filtro: { a: null } } }).argomenti,
    'allergeni: ["latte","frutta a guscio"], filtro: {"a":null}');
});

test("argomenti lunghi mostrati per intero", () => {
  const lungo = "x".repeat(5000);
  assert.equal(strumento({ argomenti: { testo: lungo } }).argomenti, "testo: " + lungo);
});

test("esito con il codice", () => {
  assert.equal(strumento({ esito: "vuoto", codice: "nessun_prodotto" }).esito, "vuoto (nessun_prodotto)");
  assert.equal(strumento({ esito: "errore", codice: "strumento_non_disponibile" }).esito,
    "errore (strumento_non_disponibile)");
  assert.equal(strumento({ esito: "errore", codice: null }).esito, "errore");
});

test("durata in millisecondi o secondi", () => {
  const durate = [[0, "0 ms"], [999, "999 ms"], [1000, "1,0 s"], [1234, "1,2 s"], [75000, "75,0 s"]];
  for (const [ms, attesa] of durate) {
    assert.equal(strumento({ durata_ms: ms }).durata, attesa);
  }
});

test("risultato oggetto come JSON indentato", () => {
  assert.equal(strumento({ risultato: { esito: "ok", dati: { sale: 0.5 } } }).risultato,
    '{\n  "esito": "ok",\n  "dati": {\n    "sale": 0.5\n  }\n}');
  assert.equal(strumento({ risultato: {} }).risultato, "{}");
});

// ---------------- Domanda ----------------

test("domanda vuota o di soli spazi non valida", () => {
  for (const testo of ["", " ", "\n\t "]) {
    assert.equal(domandaValida(testo), false);
  }
  assert.equal(domandaValida(" ciao "), true);
});

test("domanda al massimo di 4000 caratteri", () => {
  assert.equal(MASSIMO_DOMANDA, 4000);
  assert.equal(domandaValida("a".repeat(4000)), true);
  assert.equal(domandaValida("a".repeat(4001)), false);
});

test("caratteri contati come nel back-end: senza spazi ai bordi, un'emoji vale uno", () => {
  assert.equal(domandaValida("  " + "a".repeat(4000) + "\n"), true);
  assert.equal(domandaValida("🍪".repeat(4000)), true);
  assert.equal(domandaValida("🍪".repeat(4001)), false);
});
