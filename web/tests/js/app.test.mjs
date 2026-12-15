// Prove della pagina intera: index.html vero dentro jsdom, API e orologio finti.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";

import { JSDOM } from "jsdom";

import { ErroreApi } from "../../frontend/statico/api.js";
import { avvia } from "../../frontend/statico/app.js";

const HTML = readFileSync(new URL("../../frontend/statico/index.html", import.meta.url), "utf-8");
const ADESSO = new Date(2026, 10, 30, 12, 0);
const ORA = new Date(2026, 10, 30, 10, 42).toISOString();

const messaggio = (ruolo, testo) =>
  ({ ruolo, testo, fonti: [], strumenti: [], limite_raggiunto: false, data: ORA });
const copia = (v) => JSON.parse(JSON.stringify(v));
const giro = () => new Promise((r) => setImmediate(r));
const errore = (codice, testo = `errore ${codice}`) => new ErroreApi(testo, codice);

// Un back-end finto con stato vero. `guasti[operazione]` è una coda di errori, o di promesse da
// aspettare prima di rispondere (per decidere dal test quando arriva la risposta).
function creaApi(chat = []) {
  // passi: id → testo dell'ultimo passo dell'agente, come lo restituisce GET /chat/{id}/avanzamento.
  const stato = { chat: copia(chat), chiamate: [], guasti: {}, prossimo: 100, passi: {} };
  const trova = (id) => {
    const c = stato.chat.find((v) => v.id === id);
    if (!c) {
      throw errore(404, "La conversazione non esiste.");
    }
    return c;
  };
  const operazioni = {
    elencaChat: () => stato.chat.map(({ id, titolo, creata, messaggi }) =>
      ({ id, titolo, creata, ultimo_messaggio: messaggi.at(-1)?.data ?? null })),
    creaChat: () => {
      const c = { id: stato.prossimo++, titolo: "Nuova conversazione", creata: ORA, in_corso: false, messaggi: [] };
      stato.chat.unshift(c);
      return c;
    },
    leggiChat: (id) => trova(id),
    rinominaChat: (id, titolo) => Object.assign(trova(id), { titolo }),
    eliminaChat: (id) => {
      trova(id);
      stato.chat = stato.chat.filter((c) => c.id !== id);
      return null;
    },
    inviaMessaggio: (id, testo) => {
      const scambio = { domanda: messaggio("utente", testo.trim()), risposta: messaggio("assistente", `R: ${testo}`) };
      trova(id).messaggi.push(scambio.domanda, scambio.risposta);
      return scambio;
    },
    leggiAvanzamento: (id) => ({ passo: stato.passi[id] ?? null }),
  };
  const api = {};
  for (const [nome, operazione] of Object.entries(operazioni)) {
    api[nome] = async (...argomenti) => {
      stato.chiamate.push([nome, ...argomenti]);
      const guasto = stato.guasti[nome]?.shift();
      if (guasto instanceof Error) {
        throw guasto;
      }
      if (guasto?.poi) {
        // La risposta è quella del momento in cui la richiesta parte, ma arriva più tardi.
        const dati = copia(operazione(...argomenti));
        await guasto.poi;
        return dati;
      }
      await guasto;
      return copia(operazione(...argomenti));
    };
  }
  return { api, stato };
}

const chat = (id, altro = {}) =>
  ({ id, titolo: `Chat ${id}`, creata: ORA, in_corso: false, messaggi: [], ...altro });

function promessa() {
  let risolvi;
  let rifiuta;
  const p = new Promise((a, b) => { risolvi = a; rifiuta = b; });
  return Object.assign(p, { risolvi, rifiuta });
}

async function apriPagina(chatIniziali = [], prepara = () => {}) {
  const finestra = new JSDOM(HTML).window;
  const documento = finestra.document;
  const { api, stato } = creaApi(chatIniziali);
  prepara(stato);
  const timer = [];
  const programma = (azione, ms) => {
    const t = { azione, ms };
    timer.push(t);
    return () => {
      const i = timer.indexOf(t);
      if (i >= 0) {
        timer.splice(i, 1);
      }
    };
  };
  const domandeConferma = [];
  finestra.confirm = (testo) => { domandeConferma.push(testo); return p.conferma; };
  const $ = (id) => documento.getElementById(id);
  const p = {
    finestra, documento, api, stato, timer, $, conferma: true, domandeConferma,
    chiamate: (nome) => stato.chiamate.filter((c) => c[0] === nome),
    messaggi: () => [...$("messaggi").children].map((b) => [b.classList[1], b.querySelector(".testo").textContent]),
    attesa: () => !$("attesa").hidden,
    passo: () => $("passo").textContent,
    avviso: () => ($("avviso").hidden ? null : $("avviso").querySelector(".testo-avviso").textContent),
    avvisoElenco: () => ($("avviso-elenco").hidden ? null : $("avviso-elenco").querySelector(".testo-avviso").textContent),
    voci: () => [...$("elenco").querySelectorAll("button")],
    scrivi: (testo) => {
      $("domanda").value = testo;
      $("domanda").dispatchEvent(new finestra.Event("input", { bubbles: true }));
    },
    tasto: (elemento, opzioni) => {
      const e = new finestra.KeyboardEvent("keydown", { key: "Enter", bubbles: true, cancelable: true, ...opzioni });
      elemento.dispatchEvent(e);
      return e;
    },
    invia: async (testo) => {
      p.scrivi(testo);
      p.tasto($("domanda"), {});
      await giro();
    },
    apri: async (id) => {
      p.voci().find((b) => b.dataset.id === String(id)).click();
      await giro();
    },
    // Fa scattare il timer in coda, come se fossero passati i suoi millisecondi.
    scatta: async () => {
      timer.shift().azione();
      await giro();
    },
  };
  await avvia({ documento, api, rendi: (t) => `<p>${t}</p>`, adesso: () => ADESSO, programma });
  await giro();
  return p;
}

// ---------------- Apertura ed elenco ----------------

test("all'avvio si apre la conversazione più recente", async () => {
  const p = await apriPagina([chat(2, { messaggi: [messaggio("utente", "ciao"), messaggio("assistente", "salve")] }), chat(1)]);
  assert.deepEqual(p.voci().map((b) => b.textContent.trim()), ["Chat 2oggi, 10:42", "Chat 1oggi, 10:42"]);
  assert.equal(p.voci()[0].getAttribute("aria-current"), "true");
  assert.equal(p.$("titolo").textContent, "Chat 2");
  assert.deepEqual(p.messaggi(), [["utente", "ciao"], ["assistente", "salve"]]);
  assert.equal(p.attesa(), false);
});

