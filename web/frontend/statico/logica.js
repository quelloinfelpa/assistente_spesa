// Funzioni "pure" della pagina: ricevono dati e restituiscono testo, senza toccare la pagina né
// la rete. Per questo si provano con Node (tests/js/logica.test.mjs).

// Lo stesso limite del back-end (RichiestaMessaggio).
export const MASSIMO_DOMANDA = 4000;

const MESI = ["gennaio", "febbraio", "marzo", "aprile", "maggio", "giugno", "luglio", "agosto", "settembre",
  "ottobre", "novembre", "dicembre"];

const dueCifre = (n) => String(n).padStart(2, "0");

const stessoGiorno = (a, b) =>
  a.getFullYear() === b.getFullYear() && a.getMonth() === b.getMonth() && a.getDate() === b.getDate();

// La data dell'elenco, nell'ora del PC: "oggi, 10:42", "ieri, 16:05", "18 novembre", "18 novembre 2025".
// Costruita a mano e non con toLocaleString, che dà formati diversi da un sistema all'altro.
export function dataElenco(iso, adesso) {
  const d = new Date(iso ?? "");
  if (Number.isNaN(d.getTime())) {
    return "";
  }
  const ora = `${dueCifre(d.getHours())}:${dueCifre(d.getMinutes())}`;
  if (stessoGiorno(d, adesso)) {
    return `oggi, ${ora}`;
  }
  // Il giorno prima sul calendario, non 24 ore prima: con l'ora legale un giorno ne dura 23 o 25.
  if (stessoGiorno(d, new Date(adesso.getFullYear(), adesso.getMonth(), adesso.getDate() - 1))) {
    return `ieri, ${ora}`;
  }
  const giorno = `${d.getDate()} ${MESI[d.getMonth()]}`;
  return d.getFullYear() === adesso.getFullYear() ? giorno : `${giorno} ${d.getFullYear()}`;
}

const testoPieno = (v) => typeof v === "string" && v.trim() !== "";

// Il testo da mostrare quando una chiamata va male.
//   codice: codice HTTP, oppure null se la risposta non è arrivata;
//   corpo:  il JSON della risposta (null se non era JSON).
export function testoErrore(codice, corpo) {
  if (codice === null) {
    return "Il front-end non risponde: controllare che sia avviato.";
  }
  // I messaggi del back-end ({"errore": "..."}) sono già in italiano e comprensibili.
  return testoPieno(corpo?.errore) ? corpo.errore : `Errore imprevisto (codice ${codice}).`;
}

// L'indirizzo se è http o https completo, altrimenti null: le fonti e la risposta non sono fidate.
export function urlSicuro(url) {
  if (!/^https?:\/\//i.test(url)) {
    return null;
  }
  try {
    return new URL(url).href;
  } catch {
    return null;
  }
}

// La riga di una fonte: "[1]" e "Linee guida CREA 2018 – direttiva – sezione, p. 45".
export function descriviFonte(fonte) {
  const parti = [fonte.documento, fonte.direttiva, fonte.sezione].filter(testoPieno).join(" – ");
  return {
    etichetta: `[${fonte.numero}]`,
    testo: fonte.pagina == null ? parti : `${parti}, p. ${fonte.pagina}`,
    url: urlSicuro(fonte.url),
    estratto: testoPieno(fonte.estratto) ? fonte.estratto : null,
  };
}

const valore = (v) => (typeof v === "string" ? v : JSON.stringify(v));

// Una riga del pannello degli strumenti. Argomenti e risultato sono mostrati per intero: il
// pannello serve a controllare che cosa è stato davvero chiesto e ricevuto.
export function descriviStrumento(s) {
  return {
    nome: s.nome,
    argomenti: Object.entries(s.argomenti).map(([k, v]) => `${k}: ${valore(v)}`).join(", "),
    esito: s.codice ? `${s.esito} (${s.codice})` : s.esito,
    durata: s.durata_ms < 1000 ? `${s.durata_ms} ms` : `${(s.durata_ms / 1000).toFixed(1).replace(".", ",")} s`,
    risultato: s.risultato == null ? null : JSON.stringify(s.risultato, null, 2),
  };
}

// I caratteri si contano come nel back-end: tolti gli spazi ai bordi, e un'emoji vale uno
// (length la conterebbe due).
export function domandaValida(testo) {
  const lunghezza = [...testo.trim()].length;
  return lunghezza > 0 && lunghezza <= MASSIMO_DOMANDA;
}
