// Le chiamate al back-end, una funzione per ogni operazione del contratto (il documento OpenAPI
// salvato in frontend/contratto/openapi-backend.json; un test controlla che coincidano).
// Le chiamate vanno a /api/...: le riceve il server del front-end, che le inoltra al back-end.

import { testoErrore } from "./logica.js";

export const OPERAZIONI = {
  elencaChat: ["GET", "/chat"],
  creaChat: ["POST", "/chat"],
  leggiChat: ["GET", "/chat/{chat_id}"],
  rinominaChat: ["PATCH", "/chat/{chat_id}"],
  eliminaChat: ["DELETE", "/chat/{chat_id}"],
  inviaMessaggio: ["POST", "/chat/{chat_id}/messaggi"],
  leggiAvanzamento: ["GET", "/chat/{chat_id}/avanzamento"],
};

// Errore di una chiamata: message è già il testo da mostrare; codice è null se la risposta non
// è arrivata (front-end spento o rete assente).
export class ErroreApi extends Error {
  constructor(messaggio, codice) {
    super(messaggio);
    this.name = "ErroreApi";
    this.codice = codice;
  }
}

async function chiama(operazione, chatId, corpo) {
  const [metodo, schema] = OPERAZIONI[operazione];
  const percorso = schema.replace("{chat_id}", encodeURIComponent(String(chatId)));
  const opzioni = { method: metodo, headers: {} };
  if (corpo !== undefined) {
    opzioni.headers["Content-Type"] = "application/json";
    opzioni.body = JSON.stringify(corpo);
  }

  let risposta;
  let testo;
  try {
    risposta = await fetch("/api" + percorso, opzioni);
    testo = await risposta.text();
  } catch {
    throw new ErroreApi(testoErrore(null, null), null);
  }
  if (risposta.status === 204) {
    return null;
  }
  let dati = null;
  try {
    dati = JSON.parse(testo);
  } catch {
    // Risposta non JSON, per esempio una pagina d'errore: dati resta null.
  }
  if (!risposta.ok) {
    throw new ErroreApi(testoErrore(risposta.status, dati), risposta.status);
  }
  if (dati === null || typeof dati !== "object") {
    throw new ErroreApi("Risposta del server non leggibile.", risposta.status);
  }
  return dati;
}

export const elencaChat = () => chiama("elencaChat");
export const creaChat = () => chiama("creaChat");
export const leggiChat = (id) => chiama("leggiChat", id);
export const rinominaChat = (id, titolo) => chiama("rinominaChat", id, { titolo });
export const eliminaChat = (id) => chiama("eliminaChat", id);
export const inviaMessaggio = (id, testo) => chiama("inviaMessaggio", id, { messaggio: testo });
export const leggiAvanzamento = (id) => chiama("leggiAvanzamento", id);