test("elenco vuoto: messaggio chiaro, nessuna chat aperta, pagina utilizzabile", async () => {
  const p = await apriPagina();
  assert.equal(p.$("vuoto").hidden, false);
  assert.match(p.$("vuoto").textContent, /Nuova conversazione/);
  assert.equal(p.$("chat-aperta").hidden, true);
  p.$("nuova").click();
  await giro();
  assert.equal(p.$("vuoto").hidden, true);
  assert.equal(p.$("chat-aperta").hidden, false);
  assert.equal(p.voci().length, 1);
  assert.equal(p.documento.activeElement, p.$("domanda"));
});

test("chat aperta senza messaggi: invito a scrivere", async () => {
  const p = await apriPagina([chat(1)]);
  assert.equal(p.$("senza-messaggi").hidden, false);
  await p.invia("ciao");
  assert.equal(p.$("senza-messaggi").hidden, true);
});

test("nuova conversazione con chat vuota aperta: nessuna creazione, la casella prende il fuoco", async () => {
  const p = await apriPagina([chat(1)]);
  p.$("nuova").click();
  await giro();
  assert.equal(p.chiamate("creaChat").length, 0);
  assert.equal(p.documento.activeElement, p.$("domanda"));
});

test("nuova conversazione con chat piena: creata e aperta; doppio clic ne crea una sola", async () => {
  const p = await apriPagina([chat(1, { messaggi: [messaggio("utente", "x")] })]);
  p.$("nuova").click();
  p.$("nuova").click();
  await giro();
  assert.equal(p.chiamate("creaChat").length, 1);
  assert.equal(p.$("titolo").textContent, "Nuova conversazione");
  assert.deepEqual(p.messaggi(), []);
});

test("nuova conversazione mentre la prima domanda della chat aspetta: ne crea un'altra", async () => {
  const p = await apriPagina([chat(1)], (s) => { s.guasti.inviaMessaggio = [promessa()]; });
  await p.invia("ciao");
  p.$("nuova").click();
  await giro();
  assert.equal(p.chiamate("creaChat").length, 1);
});

// Clic veloce: chi scrive e invia prima che la chat nuova esista non deve finire nella chat vecchia.
test("nuova conversazione in creazione: casella e invio spenti, nessun invio alla chat vecchia", async () => {
  const creata = promessa();
  const p = await apriPagina([chat(1, { messaggi: [messaggio("utente", "x")] })], (s) => { s.guasti.creaChat = [creata]; });
  p.$("nuova").click();
  await giro();
  assert.equal(p.$("domanda").readOnly, true);
  assert.equal(p.$("invia").disabled, true);
  await p.invia("ciao");
  p.$("invia").click();
  await giro();
  assert.equal(p.chiamate("inviaMessaggio").length, 0);
  creata.risolvi();
  await giro();
  assert.equal(p.$("titolo").textContent, "Nuova conversazione");
  assert.equal(p.$("domanda").readOnly, false);
  await p.invia("ciao");
  assert.deepEqual(p.chiamate("inviaMessaggio"), [["inviaMessaggio", 100, "ciao"]]);
});

test("creazione fallita con una chat aperta: la casella torna scrivibile", async () => {
  const p = await apriPagina([chat(1, { messaggi: [messaggio("utente", "x")] })], (s) => {
    s.guasti.creaChat = [errore(503, "Database spento.")];
  });
  p.$("nuova").click();
  await giro();
  assert.equal(p.$("domanda").readOnly, false);
  await p.invia("ciao");
  assert.deepEqual(p.chiamate("inviaMessaggio"), [["inviaMessaggio", 1, "ciao"]]);
});

test("creazione fallita: avviso e pulsante di nuovo attivo", async () => {
  const p = await apriPagina([], (s) => { s.guasti.creaChat = [errore(503, "Database spento.")]; });
  p.$("nuova").click();
  await giro();
  assert.equal(p.avvisoElenco(), "Database spento.");
  assert.equal(p.$("nuova").disabled, false);
});

test("elenco non leggibile all'avvio: avviso con Riprova", async () => {
  const p = await apriPagina([chat(1)], (s) => { s.guasti.elencaChat = [errore(null, "Il front-end non risponde.")]; });
  assert.equal(p.avvisoElenco(), "Il front-end non risponde.");
  assert.equal(p.$("vuoto").hidden, true, "non si dice che l'elenco è vuoto se non si è potuto leggere");
  p.$("riprova").click();
  await giro();
  assert.equal(p.avvisoElenco(), null);
  assert.equal(p.$("titolo").textContent, "Chat 1");
});

test("elenco non leggibile e poi creazione fallita: Riprova resta", async () => {
  const p = await apriPagina([chat(1)], (s) => {
    s.guasti.elencaChat = [errore(503, "Database spento.")];
    s.guasti.creaChat = [errore(503, "Creazione non riuscita.")];
  });
  p.$("nuova").click();
  await giro();
  assert.equal(p.avvisoElenco(), "Creazione non riuscita.");
  assert.equal(p.$("riprova").hidden, false);
  p.$("riprova").click();
  await giro();
  assert.equal(p.avvisoElenco(), null);
  assert.equal(p.$("titolo").textContent, "Chat 1");
});

test("creazione fallita con l'elenco letto: nessun Riprova", async () => {
  const p = await apriPagina([], (s) => { s.guasti.creaChat = [errore(503, "Database spento.")]; });
  p.$("nuova").click();
  await giro();
  assert.equal(p.$("riprova").hidden, true);
});

test("il fuoco resta sulla voce scelta da tastiera anche se l'elenco si ridisegna", async () => {
  const p = await apriPagina([chat(2), chat(1)]);
  p.voci()[1].focus();
  await p.apri(1);
  assert.equal(p.documento.activeElement?.dataset?.id, "1");
});

test("chat eliminata da un'altra scheda: si chiude, elenco aggiornato, messaggio chiaro", async () => {
  const p = await apriPagina([chat(2), chat(1)]);
  p.stato.chat = p.stato.chat.filter((c) => c.id !== 1);
  await p.apri(1);
  assert.equal(p.avvisoElenco(), "La conversazione non esiste.");
  assert.deepEqual(p.voci().map((b) => b.dataset.id), ["2"]);
  assert.equal(p.$("chat-aperta").hidden, true);
  assert.match(p.$("vuoto").textContent, /Scegli/);
  await p.apri(2);
  assert.equal(p.$("titolo").textContent, "Chat 2");
  assert.equal(p.avvisoElenco(), null);
});

test("chat non leggibile: avviso, invio spento, si può riaprire", async () => {
  const p = await apriPagina([chat(2), chat(1)]);
  p.stato.guasti.leggiChat = [errore(503, "Database spento.")];
  await p.apri(1);
  assert.equal(p.avviso(), "Database spento.");
  p.scrivi("ciao");
  assert.equal(p.$("invia").disabled, true);
  assert.equal(p.$("senza-messaggi").hidden, true);
  await p.apri(1);
  assert.equal(p.avviso(), null);
  assert.equal(p.$("invia").disabled, false);
});

