// Collega la pagina (index.html), lo stato in memoria e le chiamate al back-end (api.js).
// Le dipendenze arrivano da fuori, così i test usano index.html vero con API e orologio finti.

import * as apiVera from "./api.js";
import { domandaValida, MASSIMO_DOMANDA } from "./logica.js";
import { rendiMarkdown } from "./markdown.js";
import { marked } from "./vendor/marked.esm.js";
import purificatore from "./vendor/purify.es.mjs";
import { bollaMessaggio, voceElenco } from "./vista.js";

const RICONTROLLO_MS = 3000;
const AVANZAMENTO_MS = 1000; // ogni quanto si chiede l'ultimo passo dell'agente durante l'attesa
const MASSIMO_TITOLO = 100;

const lunghezza = (testo) => [...testo].length;

// documento: la pagina; api: le funzioni di api.js; rendi(testo): da Markdown a HTML ripulito;
// adesso(): la data di oggi; programma(azione, ms): esegue più tardi e restituisce come annullare.
export async function avvia({ documento, api, rendi, adesso, programma }) {
  const $ = (id) => documento.getElementById(id);

  const stato = {
    elenco: null, // voci di GET /chat (null finché non si riesce a leggerle)
    aperta: null, // id della chat aperta
    dati: null, // GET /chat/{id} della chat aperta (null finché non è letta)
    attesa: null, // invio in corso: {id, testo, prima}; uno solo in tutta la pagina
    bozze: new Map(), // id → testo non inviato; "nuova" è per la prossima conversazione creata
    avvisi: new Map(), // id → {testo, daRicontrollo}
    eliminazioni: new Set(), // id in corso di eliminazione
    rinomina: false, // PATCH in corso
    creazione: false, // POST /chat in corso: la chat ancora aperta non riceve domande
    passi: new Map(), // id → ultimo passo dell'agente letto da GET /chat/{id}/avanzamento
  };
  let lettura = 0; // numero dell'ultima lettura della chat aperta: le precedenti si ignorano
  let annullaRicontrollo = null;
  let annullaAvanzamento = null;
  // La frase senza passi sta solo in index.html.
  const FRASE_ATTESA = $("passo").textContent;
  // La chat nella pagina: quanti messaggi mostra e se è già stata letta.
  let disegnata = { id: null, quanti: 0, letta: false };

  // ---------------- Disegno ----------------

  const voceAperta = () => stato.elenco?.find((v) => v.id === stato.aperta);
  const titoloAperto = () => voceAperta()?.titolo ?? stato.dati?.titolo ?? "";
  const inAttesaQui = () => stato.attesa !== null && stato.attesa.id === stato.aperta;
  const occupata = () => inAttesaQui() || stato.dati?.in_corso === true;

  // Un avviso uguale non si riscrive: i lettori di schermo lo annuncerebbero di nuovo.
  function scriviAvviso(riquadro, testo) {
    const spazio = riquadro.querySelector(".testo-avviso");
    if (spazio.textContent !== (testo ?? "")) {
      spazio.textContent = testo ?? "";
    }
    riquadro.hidden = !testo;
  }

  function avvisoElenco(testo, conRiprova = false) {
    $("riprova").hidden = !conRiprova;
    scriviAvviso($("avviso-elenco"), testo);
  }

  function disegnaElenco() {
    const conFuoco = $("elenco").contains(documento.activeElement) ? documento.activeElement.dataset.id : null;
    $("elenco").replaceChildren(...(stato.elenco ?? []).map((voce) =>
      voceElenco(documento, { ...voce, inAttesa: stato.attesa?.id === voce.id }, voce.id === stato.aperta, adesso())));
    if (conFuoco !== null) {
      [...$("elenco").querySelectorAll("button")].find((b) => b.dataset.id === conFuoco)?.focus();
    }
    $("chat-aperta").hidden = stato.aperta === null;
    $("vuoto").hidden = stato.aperta !== null || stato.elenco === null;
    $("vuoto").textContent = stato.elenco?.length
      ? "Scegli una conversazione dall'elenco."
      : "Nessuna conversazione. Premi «Nuova conversazione» per cominciare.";
  }

  // Aggiunge solo i messaggi nuovi: così i riquadri aperti restano aperti e i lettori di schermo
  // non rileggono tutta la chat.
  function disegnaMessaggi() {
    const messaggi = stato.dati?.messaggi ?? [];
    const contenitore = $("messaggi");
    const cambiata = disegnata.id !== stato.aperta || messaggi.length < disegnata.quanti ||
      (stato.dati === null && disegnata.letta);
    if (cambiata) {
      // Aprire una chat non è un messaggio nuovo: non va annunciata per intero.
      contenitore.setAttribute("aria-live", "off");
      contenitore.replaceChildren();
      disegnata = { id: stato.aperta, quanti: 0, letta: false };
    } else if (disegnata.letta) {
      contenitore.setAttribute("aria-live", "polite");
    }
    const nuovi = messaggi.slice(disegnata.quanti).map((m) => bollaMessaggio(documento, m, rendi));
    contenitore.append(...nuovi);
    const primaRisposta = disegnata.letta ? nuovi[0] : null;
    disegnata.quanti = messaggi.length;
    disegnata.letta = stato.dati !== null;
    return { nuovi: nuovi.length > 0, primaRisposta };
  }

  function disegnaChat() {
    if (stato.aperta === null) {
      return;
    }
    $("titolo").textContent = titoloAperto();
    const { nuovi, primaRisposta } = disegnaMessaggi();
    const eraInAttesa = !$("attesa").hidden;
    $("attesa").hidden = !occupata();
    // Un passo alla volta, come testo semplice; riscritto solo se cambia (lo legge chi usa un lettore di schermo).
    const passo = (occupata() && stato.passi.get(stato.aperta)) || FRASE_ATTESA;
    if ($("passo").textContent !== passo) {
      $("passo").textContent = passo;
    }
    // La domanda appena inviata si mostra subito, finché non arriva con i messaggi salvati.
    const daMostrare = inAttesaQui() && (stato.dati?.messaggi.length ?? 0) <= stato.attesa.prima;
    $("domanda-in-attesa").replaceChildren(...(daMostrare
      ? [bollaMessaggio(documento, { ruolo: "utente", testo: stato.attesa.testo }, rendi)] : []));
    $("senza-messaggi").hidden = stato.dati === null || stato.dati.messaggi.length > 0 || occupata();
    $("caricamento").hidden = stato.dati !== null || stato.avvisi.has(stato.aperta);
    const avviso = stato.avvisi.get(stato.aperta)?.testo ?? null;
    const avvisoNuovo = avviso !== null && $("avviso").hidden;
    scriviAvviso($("avviso"), avviso);
    aggiornaComandi();
    if (nuovi || avvisoNuovo || occupata() !== eraInAttesa) {
      const zona = $("conversazione");
      // Di una risposta lunga si vuole vedere l'inizio, non la fine.
      zona.scrollTop = primaRisposta && !occupata() ? primaRisposta.offsetTop - 16 : zona.scrollHeight;
    }
  }

  const invioPossibile = () =>
    stato.aperta !== null && stato.dati !== null && stato.attesa === null && !occupata() &&
    !stato.creazione && !stato.eliminazioni.has(stato.aperta) && domandaValida($("domanda").value);

  function aggiornaComandi() {
    // Durante la creazione si legge ma non si scrive: il testo andrebbe alla chat vecchia.
    $("domanda").readOnly = stato.creazione;
    $("invia").disabled = !invioPossibile();
    $("elimina").disabled = occupata() || stato.eliminazioni.has(stato.aperta);
    const caratteri = lunghezza($("domanda").value.trim());
    const avviso = $("troppo-lungo");
    avviso.hidden = caratteri <= MASSIMO_DOMANDA;
    avviso.textContent = avviso.hidden ? "" : `Messaggio troppo lungo: ${caratteri} caratteri su ${MASSIMO_DOMANDA}.`;
  }

  function scriviDomanda(testo) {
    $("domanda").value = testo;
    aggiornaComandi();
  }

  // ---------------- Lettura ----------------

  async function caricaElenco({ silenzioso = false } = {}) {
    try {
      stato.elenco = await api.elencaChat();
      if (!silenzioso) {
        avvisoElenco(null);
      }
    } catch (e) {
      if (!silenzioso) {
        avvisoElenco(e.message, true);
      }
    }
    disegnaElenco();
    disegnaChat();
  }

  // Legge una chat e, se è ancora quella aperta, la mostra. Restituisce i dati letti.
  async function leggi(id) {
    const numero = stato.aperta === id ? ++lettura : null;
    const dati = await api.leggiChat(id);
    if (numero === lettura && stato.aperta === id) {
      stato.dati = dati;
      programmaRicontrollo();
      disegnaChat();
    }
    return dati;
  }

  function fermaRicontrollo() {
    annullaRicontrollo?.();
    annullaRicontrollo = null;
  }

  // La chat aspetta una risposta che questa pagina non riceverà (pagina ricaricata, altra scheda,
  // collegamento caduto): si rilegge finché arriva.
  function programmaRicontrollo() {
    fermaRicontrollo();
    if (stato.dati?.in_corso && !inAttesaQui()) {
      const id = stato.aperta;
      annullaRicontrollo = programma(() => ricontrolla(id), RICONTROLLO_MS);
    }
  }

  async function ricontrolla(id) {
    annullaRicontrollo = null;
    try {
      const dati = await leggi(id);
      if (stato.avvisi.get(id)?.daRicontrollo) {
        stato.avvisi.delete(id);
        disegnaChat();
      }
      if (dati.in_corso) {
        await passoDaRicontrollo(id);
      } else {
        await caricaElenco({ silenzioso: true });
      }
    } catch (e) {
      if (e.codice === 404) {
        await chatSparita(id, e.message);
      } else if (stato.aperta === id) {
        stato.avvisi.set(id, { testo: e.message, daRicontrollo: true });
        programmaRicontrollo();
        disegnaChat();
      }
    }
  }

  // ---------------- Passi dell'agente (decisione 0015, Issue #68) ----------------

  // GET /chat/{id}/avanzamento: il testo del passo, o null. Un passo vuoto o non testo vale null.
  async function passoLetto(id) {
    const { passo } = await api.leggiAvanzamento(id);
    return typeof passo === "string" && passo.trim() !== "" ? passo : null;
  }

  function ricordaPasso(id, passo) {
    if (passo === null) {
      stato.passi.delete(id);
    } else {
      stato.passi.set(id, passo);
    }
  }

  // Mentre questa pagina aspetta la risposta, ogni secondo si chiede l'ultimo passo. Il controllo segue
  // l'attesa, non la chat aperta: continua anche se si guarda un'altra chat e finisce con fineAttesa.
  function programmaAvanzamento(attesa) {
    annullaAvanzamento = programma(() => controllaAvanzamento(attesa), AVANZAMENTO_MS);
  }

  async function controllaAvanzamento(attesa) {
    annullaAvanzamento = null;
    let passo;
    try {
      passo = await passoLetto(attesa.id);
    } catch {
      passo = undefined; // il passo è solo informativo: nessun avviso, si riprova
    }
    // Arrivato dopo la fine dell'attesa: non deve rimettere un passo sulla pagina.
    if (stato.attesa !== attesa) {
      return;
    }
    if (passo !== undefined) {
      ricordaPasso(attesa.id, passo);
      disegnaChat();
    }
    programmaAvanzamento(attesa);
  }

  // Chat in attesa di una risposta che questa pagina non riceverà: il ricontrollo legge anche il passo.
  async function passoDaRicontrollo(id) {
    try {
      const passo = await passoLetto(id);
      if (stato.aperta === id && stato.dati?.in_corso && !inAttesaQui()) {
        ricordaPasso(id, passo);
        disegnaChat();
      }
    } catch {
      // come sopra: nessun avviso, al prossimo ricontrollo si riprova
    }
  }

  // ---------------- Aprire e chiudere ----------------

  function mostraAperta(id) {
    // La casella appartiene alla chat aperta: cambiando chat il testo si mette da parte.
    if (stato.aperta !== null) {
      stato.bozze.set(stato.aperta, $("domanda").value);
    }
    if (stato.aperta !== id) {
      chiudiRinomina();
    }
    // Restano solo i passi della chat che questa pagina aspetta: gli altri vengono dal ricontrollo
    // e si rileggono alla prossima volta.
    for (const altra of [...stato.passi.keys()]) {
      if (altra !== stato.attesa?.id) {
        stato.passi.delete(altra);
      }
    }
    fermaRicontrollo();
    lettura++;
    stato.aperta = id;
    stato.dati = null;
    scriviDomanda(stato.bozze.get(id) ?? "");
    disegnaElenco();
    disegnaChat();
  }

  async function apri(id) {
    const avvisoPrima = stato.avvisi.get(id);
    avvisoElenco(null);
    mostraAperta(id);
    try {
      await leggi(id);
      // L'avviso di una lettura fallita non vale più; quello di un invio fallito resta da leggere.
      if (avvisoPrima?.daRicontrollo && stato.avvisi.get(id) === avvisoPrima) {
        stato.avvisi.delete(id);
        disegnaChat();
      }
    } catch (e) {
      if (e.codice === 404) {
        await chatSparita(id, e.message);
      } else if (stato.aperta === id && stato.dati === null) {
        stato.avvisi.set(id, { testo: e.message, daRicontrollo: true });
        disegnaChat();
      }
    }
  }

  function dimentica(id) {
    stato.bozze.delete(id);
    stato.avvisi.delete(id);
    if (stato.aperta === id) {
      chiudiRinomina();
      fermaRicontrollo();
      stato.aperta = null;
      stato.dati = null;
      $("domanda").value = "";
      disegnata = { id: null, quanti: 0, letta: false };
    }
  }

  // La chat non esiste più: è stata eliminata da un'altra scheda. Il testo non inviato, o inviato
  // invano, passa alla prossima conversazione nuova.
  async function chatSparita(id, messaggio, inviato = "") {
    const scritto = stato.aperta === id ? $("domanda").value : stato.bozze.get(id) ?? "";
    const daTenere = [stato.bozze.get("nuova") ?? "", inviato, scritto].filter((t) => t.trim() !== "");
    dimentica(id);
    if (daTenere.length > 0) {
      stato.bozze.set("nuova", daTenere.join("\n\n"));
    }
    await caricaElenco();
    if ($("avviso-elenco").hidden) {
      avvisoElenco(daTenere.length > 0
        ? `${messaggio} Il testo è pronto nella prossima conversazione nuova.` : messaggio);
    }
  }

  async function nuova() {
    if (stato.dati?.messaggi.length === 0 && !occupata()) {
      $("domanda").focus();
      return;
    }
    $("nuova").disabled = true;
    stato.creazione = true;
    aggiornaComandi();
    try {
      const chat = await api.creaChat();
      stato.bozze.set(chat.id, stato.bozze.get("nuova") ?? "");
      stato.bozze.delete("nuova");
      await caricaElenco();
      await apri(chat.id);
      $("domanda").focus();
    } catch (e) {
      avvisoElenco(e.message, !$("riprova").hidden); // se l'elenco era da rileggere, lo è ancora
    } finally {
      stato.creazione = false;
      aggiornaComandi();
      $("nuova").disabled = false;
    }
  }

  // ---------------- Inviare ----------------

  async function invia() {
    if (!invioPossibile()) {
      return;
    }
    const id = stato.aperta;
    const testo = $("domanda").value;
    // Il pulsante si spegne: senza questo, chi usa la tastiera perderebbe il punto in cui era.
    $("domanda").focus();
    // Prima di qualunque attesa: così un doppio Invio non manda la domanda due volte.
    stato.attesa = { id, testo, prima: stato.dati.messaggi.length };
    stato.passi.delete(id);
    programmaAvanzamento(stato.attesa);
    stato.avvisi.delete(id);
    stato.bozze.delete(id);
    scriviDomanda("");
    disegnaElenco();
    disegnaChat();
    try {
      const scambio = await api.inviaMessaggio(id, testo);
      await concludi(id, scambio);
    } catch (e) {
      await gestisciErrore(id, e);
    }
    await caricaElenco({ silenzioso: true });
  }

  // Chi ha inviato smette di aspettare: si riaccende l'invio in tutta la pagina.
  function fineAttesa() {
    const { id, prima } = stato.attesa;
    annullaAvanzamento?.();
    annullaAvanzamento = null;
    stato.passi.delete(id);
    stato.attesa = null;
    disegnaElenco(); // subito: la rilettura dell'elenco può tardare o fallire
    return prima;
  }

  async function concludi(id, scambio) {
    let dati = null;
    try {
      dati = await api.leggiChat(id);
    } catch {
      // La risposta c'è già: se non si riesce a rileggere la chat, si mostra lo scambio ricevuto.
    }
    const prima = fineAttesa();
    if (stato.aperta === id) {
      lettura++;
      if (dati === null && stato.dati !== null) {
        dati = { ...stato.dati, in_corso: false,
          messaggi: [...stato.dati.messaggi.slice(0, prima), scambio.domanda, scambio.risposta] };
      }
      stato.dati = dati;
      programmaRicontrollo();
    }
    disegnaChat();
  }

  // Il back-end salva la domanda e l'errore nella chat, tranne quando non arriva al database o la
  // chat è occupata. Si distingue rileggendo: se la domanda c'è, l'errore è già nella conversazione.
  async function gestisciErrore(id, errore) {
    let sparita = errore.codice === 404;
    let dati = null;
    if (!sparita) {
      try {
        dati = await api.leggiChat(id);
      } catch (e) {
        sparita = e.codice === 404;
      }
    }
    const { testo } = stato.attesa;
    const prima = fineAttesa();
    if (sparita) {
      await chatSparita(id, errore.message, testo);
      return;
    }
    const salvata = errore.codice !== 409 &&
      dati?.messaggi.slice(prima).some((m) => m.testo.trim() === testo.trim());
    if (dati !== null && stato.aperta === id) {
      lettura++;
      stato.dati = dati;
    }
    if (!salvata) {
      stato.avvisi.set(id, { testo: errore.message, daRicontrollo: false });
      restituisci(id, testo);
    }
    if (stato.aperta === id) {
      programmaRicontrollo();
    }
    disegnaChat();
  }

  // Rimette la domanda nella casella, senza perdere ciò che è stato scritto nel frattempo.
  function restituisci(id, testo) {
    const scritto = stato.aperta === id ? $("domanda").value : stato.bozze.get(id) ?? "";
    const insieme = scritto.trim() === "" ? testo : `${testo}\n\n${scritto}`;
    if (stato.aperta === id) {
      scriviDomanda(insieme);
    } else {
      stato.bozze.set(id, insieme);
    }
  }

  // ---------------- Rinominare ed eliminare ----------------

  function apriRinomina() {
    $("campo-titolo").value = titoloAperto();
    $("modulo-titolo").hidden = false;
    $("intestazione").hidden = true;
    $("campo-titolo").focus();
    $("campo-titolo").select();
  }

  function chiudiRinomina() {
    $("modulo-titolo").hidden = true;
    $("intestazione").hidden = false;
  }

  function annullaRinomina() {
    chiudiRinomina();
    $("rinomina").focus();
  }

  async function salvaTitolo() {
    const id = stato.aperta;
    const titolo = $("campo-titolo").value.trim();
    if (stato.rinomina) {
      return;
    }
    if (titolo === "" || lunghezza(titolo) > MASSIMO_TITOLO) {
      stato.avvisi.set(id, { testo: `Il titolo deve avere da 1 a ${MASSIMO_TITOLO} caratteri.`, daRicontrollo: false });
      disegnaChat();
      return;
    }
    stato.rinomina = true;
    try {
      const chat = await api.rinominaChat(id, titolo);
      stato.avvisi.delete(id);
      const voce = stato.elenco?.find((v) => v.id === id);
      if (voce) {
        voce.titolo = chat.titolo;
      }
      if (stato.aperta === id) {
        if (stato.dati !== null) {
          stato.dati.titolo = chat.titolo;
        }
        annullaRinomina();
      }
      disegnaElenco();
    } catch (e) {
      if (e.codice === 404) {
        await chatSparita(id, e.message);
        return;
      }
      stato.avvisi.set(id, { testo: e.message, daRicontrollo: false });
    } finally {
      stato.rinomina = false;
    }
    disegnaChat();
  }

  async function elimina() {
    const id = stato.aperta;
    if (!documento.defaultView.confirm(`Eliminare la conversazione «${titoloAperto()}» e tutti i suoi messaggi?`)) {
      return;
    }
    stato.eliminazioni.add(id);
    aggiornaComandi();
    let errore = null;
    try {
      await api.eliminaChat(id);
    } catch (e) {
      errore = e.codice === 404 ? null : e; // già eliminata da un'altra scheda: va bene lo stesso
    }
    stato.eliminazioni.delete(id);
    if (errore !== null) {
      stato.avvisi.set(id, { testo: errore.message, daRicontrollo: false });
      disegnaChat();
      return;
    }
    const eraAperta = stato.aperta === id;
    dimentica(id);
    if (eraAperta) {
      $("nuova").focus(); // il pulsante premuto non c'è più
    }
    stato.elenco = stato.elenco?.filter((v) => v.id !== id) ?? null;
    await caricaElenco();
    if (eraAperta && stato.aperta === null && stato.elenco?.length) {
      await apri(stato.elenco[0].id);
    }
  }

  // ---------------- Avvio ----------------

  async function inizia() {
    await caricaElenco();
    if (stato.aperta === null && stato.elenco?.length) {
      await apri(stato.elenco[0].id);
    }
  }

  const alClic = (id, azione) => $(id).addEventListener("click", azione);
  const allInvio = (id, azione) => $(id).addEventListener("submit", (evento) => {
    evento.preventDefault();
    azione();
  });

  alClic("nuova", nuova);
  alClic("riprova", inizia);
  alClic("elenco", (evento) => {
    const scelta = evento.target.closest("button")?.dataset.id;
    const voce = stato.elenco?.find((v) => String(v.id) === scelta);
    if (voce) {
      apri(voce.id);
    }
  });
  alClic("rinomina", apriRinomina);
  alClic("annulla-titolo", annullaRinomina);
  alClic("elimina", elimina);
  alClic("chiudi-avviso", () => {
    stato.avvisi.delete(stato.aperta);
    disegnaChat();
    $("domanda").focus();
  });
  allInvio("modulo", invia);
  allInvio("modulo-titolo", salvaTitolo);
  $("domanda").addEventListener("input", aggiornaComandi);
  $("domanda").addEventListener("keydown", (evento) => {
    // keyCode 229: alcuni browser segnalano così l'Invio che conferma una composizione (IME).
    if (evento.key === "Enter" && !evento.shiftKey && !evento.isComposing && evento.keyCode !== 229) {
      evento.preventDefault();
      invia();
    }
  });
  $("campo-titolo").addEventListener("keydown", (evento) => {
    if (evento.key === "Escape") {
      annullaRinomina();
    }
  });

  await inizia();
}

// Nel browser la pagina parte da sola; nei test (Node) document non esiste e la avviano loro.
if (typeof document !== "undefined") {
  avvia({
    documento: document,
    api: apiVera,
    rendi: (testo) => rendiMarkdown(testo, { marked, purificatore }),
    adesso: () => new Date(),
    programma: (azione, ms) => {
      const timer = setTimeout(azione, ms);
      return () => clearTimeout(timer);
    },
  });
}
