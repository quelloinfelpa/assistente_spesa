// Prove dei pezzi della pagina: ricevono dati e restituiscono elementi (jsdom al posto del browser).
import assert from "node:assert/strict";
import { test } from "node:test";

import { JSDOM } from "jsdom";

import { rendiMarkdown } from "../../frontend/statico/markdown.js";
import { marked } from "../../frontend/statico/vendor/marked.esm.js";
import creaPurificatore from "../../frontend/statico/vendor/purify.es.mjs";
import { bollaMessaggio, pannelloFonti, pannelloStrumenti, voceElenco } from "../../frontend/statico/vista.js";

const finestra = new JSDOM("").window;
const doc = finestra.document;
const dipendenze = { marked, purificatore: creaPurificatore(finestra) };
const rendi = (testo) => rendiMarkdown(testo, dipendenze);

const messaggio = (ruolo, testo, altro = {}) =>
  ({ ruolo, testo, fonti: [], strumenti: [], limite_raggiunto: false, data: "2026-11-30T10:00:00Z", ...altro });
const fonte = (altro = {}) => ({ numero: 1, documento: "Linee guida CREA 2018", direttiva: "Zuccheri", sezione: "2.1",
  pagina: 45, url: null, estratto: null, ...altro });
const strumento = (altro = {}) => ({ nome: "cerca_prodotto", argomenti: { testo: "biscotti" }, esito: "ok", codice: null,
  durata_ms: 120, risultato: null, ...altro });

// ---------------- Messaggi ----------------

test("il messaggio dell'utente è mostrato come testo", () => {
  const b = bollaMessaggio(doc, messaggio("utente", "<b>ciao</b> **a** \n b"), rendi);
  assert.equal(b.querySelector(".testo").textContent, "<b>ciao</b> **a** \n b");
  assert.equal(b.querySelector(".testo").children.length, 0);
  assert.ok(b.classList.contains("utente"));
});

test("la risposta è in Markdown e ripulita", () => {
  const b = bollaMessaggio(doc, messaggio("assistente", "**sì**<img src=x onerror=alert(1)>"), rendi);
  assert.equal(b.querySelector(".testo strong").textContent, "sì");
  assert.equal(b.querySelector("img"), null);
  assert.ok(b.classList.contains("assistente"));
  assert.equal(b.getAttribute("role"), null);
});

test("l'errore ha classe e ruolo propri, ed è testo", () => {
  const b = bollaMessaggio(doc, messaggio("errore", "<i>guasto</i>"), rendi);
  assert.ok(b.classList.contains("errore"));
  assert.ok(!b.classList.contains("assistente"));
  assert.equal(b.getAttribute("role"), "alert");
  assert.equal(b.querySelector(".testo").textContent, "<i>guasto</i>");
});

test("l'errore dice che la domanda va ripetuta", () => {
  // Issue #55: i turni falliti non entrano nella cronologia, quindi l'agente non ricorda quella domanda.
  const b = bollaMessaggio(doc, messaggio("errore", "L'assistente non ha risposto in tempo. Riprovare."), rendi);
  assert.equal(b.querySelector(".testo").textContent, "L'assistente non ha risposto in tempo. Riprovare.");
  assert.equal(b.querySelector(".nota-errore").textContent,
    "La domanda non resta nella conversazione: l'assistente non la ricorderà. Ripetila.");
  for (const ruolo of ["utente", "assistente"]) {
    assert.equal(bollaMessaggio(doc, messaggio(ruolo, "x"), rendi).querySelector(".nota-errore"), null);
  }
});

test("chi parla è scritto per i lettori di schermo", () => {
  const chi = (ruolo) => bollaMessaggio(doc, messaggio(ruolo, "x"), rendi).querySelector(".solo-lettori").textContent;
  assert.deepEqual(["utente", "assistente", "errore"].map(chi), ["Tu:", "Assistente:", "Errore:"]);
});