test("una lettura lenta non copre la chat aperta dopo", async () => {
  const lenta = promessa();
  const p = await apriPagina([chat(2), chat(1, { messaggi: [messaggio("utente", "della uno")] })]);
  p.stato.guasti.leggiChat = [lenta];
  await p.apri(1);
  await p.apri(2);
  lenta.risolvi();
  await giro();
  assert.equal(p.$("titolo").textContent, "Chat 2");
  assert.deepEqual(p.messaggi(), []);
});

test("il testo non inviato resta nella sua chat", async () => {
  const p = await apriPagina([chat(2), chat(1)]);
  p.scrivi("bozza");
  await p.apri(1);
  assert.equal(p.$("domanda").value, "");
  await p.apri(2);
  assert.equal(p.$("domanda").value, "bozza");
});

// ---------------- Tastiera ----------------

test("Invio manda e svuota la casella", async () => {
  const p = await apriPagina([chat(1)]);
  p.scrivi("ciao");
  const e = p.tasto(p.$("domanda"), {});
  assert.equal(e.defaultPrevented, true);
  assert.equal(p.$("domanda").value, "");
  await giro();
  assert.deepEqual(p.chiamate("inviaMessaggio"), [["inviaMessaggio", 1, "ciao"]]);
  assert.deepEqual(p.messaggi(), [["utente", "ciao"], ["assistente", "R: ciao"]]);
});

test("il pulsante Invia manda", async () => {
  const p = await apriPagina([chat(1)]);
  p.scrivi("ciao");
  p.$("invia").click();
  await giro();
  assert.equal(p.chiamate("inviaMessaggio").length, 1);
});

test("Maiusc+Invio va a capo, la composizione IME non invia", async () => {
  const p = await apriPagina([chat(1)]);
  p.scrivi("ciao");
  for (const opzioni of [{ shiftKey: true }, { isComposing: true }, { keyCode: 229 }]) {
    assert.equal(p.tasto(p.$("domanda"), opzioni).defaultPrevented, false, JSON.stringify(opzioni));
  }
  await giro();
  assert.equal(p.chiamate("inviaMessaggio").length, 0);
});

test("testo vuoto o di soli spazi: non si invia", async () => {
  const p = await apriPagina([chat(1)]);
  for (const testo of ["", "  \n "]) {
    p.scrivi(testo);
    assert.equal(p.$("invia").disabled, true);
    p.tasto(p.$("domanda"), {});
    await giro();
  }
  assert.equal(p.chiamate("inviaMessaggio").length, 0);
});

test("testo troppo lungo: non si invia e si dice di quanto", async () => {
  const p = await apriPagina([chat(1)]);
  p.scrivi("😀".repeat(4000));
  assert.equal(p.$("invia").disabled, false);
  assert.equal(p.$("troppo-lungo").hidden, true);
  p.scrivi("a".repeat(4003));
  assert.equal(p.$("invia").disabled, true);
  assert.equal(p.$("troppo-lungo").hidden, false);
  assert.equal(p.$("troppo-lungo").textContent, "Messaggio troppo lungo: 4003 caratteri su 4000.");
});

// ---------------- Attesa ----------------

test("durante l'attesa: indicatore, domanda visibile, invio ed elimina spenti", async () => {
  const p = await apriPagina([chat(1)], (s) => { s.guasti.inviaMessaggio = [promessa()]; });
  await p.invia("ciao");
  assert.equal(p.attesa(), true);
  assert.equal(p.$("domanda-in-attesa").querySelector(".testo").textContent, "ciao");
  p.scrivi("altra");
  assert.equal(p.$("invia").disabled, true);
  assert.equal(p.$("elimina").disabled, true);
  assert.match(p.voci()[0].textContent, /in attesa di risposta/);
});

test("doppio Invio: una sola chiamata", async () => {
  const p = await apriPagina([chat(1)], (s) => { s.guasti.inviaMessaggio = [promessa()]; });
  p.scrivi("ciao");
  p.tasto(p.$("domanda"), {});
  p.scrivi("ciao");
  p.tasto(p.$("domanda"), {});
  await giro();
  assert.equal(p.chiamate("inviaMessaggio").length, 1);
});

test("durante l'attesa un'altra chat si apre ma non si invia", async () => {
  const attesa = promessa();
  const p = await apriPagina([chat(1), chat(2)], (s) => { s.guasti.inviaMessaggio = [attesa]; });
  await p.invia("ciao");
  await p.apri(2);
  assert.equal(p.$("titolo").textContent, "Chat 2");
  assert.equal(p.attesa(), false);
  await p.invia("da qui");
  assert.equal(p.$("invia").disabled, true);
  assert.equal(p.chiamate("inviaMessaggio").length, 1);
  attesa.risolvi();
  await giro();
  assert.equal(p.$("invia").disabled, false);
  assert.equal(p.$("domanda").value, "da qui");
});

test("la risposta non compare nella chat sbagliata", async () => {
  const attesa = promessa();
  const p = await apriPagina([chat(1), chat(2, { messaggi: [messaggio("utente", "mio")] })],
    (s) => { s.guasti.inviaMessaggio = [attesa]; });
  await p.invia("ciao");
  await p.apri(2);
  attesa.risolvi();
  await giro();
  assert.deepEqual(p.messaggi(), [["utente", "mio"]]);
  assert.equal(p.$("titolo").textContent, "Chat 2");
  await p.apri(1);
  assert.deepEqual(p.messaggi(), [["utente", "ciao"], ["assistente", "R: ciao"]]);
});

test("se si cambia chat durante la rilettura finale, la risposta non finisce nella chat sbagliata", async () => {
  const rilettura = promessa();
  const p = await apriPagina([chat(1), chat(2)]);
  p.stato.guasti.leggiChat = [rilettura];
  await p.invia("ciao");
  await p.apri(2);
  rilettura.risolvi();
  await giro();
  assert.deepEqual(p.messaggi(), []);
});

test("tornando nella chat che aspetta, la domanda non è mostrata due volte", async () => {
  const p = await apriPagina([chat(1), chat(2)], (s) => { s.guasti.inviaMessaggio = [promessa()]; });
  await p.invia("ciao");
  await p.apri(2);
  Object.assign(p.stato.chat[0], { in_corso: true, messaggi: [messaggio("utente", "ciao")] });
  await p.apri(1);
  assert.equal(p.attesa(), true);
  assert.deepEqual(p.messaggi(), [["utente", "ciao"]]);
  assert.equal(p.$("domanda-in-attesa").children.length, 0);
  assert.equal(p.timer.filter((t) => t.ms === 3000).length, 0,
    "chi ha inviato aspetta già la risposta: non serve ricontrollare");
});

