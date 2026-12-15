// I pezzi della pagina: ricevono il documento e i dati, restituiscono elementi. Nessuno stato e
// nessuna chiamata. Tutto il testo che arriva da fuori entra con textContent, quindi non viene mai
// interpretato; l'unica eccezione è la risposta dell'assistente, già ripulita da rendiMarkdown.

import { dataElenco, descriviFonte, descriviStrumento } from "./logica.js";

const CHI = { utente: "Tu:", assistente: "Assistente:", errore: "Errore:" };
const LIMITE = "L'assistente si è fermato al numero massimo di passaggi: la risposta può essere incompleta.";
// Un turno fallito non entra nella cronologia inviata all'agente (messaggi.md): va detto (Issue #55).
const NON_RICORDATA = "La domanda non resta nella conversazione: l'assistente non la ricorderà. Ripetila.";
const RIPIEGO ="La risposta non contiene testo che si possa mostrare.";

function crea(doc, nome, classe, testo) {
  const e = doc.createElement(nome);
  if (classe) {
    e.className = classe;
  }
  if (testo !== undefined) {
    e.textContent = testo;
  }
  return e;
}

function richiudibile(doc, titolo, contenuto) {
  const d = crea(doc, "details");
  d.append(crea(doc, "summary", "", titolo), contenuto);
  return d;
}

// Un blocco largo scorre dentro il suo riquadro; tabIndex lo rende raggiungibile da tastiera.
function codiceScorrevole(pre) {
  pre.tabIndex = 0;
  return pre;
}

function inserisciRisposta(doc, corpo, html) {
  corpo.innerHTML = html;
  if (corpo.textContent.trim() === "") {
    corpo.textContent = RIPIEGO;
    return;
  }
  for (const tabella of corpo.querySelectorAll("table")) {
    const riquadro = crea(doc, "div", "scorre");
    riquadro.tabIndex = 0;
    riquadro.setAttribute("role", "region");
    riquadro.setAttribute("aria-label", "Tabella");
    tabella.replaceWith(riquadro);
    riquadro.append(tabella);
  }
  corpo.querySelectorAll("pre").forEach(codiceScorrevole);
}

// rendi: da Markdown a HTML ripulito.
export function bollaMessaggio(doc, messaggio, rendi) {
  const bolla = crea(doc, "article", `messaggio ${messaggio.ruolo}`);
  const corpo = crea(doc, "div", "testo");
  bolla.append(crea(doc, "span", "solo-lettori", CHI[messaggio.ruolo]), corpo);
  if (messaggio.ruolo !== "assistente") {
    corpo.textContent = messaggio.testo;
    if (messaggio.ruolo === "errore") {
      bolla.setAttribute("role", "alert");
      bolla.append(crea(doc, "p", "nota-errore", NON_RICORDATA));
    }
    return bolla;
  }
  inserisciRisposta(doc, corpo, rendi(messaggio.testo));
  if (messaggio.limite_raggiunto) {
    bolla.append(crea(doc, "p", "limite", LIMITE));
  }
  bolla.append(...[pannelloFonti(doc, messaggio.fonti), pannelloStrumenti(doc, messaggio.strumenti)].filter(Boolean));
  return bolla;
}

export function pannelloFonti(doc, fonti) {
  if (fonti.length === 0) {
    return null;
  }
  const pannello = crea(doc, "section", "fonti");
  const lista = crea(doc, "ul");
  for (const fonte of fonti) {
    const { etichetta, testo, url, estratto } = descriviFonte(fonte);
    const riga = crea(doc, "li");
    const descrizione = crea(doc, url ? "a" : "span", "descrizione", testo);
    if (url) {
      descrizione.href = url;
      descrizione.target = "_blank";
      descrizione.rel = "noopener noreferrer";
    }
    const contenuto = crea(doc, "div");
    contenuto.append(descrizione);
    if (estratto) {
      contenuto.append(richiudibile(doc, "Estratto", crea(doc, "blockquote", "", estratto)));
    }
    riga.append(crea(doc, "span", "etichetta", etichetta), contenuto);
    lista.append(riga);
  }
  pannello.append(crea(doc, "h3", "", "Fonti"), lista);
  return pannello;
}

export function pannelloStrumenti(doc, strumenti) {
  if (strumenti.length === 0) {
    return null;
  }
  const lista = crea(doc, "ul");
  for (const strumento of strumenti) {
    const { nome, argomenti, esito, durata, risultato } = descriviStrumento(strumento);
    const testata = crea(doc, "div", "testata");
    const segnoEsito = crea(doc, "span", "esito", esito);
    segnoEsito.dataset.esito = strumento.esito;
    testata.append(crea(doc, "code", "nome", nome), segnoEsito, crea(doc, "span", "durata", durata));
    const riga = crea(doc, "li");
    riga.append(testata, crea(doc, "div", "argomenti", `Argomenti: ${argomenti || "nessuno"}`));
    if (risultato !== null) {
      riga.append(richiudibile(doc, "Risultato", codiceScorrevole(crea(doc, "pre", "", risultato))));
    }
    lista.append(riga);
  }
  const pannello = richiudibile(doc, `Strumenti utilizzati (${strumenti.length})`, lista);
  pannello.className = "strumenti";
  return pannello;
}

// voce: una riga di GET /chat, più inAttesa se la pagina aspetta la sua risposta.
export function voceElenco(doc, voce, aperta, adesso) {
  const pulsante = crea(doc, "button");
  pulsante.type = "button";
  pulsante.dataset.id = String(voce.id);
  if (aperta) {
    pulsante.setAttribute("aria-current", "true");
  }
  const data = voce.inAttesa ? "in attesa di risposta…" : dataElenco(voce.ultimo_messaggio ?? voce.creata, adesso);
  pulsante.append(crea(doc, "span", "titolo", voce.titolo), crea(doc, "span", "data", data));
  const riga = crea(doc, "li");
  riga.append(pulsante);
  return riga;
}