test("limite raggiunto: avviso nella risposta, solo quando serve", () => {
  const con = bollaMessaggio(doc, messaggio("assistente", "x", { limite_raggiunto: true }), rendi);
  assert.equal(con.querySelector(".limite").textContent,
    "L'assistente si è fermato al numero massimo di passaggi: la risposta può essere incompleta.");
  assert.equal(bollaMessaggio(doc, messaggio("assistente", "x"), rendi).querySelector(".limite"), null);
});

test("risposta senza niente di mostrabile: testo di ripiego", () => {
  const b = bollaMessaggio(doc, messaggio("assistente", "<script>x</script>"), rendi);
  assert.equal(b.querySelector(".testo").textContent, "La risposta non contiene testo che si possa mostrare.");
});

test("una riga di separazione da sola non basta come risposta", () => {
  const b = bollaMessaggio(doc, messaggio("assistente", "---"), rendi);
  assert.match(b.querySelector(".testo").textContent, /non contiene testo/);
});

test("tabelle e codice in un riquadro che scorre, raggiungibile da tastiera", () => {
  const b = bollaMessaggio(doc, messaggio("assistente", "| a | b |\n|---|---|\n| 1 | 2 |\n\n```\nx\n```"), rendi);
  const riquadro = b.querySelector("table").parentElement;
  assert.ok(riquadro.classList.contains("scorre"));
  assert.equal(riquadro.tabIndex, 0);
  assert.equal(riquadro.getAttribute("role"), "region");
  assert.equal(riquadro.getAttribute("aria-label"), "Tabella");
  assert.equal(b.querySelector("pre").tabIndex, 0);
});

test("fonti e strumenti stanno sotto la risposta, nell'ordine", () => {
  const b = bollaMessaggio(doc, messaggio("assistente", "x", { fonti: [fonte()], strumenti: [strumento()] }), rendi);
  assert.deepEqual([...b.children].map((e) => e.classList[0]), ["solo-lettori", "testo", "fonti", "strumenti"]);
});

test("nessun riquadro se fonti e strumenti sono vuoti", () => {
  const b = bollaMessaggio(doc, messaggio("assistente", "x"), rendi);
  assert.equal(b.querySelector(".fonti, .strumenti, details"), null);
});

// ---------------- Fonti ----------------

test("pannelloFonti e pannelloStrumenti senza dati: niente", () => {
  assert.equal(pannelloFonti(doc, []), null);
  assert.equal(pannelloStrumenti(doc, []), null);
});

test("una fonte: etichetta e testo, senza collegamento né estratto", () => {
  const p = pannelloFonti(doc, [fonte()]);
  assert.equal(p.querySelector("h3").textContent, "Fonti");
  assert.equal(p.querySelector("li .etichetta").textContent, "[1]");
  assert.equal(p.querySelector("li .descrizione").textContent, "Linee guida CREA 2018 – Zuccheri – 2.1, p. 45");
  assert.equal(p.querySelector("a, details"), null);
});

test("collegamento della fonte: scheda nuova e senza riferimenti", () => {
  const a = pannelloFonti(doc, [fonte({ url: "https://esempio.it/guida" })]).querySelector("a");
  assert.equal(a.href, "https://esempio.it/guida");
  assert.equal(a.target, "_blank");
  assert.equal(a.rel, "noopener noreferrer");
  assert.equal(a.textContent, "Linee guida CREA 2018 – Zuccheri – 2.1, p. 45");
});

test("url javascript della fonte: nessun collegamento", () => {
  const p = pannelloFonti(doc, [fonte({ url: "javascript:alert(1)" })]);
  assert.equal(p.querySelector("a"), null);
  assert.ok(p.querySelector(".descrizione").textContent);
});

test("estratto in un riquadro chiuso, come testo", () => {
  const d = pannelloFonti(doc, [fonte({ estratto: "<b>Meno</b> zuccheri" })]).querySelector("details");
  assert.equal(d.open, false);
  assert.equal(d.querySelector("summary").textContent, "Estratto");
  assert.equal(d.querySelector("blockquote").textContent, "<b>Meno</b> zuccheri");
  assert.equal(d.querySelector("b"), null);
});