test("risposta arrivata ma rilettura fallita: si mostra lo scambio ricevuto", async () => {
  const p = await apriPagina([chat(1)]);
  p.stato.guasti.leggiChat = [errore(503, "Database spento.")];
  await p.invia("ciao");
  assert.deepEqual(p.messaggi(), [["utente", "ciao"], ["assistente", "R: ciao"]]);
  assert.equal(p.attesa(), false);
});

test("i messaggi già mostrati non si ridisegnano: i riquadri aperti restano aperti", async () => {
  const p = await apriPagina([chat(1, { messaggi: [messaggio("utente", "a"), messaggio("assistente", "b")] })]);
  const prima = [...p.$("messaggi").children];
  await p.invia("c");
  assert.deepEqual([...p.$("messaggi").children].slice(0, 2), prima);
  assert.equal(p.$("messaggi").children.length, 4);
});

test("dopo l'invio l'elenco si aggiorna (titolo e ordine)", async () => {
  const p = await apriPagina([chat(1)]);
  const invia = p.api.inviaMessaggio;
  p.api.inviaMessaggio = async (id, testo) => {
    const r = await invia(id, testo);
    p.stato.chat[0].titolo = "ciao";
    return r;
  };
  await p.invia("ciao");
  assert.match(p.voci()[0].textContent, /^ciao/);
  assert.equal(p.$("titolo").textContent, "ciao");
});

// ---------------- Errori di invio ----------------

for (const codice of [502, 503, 504]) {
  test(`errore ${codice} salvato: la chat è riletta, domanda ed errore visibili, invio riattivato`, async () => {
    const p = await apriPagina([chat(1)]);
    p.api.inviaMessaggio = async (id, testo) => {
      p.stato.chat[0].messaggi.push(messaggio("utente", testo), messaggio("errore", "guasto"));
      throw errore(codice, "guasto");
    };
    await p.invia("ciao");
    assert.deepEqual(p.messaggi(), [["utente", "ciao"], ["errore", "guasto"]]);
    assert.equal(p.avviso(), null);
    assert.equal(p.$("domanda").value, "");
    assert.equal(p.attesa(), false);
    p.scrivi("ancora");
    assert.equal(p.$("invia").disabled, false);
  });
}

test("503 non salvato (database): avviso, testo di nuovo nella casella, invio riattivato", async () => {
  const p = await apriPagina([chat(1)], (s) => { s.guasti.inviaMessaggio = [errore(503, "Database spento.")]; });
  await p.invia("ciao");
  assert.equal(p.avviso(), "Database spento.");
  assert.equal(p.$("domanda").value, "ciao");
  assert.equal(p.$("invia").disabled, false);
  assert.deepEqual(p.messaggi(), []);
});

test("front-end non raggiungibile e rilettura fallita: avviso e testo nella casella", async () => {
  const p = await apriPagina([chat(1, { messaggi: [messaggio("utente", "prima")] })]);
  p.stato.guasti = { inviaMessaggio: [errore(null, "Il front-end non risponde.")],
    leggiChat: [errore(null, "Il front-end non risponde.")], elencaChat: [errore(null, "Il front-end non risponde.")] };
  await p.invia("ciao");
  assert.equal(p.avviso(), "Il front-end non risponde.");
  assert.equal(p.avvisoElenco(), null, "un solo avviso per lo stesso guasto");
  assert.equal(p.$("domanda").value, "ciao");
  assert.equal(p.$("invia").disabled, false);
  assert.deepEqual(p.messaggi(), [["utente", "prima"]], "i messaggi già letti restano");
});

test("una domanda uguale già presente non fa credere che la nuova sia salvata", async () => {
  const p = await apriPagina([chat(1, { messaggi: [messaggio("utente", "ciao"), messaggio("assistente", "x")] })],
    (s) => { s.guasti.inviaMessaggio = [errore(503, "Database spento.")]; });
  await p.invia("ciao");
  assert.equal(p.$("domanda").value, "ciao");
  assert.equal(p.avviso(), "Database spento.");
});

test("domanda salvata con gli spazi tolti: riconosciuta lo stesso", async () => {
  const p = await apriPagina([chat(1)]);
  p.api.inviaMessaggio = async (id, testo) => {
    p.stato.chat[0].messaggi.push(messaggio("utente", testo.trim()), messaggio("errore", "guasto"));
    throw errore(502);
  };
  await p.invia("  ciao \n");
  assert.equal(p.$("domanda").value, "");
  assert.equal(p.avviso(), null);
});

test("409: avviso e testo nella casella; la chat riletta mostra l'attesa dell'altra scheda", async () => {
  const p = await apriPagina([chat(1)]);
  p.api.inviaMessaggio = async () => {
    Object.assign(p.stato.chat[0], { in_corso: true, messaggi: [messaggio("utente", "dall'altra scheda")] });
    throw errore(409, "Attendere la risposta in corso.");
  };
  await p.invia("ciao");
  assert.equal(p.avviso(), "Attendere la risposta in corso.");
  assert.equal(p.$("domanda").value, "ciao");
  assert.deepEqual(p.messaggi(), [["utente", "dall'altra scheda"]]);
  assert.equal(p.attesa(), true);
  assert.equal(p.timer.length, 1);
});

test("409 con la stessa domanda salvata (doppia scheda, turno scaduto): il testo torna comunque", async () => {
  const p = await apriPagina([chat(1)]);
  p.api.inviaMessaggio = async () => {
    p.stato.chat[0].messaggi.push(messaggio("utente", "ciao"));
    throw errore(409, "Occupata.");
  };
  await p.invia("ciao");
  assert.equal(p.avviso(), "Occupata.");
  assert.equal(p.$("domanda").value, "ciao");
});

test("collegamento caduto ma domanda in elaborazione: si passa al ricontrollo", async () => {
  const p = await apriPagina([chat(1)]);
  p.api.inviaMessaggio = async () => {
    Object.assign(p.stato.chat[0], { in_corso: true, messaggi: [messaggio("utente", "ciao")] });
    throw errore(null, "Il front-end non risponde.");
  };
  await p.invia("ciao");
  assert.equal(p.attesa(), true);
  assert.equal(p.avviso(), null);
  assert.equal(p.$("domanda").value, "");
  assert.equal(p.timer.length, 1);
});

test("quello scritto durante l'attesa non si perde se l'invio fallisce", async () => {
  const attesa = promessa();
  const p = await apriPagina([chat(1)], (s) => { s.guasti.inviaMessaggio = [attesa]; });
  await p.invia("ciao");
  p.scrivi("seconda");
  attesa.rifiuta(errore(503));
  await giro();
  assert.equal(p.$("domanda").value, "ciao\n\nseconda");
});

