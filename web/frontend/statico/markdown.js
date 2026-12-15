// Dal Markdown della risposta a HTML sicuro. La risposta del modello non è fidata: marked la
// converte, DOMPurify toglie tutto quello che non è in elenco. Le due librerie si ricevono come
// parametri, così la stessa funzione si prova con Node (tests/js/markdown.test.mjs).

import { urlSicuro } from "./logica.js";

// Niente immagini, moduli, stili, id o classi: solo testo, elenchi, tabelle, codice e collegamenti.
const REGOLE = {
  ALLOWED_TAGS: ["p", "br", "hr", "h1", "h2", "h3", "h4", "h5", "h6", "strong", "em", "b", "i", "del", "code", "pre",
    "blockquote", "ul", "ol", "li", "table", "thead", "tbody", "tr", "th", "td", "a"],
  ALLOWED_ATTR: ["href", "align", "start"],
  ALLOW_DATA_ATTR: false,
  ALLOW_ARIA_ATTR: false,
  RETURN_DOM: true,
};

const SPECIALI = { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" };

function comeTesto(testo) {
  return `<p>${testo.replace(/[&<>"']/g, (c) => SPECIALI[c]).replace(/\r\n|\r|\n/g, "<br>")}</p>`;
}

export function rendiMarkdown(testo, { marked, purificatore }) {
  const sorgente = testo ?? "";
  // Dove non funziona, DOMPurify restituisce l'HTML così com'è invece di ripulirlo.
  if (!purificatore.isSupported) {
    return comeTesto(sorgente);
  }
  try {
    // "[1]: ..." per il Markdown definisce un collegamento: la riga sparirebbe e le citazioni [1]
    // perderebbero le parentesi. Qui le definizioni sono spente: nessuna riga della risposta sparisce.
    const tokenizer = new marked.Tokenizer();
    tokenizer.def = () => undefined;
    const corpo = purificatore.sanitize(marked.parse(sorgente, { gfm: true, breaks: true, tokenizer }), REGOLE);
    for (const a of corpo.querySelectorAll("a")) {
      const url = urlSicuro(a.getAttribute("href"));
      if (url === null) {
        a.replaceWith(...a.childNodes);
        continue;
      }
      a.setAttribute("href", url);
      a.setAttribute("target", "_blank");
      a.setAttribute("rel", "noopener noreferrer");
    }
    return corpo.innerHTML;
  } catch {
    // Per esempio un testo annidato migliaia di volte: meglio il testo semplice che nessuna risposta.
    return comeTesto(sorgente);
  }
}