test("ogni fonte ha la sua riga, anche con HTML nel nome", () => {
  const p = pannelloFonti(doc, [fonte(), fonte({ numero: 2, documento: "<img src=x>" })]);
  assert.deepEqual([...p.querySelectorAll(".etichetta")].map((e) => e.textContent), ["[1]", "[2]"]);
  assert.equal(p.querySelector("img"), null);
});

// ---------------- Strumenti ----------------

test("strumenti in un riquadro chiuso con il conteggio", () => {
  const p = pannelloStrumenti(doc, [strumento(), strumento({ nome: "verifica_allergeni" })]);
  assert.equal(p.tagName, "DETAILS");
  assert.equal(p.open, false);
  assert.equal(p.querySelector("summary").textContent, "Strumenti utilizzati (2)");
  assert.deepEqual([...p.querySelectorAll(".nome")].map((e) => e.textContent), ["cerca_prodotto", "verifica_allergeni"]);
});

test("di uno strumento si vedono argomenti, esito con codice e durata", () => {
  const p = pannelloStrumenti(doc, [strumento({ esito: "vuoto", codice: "nessun_prodotto", durata_ms: 1200 })]);
  const t = p.textContent;
  assert.match(t, /testo: biscotti/);
  assert.equal(p.querySelector(".esito").textContent, "vuoto (nessun_prodotto)");
  assert.equal(p.querySelector(".esito").dataset.esito, "vuoto");
  assert.match(t, /1,2 s/);
});

test("argomenti assenti: lo si dice", () => {
  assert.match(pannelloStrumenti(doc, [strumento({ argomenti: {} })]).textContent, /nessuno/);
});

test("risultato dello strumento in un riquadro chiuso, come testo; assente se non c'è", () => {
  const p = pannelloStrumenti(doc, [strumento({ risultato: { nome: "<b>x</b>" } })]);
  const d = p.querySelector("details");
  assert.equal(d.open, false);
  assert.equal(d.querySelector("summary").textContent, "Risultato");
  assert.equal(d.querySelector("pre").textContent, '{\n  "nome": "<b>x</b>"\n}');
  assert.equal(d.querySelector("pre").tabIndex, 0);
  assert.equal(p.querySelector("b"), null);
  assert.equal(pannelloStrumenti(doc, [strumento()]).querySelector("details"), null);
});

// ---------------- Elenco ----------------

const adesso = new Date(2026, 10, 30, 12, 0);
const oggi = new Date(2026, 10, 30, 10, 42).toISOString();
const ieri = new Date(2026, 10, 29, 16, 5).toISOString();

test("voce dell'elenco: titolo come testo, data dell'ultimo messaggio", () => {
  const li = voceElenco(doc, { id: 7, titolo: "<b>Yogurt</b>", creata: ieri, ultimo_messaggio: oggi }, false, adesso);
  assert.equal(li.tagName, "LI");
  const b = li.querySelector("button");
  assert.equal(b.type, "button");
  assert.equal(b.dataset.id, "7");
  assert.equal(b.querySelector(".titolo").textContent, "<b>Yogurt</b>");
  assert.equal(b.querySelector(".data").textContent, "oggi, 10:42");
  assert.equal(b.getAttribute("aria-current"), null);
});

test("voce senza messaggi: data di creazione; voce aperta segnalata", () => {
  const li = voceElenco(doc, { id: 7, titolo: "x", creata: ieri, ultimo_messaggio: null }, true, adesso);
  assert.equal(li.querySelector(".data").textContent, "ieri, 16:05");
  assert.equal(li.querySelector("button").getAttribute("aria-current"), "true");
});

test("voce in attesa di risposta", () => {
  const li = voceElenco(doc, { id: 7, titolo: "x", creata: ieri, ultimo_messaggio: oggi, inAttesa: true }, true, adesso);
  assert.equal(li.querySelector(".data").textContent, "in attesa di risposta…");
});