test("invio fallito mentre si guarda un'altra chat: avviso e testo aspettano nella loro chat", async () => {
  const attesa = promessa();
  const p = await apriPagina([chat(1), chat(2)], (s) => { s.guasti.inviaMessaggio = [attesa]; });
  await p.invia("ciao");
  await p.apri(2);
  attesa.rifiuta(errore(503, "Database spento."));
  await giro();
  assert.equal(p.avviso(), null);
  assert.equal(p.$("domanda").value, "");
  await p.apri(1);
  assert.equal(p.avviso(), "Database spento.");
  assert.equal(p.$("domanda").value, "ciao");
});

test("l'avviso si chiude a mano e all'invio successivo", async () => {
  const p = await apriPagina([chat(1)], (s) => { s.guasti.inviaMessaggio = [errore(503), errore(503)]; });
  await p.invia("ciao");
  p.$("chiudi-avviso").click();
  assert.equal(p.avviso(), null);
  await p.invia("ciao");
  assert.equal(p.avviso(), "errore 503");
  await p.invia("ciao");
  assert.equal(p.avviso(), null);
});

test("chat eliminata mentre si invia: il testo passa alla prossima conversazione nuova", async () => {
  const p = await apriPagina([chat(1)]);
  p.stato.chat = [];
  await p.invia("ciao");
  assert.equal(p.$("chat-aperta").hidden, true);
  assert.match(p.avvisoElenco(), /non esiste/);
  p.$("nuova").click();
  await giro();
  assert.equal(p.$("domanda").value, "ciao");
  assert.equal(p.$("invia").disabled, false);
});

// ---------------- Ricontrollo ----------------

test("chat in corso: attesa visibile, ricontrollo ogni 3 secondi fino alla fine, un solo timer", async () => {
  const p = await apriPagina([chat(1, { in_corso: true, messaggi: [messaggio("utente", "ciao")] })]);
  assert.equal(p.attesa(), true);
  p.scrivi("x");
  assert.equal(p.$("invia").disabled, true);
  assert.equal(p.$("elimina").disabled, true);
  assert.deepEqual(p.timer.map((t) => t.ms), [3000]);
  await p.scatta();
  assert.deepEqual(p.timer.map((t) => t.ms), [3000]);
  assert.equal(p.attesa(), true);
  p.stato.chat[0].in_corso = false;
  p.stato.chat[0].messaggi.push(messaggio("assistente", "eccomi"));
  await p.scatta();
  assert.equal(p.timer.length, 0);
  assert.equal(p.attesa(), false);
  assert.deepEqual(p.messaggi(), [["utente", "ciao"], ["assistente", "eccomi"]]);
  assert.equal(p.$("invia").disabled, false);
  assert.equal(p.$("domanda").value, "x", "il testo scritto durante l'attesa resta");
});

test("il ricontrollo si ferma se si cambia chat", async () => {
  const p = await apriPagina([chat(1, { in_corso: true }), chat(2)]);
  assert.equal(p.timer.length, 1);
  await p.apri(2);
  assert.equal(p.timer.length, 0);
});

test("ricontrollo partito e poi cambio chat: nessun timer e nessun messaggio estraneo", async () => {
  const lenta = promessa();
  const p = await apriPagina([chat(1, { in_corso: true, messaggi: [messaggio("utente", "uno")] }), chat(2)]);
  p.stato.guasti.leggiChat = [lenta];
  await p.scatta();
  await p.apri(2);
  lenta.risolvi();
  await giro();
  assert.equal(p.timer.length, 0);
  assert.deepEqual(p.messaggi(), []);
});

test("riaprire più volte la chat in corso lascia un solo timer", async () => {
  const p = await apriPagina([chat(1, { in_corso: true })]);
  await p.apri(1);
  await p.apri(1);
  assert.equal(p.timer.length, 1);
});

test("ricontrollo fallito: avviso, si riprova, l'avviso sparisce quando torna", async () => {
  const p = await apriPagina([chat(1, { in_corso: true, messaggi: [messaggio("utente", "ciao")] })]);
  p.stato.guasti.leggiChat = [errore(503, "Database spento.")];
  await p.scatta();
  assert.equal(p.avviso(), "Database spento.");
  assert.equal(p.timer.length, 1);
  assert.deepEqual(p.messaggi(), [["utente", "ciao"]]);
  await p.scatta();
  assert.equal(p.avviso(), null);
});

test("il ricontrollo riuscito non cancella l'avviso del 409", async () => {
  const p = await apriPagina([chat(1)]);
  p.api.inviaMessaggio = async () => {
    p.stato.chat[0].in_corso = true;
    throw errore(409, "Occupata.");
  };
  await p.invia("ciao");
  await p.scatta();
  assert.equal(p.avviso(), "Occupata.");
});

test("chat eliminata altrove durante il ricontrollo: si chiude senza altri timer", async () => {
  const p = await apriPagina([chat(1, { in_corso: true })]);
  p.stato.chat = [];
  await p.scatta();
  assert.equal(p.timer.length, 0);
  assert.equal(p.$("chat-aperta").hidden, true);
});

// ---------------- Rinomina ----------------

test("rinomina: PATCH inviata, titolo ed elenco aggiornati", async () => {
  const p = await apriPagina([chat(1)]);
  p.$("rinomina").click();
  assert.equal(p.$("modulo-titolo").hidden, false);
  assert.equal(p.$("campo-titolo").value, "Chat 1");
  assert.equal(p.documento.activeElement, p.$("campo-titolo"));
  p.$("campo-titolo").value = "  Biscotti ";
  p.$("salva-titolo").click();
  await giro();
  assert.deepEqual(p.chiamate("rinominaChat"), [["rinominaChat", 1, "Biscotti"]]);
  assert.equal(p.$("modulo-titolo").hidden, true);
  assert.equal(p.$("titolo").textContent, "Biscotti");
  assert.match(p.voci()[0].textContent, /^Biscotti/);
  assert.equal(p.documento.activeElement, p.$("rinomina"));
});

test("rinomina: Esc e Annulla non inviano niente", async () => {
  const p = await apriPagina([chat(1)]);
  for (const chiudi of [() => p.tasto(p.$("campo-titolo"), { key: "Escape" }), () => p.$("annulla-titolo").click()]) {
    p.$("rinomina").click();
    p.$("campo-titolo").value = "Altro";
    chiudi();
    assert.equal(p.$("modulo-titolo").hidden, true);
    assert.equal(p.$("titolo").textContent, "Chat 1");
  }
  assert.equal(p.chiamate("rinominaChat").length, 0);
});

test("rinomina: titolo vuoto o oltre 100 caratteri non inviato, con il motivo", async () => {
  const p = await apriPagina([chat(1)]);
  p.$("rinomina").click();
  for (const titolo of ["   ", "a".repeat(101)]) {
    p.$("campo-titolo").value = titolo;
    p.$("salva-titolo").click();
    await giro();
    assert.equal(p.avviso(), "Il titolo deve avere da 1 a 100 caratteri.");
  }
  assert.equal(p.chiamate("rinominaChat").length, 0);
  p.$("campo-titolo").value = "😀".repeat(100);
  p.$("salva-titolo").click();
  await giro();
  assert.equal(p.chiamate("rinominaChat").length, 1);
  assert.equal(p.avviso(), null);
});

test("rinomina fallita: avviso e modulo ancora aperto", async () => {
  const p = await apriPagina([chat(1)], (s) => { s.guasti.rinominaChat = [errore(503, "Database spento.")]; });
  p.$("rinomina").click();
  p.$("campo-titolo").value = "Altro";
  p.$("salva-titolo").click();
  await giro();
  assert.equal(p.avviso(), "Database spento.");
  assert.equal(p.$("modulo-titolo").hidden, false);
  assert.equal(p.$("campo-titolo").value, "Altro");
  p.$("salva-titolo").click();
  await giro();
  assert.equal(p.$("titolo").textContent, "Altro");
});

test("rinomina: cambiando chat il modulo si chiude e il titolo non si confonde", async () => {
  const lenta = promessa();
  const p = await apriPagina([chat(1), chat(2)], (s) => { s.guasti.rinominaChat = [lenta]; });
  p.$("rinomina").click();
  p.$("campo-titolo").value = "Altro";
  p.$("salva-titolo").click();
  p.$("salva-titolo").click();
  await p.apri(2);
  assert.equal(p.$("modulo-titolo").hidden, true);
  lenta.risolvi();
  await giro();
  assert.equal(p.$("titolo").textContent, "Chat 2");
  assert.match(p.voci()[0].textContent, /^Altro/);
  assert.equal(p.chiamate("rinominaChat").length, 1);
});

test("rinomina di una chat eliminata altrove: si chiude", async () => {
  const p = await apriPagina([chat(1)]);
  p.$("rinomina").click();
  p.stato.chat = [];
  p.$("campo-titolo").value = "Altro";
  p.$("salva-titolo").click();
  await giro();
  assert.equal(p.$("chat-aperta").hidden, true);
  assert.equal(p.avvisoElenco(), "La conversazione non esiste.");
});

// ---------------- Elimina ----------------

test("elimina solo dopo conferma, poi apre la più recente rimasta", async () => {
  const p = await apriPagina([chat(1), chat(2)]);
  p.conferma = false;
  p.$("elimina").click();
  await giro();
  assert.equal(p.chiamate("eliminaChat").length, 0);
  assert.match(p.domandeConferma[0], /Chat 1/);
  p.conferma = true;
  p.$("elimina").click();
  await giro();
  assert.deepEqual(p.chiamate("eliminaChat"), [["eliminaChat", 1]]);
  assert.deepEqual(p.voci().map((b) => b.dataset.id), ["2"]);
  assert.equal(p.$("titolo").textContent, "Chat 2");
});

test("eliminata l'ultima: elenco vuoto e pagina utilizzabile", async () => {
  const p = await apriPagina([chat(1)]);
  p.$("elimina").click();
  await giro();
  assert.equal(p.$("chat-aperta").hidden, true);
  assert.match(p.$("vuoto").textContent, /Nuova conversazione/);
});

test("elimina rifiutata (409): avviso, la chat resta", async () => {
  const p = await apriPagina([chat(1)], (s) => { s.guasti.eliminaChat = [errore(409, "Risposta in corso.")]; });
  p.$("elimina").click();
  await giro();
  assert.equal(p.avviso(), "Risposta in corso.");
  assert.equal(p.voci().length, 1);
  assert.equal(p.$("elimina").disabled, false);
});

test("elimina di una chat già eliminata altrove vale come eliminata", async () => {
  const p = await apriPagina([chat(1), chat(2)]);
  p.stato.chat = p.stato.chat.filter((c) => c.id !== 1);
  p.$("elimina").click();
  await giro();
  assert.equal(p.$("titolo").textContent, "Chat 2");
});

test("durante l'eliminazione non si invia; se intanto si apre un'altra chat, resta quella", async () => {
  const lenta = promessa();
  const p = await apriPagina([chat(1), chat(2), chat(3)], (s) => { s.guasti.eliminaChat = [lenta]; });
  p.$("elimina").click();
  await p.invia("ciao");
  assert.equal(p.chiamate("inviaMessaggio").length, 0);
  await p.apri(3);
  lenta.risolvi();
  await giro();
  assert.equal(p.$("titolo").textContent, "Chat 3");
  assert.deepEqual(p.voci().map((b) => b.dataset.id), ["2", "3"]);
});

// ---------------- Lettori di schermo e fuoco ----------------

test("aprire una chat non la annuncia tutta; la prima risposta invece sì", async () => {
  const p = await apriPagina([chat(1), chat(2, { messaggi: [messaggio("utente", "a")] })]);
  let durante = null;
  const invia = p.api.inviaMessaggio;
  p.api.inviaMessaggio = (...a) => {
    durante = p.$("messaggi").getAttribute("aria-live");
    return invia(...a);
  };
  assert.equal(p.$("messaggi").getAttribute("aria-live"), "off");
  await p.invia("ciao");
  assert.equal(durante, "polite");
  await p.apri(2);
  assert.equal(p.$("messaggi").getAttribute("aria-live"), "off");
});

test("dopo il pulsante Invia il fuoco torna nella casella", async () => {
  const p = await apriPagina([chat(1)]);
  p.scrivi("ciao");
  p.$("invia").focus();
  p.$("invia").click();
  await giro();
  assert.equal(p.documento.activeElement, p.$("domanda"));
});

test("dopo un'eliminazione il fuoco va su Nuova conversazione", async () => {
  const p = await apriPagina([chat(1), chat(2)]);
  p.$("elimina").focus();
  p.$("elimina").click();
  await giro();
  assert.equal(p.documento.activeElement, p.$("nuova"));
});

for (const esito of ["riuscito", "fallito"]) {
  test(`invio ${esito}: l'elenco smette subito di dire che si aspetta, senza attendere la sua rilettura`, async () => {
    const p = await apriPagina([chat(1)], (s) => { s.guasti.inviaMessaggio = esito === "fallito" ? [errore(503)] : []; });
    p.stato.guasti.elencaChat = [promessa()];
    await p.invia("ciao");
    assert.doesNotMatch(p.voci()[0].textContent, /in attesa/);
  });
}

// ---------------- Casi trovati con i difetti inseriti apposta ----------------

test("errore salvato mentre si guarda un'altra chat: i suoi messaggi non compaiono qui", async () => {
  const attesa = promessa();
  const p = await apriPagina([chat(1), chat(2, { messaggi: [messaggio("utente", "mio")] })]);
  p.api.inviaMessaggio = async (id, testo) => {
    await attesa;
    p.stato.chat[0].messaggi.push(messaggio("utente", testo), messaggio("errore", "guasto"));
    throw errore(502, "guasto");
  };
  await p.invia("ciao");
  await p.apri(2);
  attesa.risolvi();
  await giro();
  assert.deepEqual(p.messaggi(), [["utente", "mio"]]);
  assert.equal(p.avviso(), null);
});

test("cambiando chat il ricontrollo si ferma subito, anche se la nuova chat è lenta ad aprirsi", async () => {
  const p = await apriPagina([chat(1, { in_corso: true }), chat(2)]);
  p.stato.guasti.leggiChat = [promessa()];
  await p.apri(2);
  assert.equal(p.timer.length, 0);
});

test("mentre la chat si carica lo si dice, poi sparisce", async () => {
  const lenta = promessa();
  const p = await apriPagina([chat(1), chat(2)]);
  assert.equal(p.$("caricamento").hidden, true);
  p.stato.guasti.leggiChat = [lenta];
  await p.apri(2);
  assert.equal(p.$("caricamento").hidden, false);
  lenta.risolvi();
  await giro();
  assert.equal(p.$("caricamento").hidden, true);
});

test("il testo salvato da una chat eliminata si usa una volta sola", async () => {
  const p = await apriPagina([chat(1)]);
  p.stato.chat = [];
  await p.invia("ciao");
  p.$("nuova").click();
  await giro();
  await p.invia("ciao");
  p.$("nuova").click();
  await giro();
  assert.equal(p.chiamate("creaChat").length, 2);
  assert.equal(p.$("domanda").value, "");
});

// Il testo in scrittura in una chat eliminata altrove si ritrova nella prossima conversazione nuova.
async function testoNellaNuova(p) {
  assert.match(p.avvisoElenco(), /non esiste.*prossima conversazione nuova/);
  p.$("nuova").click();
  await giro();
  return p.$("domanda").value;
}

test("chat eliminata altrove durante il ricontrollo: il testo in scrittura non si perde", async () => {
  const p = await apriPagina([chat(1, { in_corso: true })]);
  p.scrivi("da tenere");
  p.stato.chat = [];
  await p.scatta();
  assert.equal(p.$("chat-aperta").hidden, true);
  assert.equal(await testoNellaNuova(p), "da tenere");
});

test("chat eliminata altrove e riaperta: il testo messo da parte non si perde", async () => {
  const p = await apriPagina([chat(2), chat(1)]);
  await p.apri(1);
  p.scrivi("da tenere");
  await p.apri(2);
  p.stato.chat = p.stato.chat.filter((c) => c.id !== 1);
  await p.apri(1);
  assert.equal(await testoNellaNuova(p), "da tenere");
});

test("chat eliminata altrove, scoperta mentre se ne guarda un'altra: si tiene il testo giusto", async () => {
  const p = await apriPagina([chat(2), chat(1)]);
  await p.apri(1);
  p.scrivi("della 1");
  await p.apri(2);
  const lenta = promessa();
  p.stato.guasti.leggiChat = [lenta];
  await p.apri(1);
  await p.apri(2);
  p.scrivi("della 2");
  p.stato.chat = p.stato.chat.filter((c) => c.id !== 1);
  lenta.risolvi();
  await giro();
  assert.equal(p.$("domanda").value, "della 2");
  p.stato.chat[0].messaggi.push(messaggio("utente", "x"), messaggio("assistente", "y"));
  await p.apri(2);
  p.$("nuova").click();
  await giro();
  assert.equal(p.$("domanda").value, "della 1");
});

test("rinomina di una chat eliminata altrove: il testo in scrittura non si perde", async () => {
  const p = await apriPagina([chat(1)]);
  p.scrivi("da tenere");
  p.$("rinomina").click();
  p.stato.chat = [];
  p.$("campo-titolo").value = "Altro";
  p.$("salva-titolo").click();
  await giro();
  assert.equal(await testoNellaNuova(p), "da tenere");
});

test("chat eliminata mentre si invia: si tengono la domanda e quello scritto durante l'attesa", async () => {
  const lento = promessa();
  const p = await apriPagina([chat(1)], (s) => { s.guasti.inviaMessaggio = [lento]; });
  await p.invia("inviata");
  p.scrivi("scritta dopo");
  p.stato.chat = [];
  lento.risolvi();
  await giro();
  assert.equal(await testoNellaNuova(p), "inviata\n\nscritta dopo");
});

test("due chat eliminate altrove una dopo l'altra: si tengono i due testi", async () => {
  const p = await apriPagina([chat(2), chat(1)]);
  p.scrivi("della 2");
  await p.apri(1);
  p.scrivi("della 1");
  await p.apri(2);
  p.stato.guasti.elencaChat = [errore(503, "Database spento.")]; // l'elenco vecchio mostra ancora la 1
  p.stato.chat = [];
  await p.apri(2);
  await p.apri(1);
  assert.equal(await testoNellaNuova(p), "della 2\n\ndella 1");
});

test("chat eliminata altrove senza testo o con soli spazi: niente da tenere", async () => {
  const p = await apriPagina([chat(1)]);
  p.scrivi("   ");
  p.stato.chat = [];
  await p.apri(1);
  assert.equal(p.avvisoElenco(), "La conversazione non esiste.");
  p.$("nuova").click();
  await giro();
  assert.equal(p.$("domanda").value, "");
});

test("eliminata di proposito da qui: il testo in scrittura se ne va con la chat", async () => {
  const p = await apriPagina([chat(1)]);
  p.scrivi("da buttare");
  p.$("elimina").click();
  await giro();
  p.$("nuova").click();
  await giro();
  assert.equal(p.$("domanda").value, "");
});

test("rilettura fallita dopo la risposta: i messaggi precedenti restano", async () => {
  const p = await apriPagina([chat(1, { messaggi: [messaggio("utente", "a"), messaggio("assistente", "b")] })]);
  p.stato.guasti.leggiChat = [errore(503)];
  await p.invia("c");
  assert.deepEqual(p.messaggi().map((m) => m[1]), ["a", "b", "c", "R: c"]);
});

test("rinomina con l'elenco non leggibile: il titolo in alto cambia lo stesso", async () => {
  const guasto = () => errore(503, "Database spento.");
  const p = await apriPagina([], (s) => { s.guasti.elencaChat = [guasto(), guasto()]; });
  p.$("nuova").click();
  await giro();
  p.$("rinomina").click();
  p.$("campo-titolo").value = "Altro";
  p.$("salva-titolo").click();
  await giro();
  assert.equal(p.$("titolo").textContent, "Altro");
});

// ---------------- Passi dell'agente durante l'attesa (Issue #68) ----------------

const FRASE = "Elaborazione in corso: può richiedere alcuni minuti.";
const timerDa = (p, ms) => p.timer.filter((t) => t.ms === ms).length;

test("durante l'attesa si mostra l'ultimo passo, uno alla volta", async () => {
  const p = await apriPagina([chat(1)], (s) => { s.guasti.inviaMessaggio = [promessa()]; });
  await p.invia("ciao");
  assert.equal(p.passo(), FRASE);
  assert.deepEqual(p.timer.map((t) => t.ms), [1000]);
  p.stato.passi[1] = "Leggo la domanda";
  await p.scatta();
  assert.equal(p.passo(), "Leggo la domanda");
  p.stato.passi[1] = "Cerco nelle linee guida";
  await p.scatta();
  assert.equal(p.passo(), "Cerco nelle linee guida");
  assert.deepEqual(p.timer.map((t) => t.ms), [1000]);
  assert.deepEqual(p.chiamate("leggiAvanzamento"), [["leggiAvanzamento", 1], ["leggiAvanzamento", 1]]);
});

test("passo null: resta la frase fissa", async () => {
  const p = await apriPagina([chat(1)], (s) => { s.guasti.inviaMessaggio = [promessa()]; });
  await p.invia("ciao");
  await p.scatta();
  assert.equal(p.passo(), FRASE);
  assert.equal(timerDa(p, 1000), 1);
});

test("a fine turno la frase torna quella fissa e non restano timer dell'avanzamento", async () => {
  const attesa = promessa();
  const p = await apriPagina([chat(1)], (s) => { s.guasti.inviaMessaggio = [attesa]; });
  await p.invia("ciao");
  p.stato.passi[1] = "Controllo la risposta";
  await p.scatta();
  attesa.risolvi();
  await giro();
  assert.equal(p.attesa(), false);
  assert.equal(timerDa(p, 1000), 0);
  // Il back-end finto ha ancora il passo: la prossima attesa non deve mostrarlo prima di rileggerlo.
  p.stato.guasti.inviaMessaggio = [promessa()];
  await p.invia("ancora");
  assert.equal(p.passo(), FRASE);
});

test("anche dopo un errore dell'invio il passo sparisce", async () => {
  const attesa = promessa();
  const p = await apriPagina([chat(1)], (s) => { s.guasti.inviaMessaggio = [attesa]; });
  await p.invia("ciao");
  p.stato.passi[1] = "Leggo la domanda";
  await p.scatta();
  attesa.rifiuta(errore(503, "Database spento."));
  await giro();
  assert.equal(timerDa(p, 1000), 0);
  p.stato.guasti.inviaMessaggio = [promessa()];
  await p.invia("ciao");
  assert.equal(p.passo(), FRASE);
});

test("un passo arrivato dopo la risposta non si mostra", async () => {
  const attesa = promessa();
  const tardi = promessa();
  const p = await apriPagina([chat(1)], (s) => {
    s.guasti.inviaMessaggio = [attesa];
    s.guasti.leggiAvanzamento = [{ poi: tardi }];
  });
  await p.invia("ciao");
  p.stato.passi[1] = "Controllo la risposta";
  await p.scatta(); // la lettura del passo parte ma arriva dopo la risposta
  attesa.risolvi();
  await giro();
  tardi.risolvi();
  await giro();
  assert.equal(p.attesa(), false);
  assert.equal(timerDa(p, 1000), 0, "nessun controllo dell'avanzamento riprogrammato");
  p.stato.guasti.inviaMessaggio = [promessa()];
  delete p.stato.passi[1];
  await p.invia("ancora");
  assert.equal(p.passo(), FRASE);
});

test("il passo appartiene alla chat aperta", async () => {
  const p = await apriPagina([chat(1), chat(2)], (s) => { s.guasti.inviaMessaggio = [promessa()]; });
  await p.invia("ciao");
  p.stato.passi[1] = "Leggo la domanda";
  p.stato.passi[2] = "Passo di un'altra chat";
  await p.scatta();
  await p.apri(2);
  assert.equal(p.attesa(), false);
  assert.equal(p.passo(), FRASE);
  // Il controllo continua per la chat che aspetta, non per quella aperta.
  p.stato.passi[1] = "Cerco nelle linee guida";
  await p.scatta();
  assert.equal(p.passo(), FRASE);
  await p.apri(1);
  assert.equal(p.attesa(), true);
  assert.equal(p.passo(), "Cerco nelle linee guida");
  assert.ok(p.chiamate("leggiAvanzamento").every((c) => c[1] === 1), "nessuna lettura per la chat 2");
});

test("errore di leggiAvanzamento: nessun avviso, si riprova", async () => {
  const p = await apriPagina([chat(1)], (s) => {
    s.guasti.inviaMessaggio = [promessa()];
    s.guasti.leggiAvanzamento = [errore(503)];
  });
  await p.invia("ciao");
  p.stato.passi[1] = "Leggo la domanda";
  await p.scatta();
  assert.equal(p.avviso(), null);
  assert.equal(p.passo(), FRASE);
  assert.deepEqual(p.timer.map((t) => t.ms), [1000]);
  await p.scatta();
  assert.equal(p.passo(), "Leggo la domanda");
});

test("chat in attesa altrove: il ricontrollo mostra il passo", async () => {
  const p = await apriPagina([chat(1, { in_corso: true, messaggi: [messaggio("utente", "ciao")] })],
    (s) => { s.passi[1] = "Verifico gli allergeni"; });
  assert.equal(p.passo(), FRASE);
  await p.scatta();
  assert.equal(p.passo(), "Verifico gli allergeni");
  assert.deepEqual(p.timer.map((t) => t.ms), [3000]);
  p.stato.passi[1] = "Controllo la risposta";
  await p.scatta();
  assert.equal(p.passo(), "Controllo la risposta");
});

test("chat in attesa altrove: lasciandola il passo letto non resta", async () => {
  const p = await apriPagina([chat(1, { in_corso: true, messaggi: [messaggio("utente", "ciao")] }), chat(2)],
    (s) => { s.passi[1] = "Verifico gli allergeni"; });
  await p.scatta();
  await p.apri(2);
  delete p.stato.passi[1];
  await p.apri(1);
  assert.equal(p.attesa(), true);
  assert.equal(p.passo(), FRASE);
});

test("chat in attesa altrove: lettura del passo fallita, nessun avviso", async () => {
  const p = await apriPagina([chat(1, { in_corso: true, messaggi: [messaggio("utente", "ciao")] })],
    (s) => { s.guasti.leggiAvanzamento = [errore(503)]; });
  await p.scatta();
  assert.equal(p.avviso(), null);
  assert.equal(p.passo(), FRASE);
  assert.deepEqual(p.timer.map((t) => t.ms), [3000]);
});

test("il testo del passo è testo semplice", async () => {
  const p = await apriPagina([chat(1)], (s) => { s.guasti.inviaMessaggio = [promessa()]; });
  await p.invia("ciao");
  p.stato.passi[1] = "<b>x</b>";
  await p.scatta();
  assert.equal(p.$("passo").querySelector("b"), null);
  assert.equal(p.passo(), "<b>x</b>");
});
