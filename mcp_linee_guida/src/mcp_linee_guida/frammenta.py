"""Divisione in frammenti (chunking) secondo la specifica §3.3.

Regole, in breve:
1. l'unità è il blocco estratto (paragrafo, voce di elenco, tabella);
2. si raggruppano blocchi consecutivi della stessa sezione fino a `dimensione` token: un frammento
   non attraversa mai un titolo, così la citazione (sezione e pagina) è sempre esatta;
3. un blocco più lungo di `massimo` si divide tra una frase e l'altra;
4. sovrapposizione: il frammento successivo della stessa sezione ripete l'ultimo blocco del precedente
   se è breve (fino al 15% di `dimensione`), altrimenti le sue ultime frasi entro quel limite;
5. le voci di un elenco restano insieme fino a `massimo`, e la frase che introduce l'elenco resta con le prime voci;
6. ogni tabella è un frammento a sé con la didascalia; se supera `massimo` si divide per righe ripetendo l'intestazione
   (una singola riga non si divide: con celle lunghissime il pezzo può superare `massimo`, senza troncamenti
   perché il modello accetta 8192 token);
7. un frammento sotto `MINIMO` token si unisce al precedente della stessa sezione;
8. la lunghezza si misura con `conta_token`, iniettato (nel sistema: tokenizer di EmbeddingGemma).

Controllo a mano, con i PDF scaricati:

    uv run python -m mcp_linee_guida.frammenta --statistiche
"""

import argparse
import random
import re
import statistics
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field

from mcp_linee_guida.configurazione import Corpus
from mcp_linee_guida.direttive import DIRETTIVE
from mcp_linee_guida.embedding import testo_documento
from mcp_linee_guida.estrai import Blocco

ContaToken = Callable[[str], int]

MINIMO = 30  # token: sotto questa lunghezza un frammento si unisce al precedente
SOVRAPPOSIZIONE = 0.15  # frazione di `dimensione`
RAPPORTO_MASSIMO = 1.25  # massimo predefinito: 250 → ~320, 400 → 500 (specifica §3.3)

_FINE_FRASE = re.compile(r"(?<=[.!?…])\s+(?=[\"“(«A-ZÀ-ÖØ-Þ0-9])")


@dataclass(frozen=True)
class Frammento:
    id: str  # stabile: <documento>-p<pagina:04d>-<progressivo:02d>
    testo: str  # restituito e citato
    testo_embedding: str  # "title: ... | text: ..." (prefisso documento di EmbeddingGemma)
    documento: str  # nome del contratto
    direttiva: str | None
    titolo_direttiva: str | None
    sezione: str
    percorso_sezione: tuple[str, ...]
    pagina: int
    pagina_fine: int
    url: str | None
    tipo: str  # "testo", "elenco" o "tabella"
    ordine: int  # posizione nel documento

    def payload(self) -> dict:
        """Campi salvati in Qdrant (specifica §3.4): tutti tranne il testo per l'embedding."""
        return {
            "id": self.id,
            "testo": self.testo,
            "documento": self.documento,
            "direttiva": self.direttiva,
            "titolo_direttiva": self.titolo_direttiva,
            "sezione": self.sezione,
            "percorso_sezione": list(self.percorso_sezione),
            "pagina": self.pagina,
            "pagina_fine": self.pagina_fine,
            "url": self.url,
            "tipo": self.tipo,
            "ordine": self.ordine,
        }


@dataclass(frozen=True)
class _Unita:
    """Un blocco, o un pezzo di blocco troppo lungo."""

    testo: str
    tipo: str  # tipo del blocco: paragrafo, voce_elenco, tabella
    pagina: int
    pagina_pdf: int


@dataclass
class _Gruppo:
    unita: list[_Unita] = field(default_factory=list)
    sovrapposte: int = 0  # quante unità iniziali ripetono la fine del frammento precedente


def frasi(testo: str) -> list[str]:
    return [f for f in _FINE_FRASE.split(testo.strip()) if f]


def _componi(unita: Sequence[_Unita]) -> str:
    parti: list[str] = []
    for i, u in enumerate(unita):
        testo = f"- {u.testo}" if u.tipo == "voce_elenco" else u.testo
        if i and not (u.tipo == "voce_elenco" and unita[i - 1].tipo == "voce_elenco"):
            parti.append("\n\n")
        elif i:
            parti.append("\n")
        parti.append(testo)
    return "".join(parti)


def _dividi_testo(testo: str, conta: ContaToken, limite: int) -> list[str]:
    """Pezzi entro `limite` token, tagliati tra una frase e l'altra (tra le parole se una frase non ci sta)."""
    pezzi: list[str] = []
    corrente = ""
    for frase in frasi(testo):
        if conta(frase) > limite:
            if corrente:
                pezzi.append(corrente)
                corrente = ""
            parole = frase.split()
            blocco: list[str] = []
            for parola in parole:
                if blocco and conta(" ".join(blocco + [parola])) > limite:
                    pezzi.append(" ".join(blocco))
                    blocco = []
                blocco.append(parola)
            corrente = " ".join(blocco)
            continue
        candidato = f"{corrente} {frase}".strip()
        if corrente and conta(candidato) > limite:
            pezzi.append(corrente)
            corrente = frase
        else:
            corrente = candidato
    if corrente:
        pezzi.append(corrente)
    return pezzi


def _dividi_tabella(testo: str, conta: ContaToken, massimo: int) -> list[str]:
    """Tabella oltre il massimo: pezzi di righe, ognuno con didascalia e intestazione."""
    if conta(testo) <= massimo:
        return [testo]
    righe = testo.split("\n")
    inizio = next((i for i, r in enumerate(righe) if r.startswith("|")), 0)
    testa = righe[: inizio + 2]  # didascalia, riga vuota, intestazione e separatore
    pezzi, corrente = [], []
    for riga in righe[inizio + 2 :]:
        if corrente and conta("\n".join(testa + corrente + [riga])) > massimo:
            pezzi.append("\n".join(testa + corrente))
            corrente = []
        corrente.append(riga)
    if corrente:
        pezzi.append("\n".join(testa + corrente))
    return pezzi


def _unita(blocchi: Sequence[Blocco], conta: ContaToken, dimensione: int, massimo: int) -> list[_Unita]:
    unita = []
    for b in blocchi:
        if b.tipo == "tabella":
            pezzi = _dividi_tabella(b.testo, conta, massimo)
        elif conta(b.testo) > massimo:
            pezzi = _dividi_testo(b.testo, conta, dimensione)
        else:
            pezzi = [b.testo]
        unita += [_Unita(p, b.tipo, b.pagina, b.pagina_pdf) for p in pezzi]
    return unita


def _sovrapposizione(precedente: _Gruppo, conta: ContaToken, dimensione: int) -> list[_Unita]:
    limite = SOVRAPPOSIZIONE * dimensione
    ultima = precedente.unita[-1]
    if conta(ultima.testo) <= limite:
        return [ultima]
    coda: list[str] = []
    for frase in reversed(frasi(ultima.testo)):
        if conta(" ".join([frase] + coda)) > limite:
            break
        coda.insert(0, frase)
    return [_Unita(" ".join(coda), "paragrafo", ultima.pagina, ultima.pagina_pdf)] if coda else []


def _raggruppa_sezione(unita: list[_Unita], conta: ContaToken, dimensione: int, massimo: int) -> list[_Gruppo]:
    gruppi: list[_Gruppo] = []
    corrente = _Gruppo()

    def chiudi(prossima: _Unita | None) -> _Gruppo:
        """Chiude il gruppo corrente e restituisce quello nuovo, con la sovrapposizione o l'introduzione dell'elenco."""
        nonlocal corrente
        nuovo = _Gruppo()
        nuove = len(corrente.unita) - corrente.sovrapposte
        if (
            prossima is not None
            and prossima.tipo == "voce_elenco"
            and nuove > 1
            and corrente.unita[-1].tipo == "paragrafo"
            and conta(_componi([corrente.unita[-1], prossima])) <= massimo
        ):
            # la frase che introduce l'elenco passa al frammento successivo, con le prime voci
            nuovo.unita.append(corrente.unita.pop())
        if corrente.unita and len(corrente.unita) > corrente.sovrapposte:
            gruppi.append(corrente)
            if not nuovo.unita and prossima is not None and prossima.tipo != "tabella":
                nuovo.unita = _sovrapposizione(corrente, conta, dimensione)
                nuovo.sovrapposte = len(nuovo.unita)
        return nuovo

    for i, u in enumerate(unita):
        if u.tipo == "tabella":
            corrente = chiudi(None)
            gruppi.append(_Gruppo([u]))
            corrente = _Gruppo()
            continue
        if corrente.unita:
            inizio_elenco = u.tipo == "voce_elenco" and corrente.unita[-1].tipo != "voce_elenco"
            if inizio_elenco:
                # Guarda l'elenco intero: se con il frammento corrente supera il massimo ma da solo (con
                # la frase introduttiva) ci sta, si comincia un frammento nuovo invece di spezzarlo.
                fine = i
                while fine < len(unita) and unita[fine].tipo == "voce_elenco":
                    fine += 1
                elenco = unita[i:fine]
                introduzione = corrente.unita[-1:] if corrente.unita[-1].tipo == "paragrafo" else []
                if (
                    conta(_componi(corrente.unita + elenco)) > massimo
                    and conta(_componi(introduzione + elenco)) <= massimo
                    and len(corrente.unita) - corrente.sovrapposte > len(introduzione)
                ):
                    corrente = chiudi(u)
                    corrente.unita.append(u)
                    continue
            nell_elenco = u.tipo == "voce_elenco" and any(x.tipo == "voce_elenco" for x in corrente.unita)
            limite = massimo if nell_elenco else dimensione
            if conta(_componi(corrente.unita + [u])) > limite:
                corrente = chiudi(u)
                if corrente.sovrapposte and conta(_componi(corrente.unita + [u])) > massimo:
                    corrente = _Gruppo()  # la sovrapposizione non deve far superare il massimo
        corrente.unita.append(u)
    chiudi(None)

    # frammenti troppo corti: uniti al precedente della stessa sezione, se resta entro il massimo
    uniti: list[_Gruppo] = []
    for g in gruppi:
        if (
            uniti
            and g.unita[0].tipo != "tabella"
            and uniti[-1].unita[0].tipo != "tabella"
            and conta(_componi(g.unita[g.sovrapposte :])) < MINIMO
            and conta(_componi(uniti[-1].unita + g.unita[g.sovrapposte :])) <= massimo
        ):
            uniti[-1].unita += g.unita[g.sovrapposte :]
            continue
        uniti.append(g)
    return uniti


def frammenta(
    blocchi: Sequence[Blocco],
    corpus: Corpus,
    conta_token: ContaToken,
    dimensione: int,
    massimo: int | None = None,
) -> list[Frammento]:
    massimo = massimo or round(dimensione * RAPPORTO_MASSIMO)
    frammenti: list[Frammento] = []
    progressivi: dict[tuple[str, int], int] = {}
    ordine: dict[str, int] = {}

    # sequenze consecutive di blocchi della stessa sezione
    sezioni: list[list[Blocco]] = []
    for b in blocchi:
        chiave = (b.documento, b.direttiva, b.percorso_sezione, b.sezione)
        if sezioni and (sezioni[-1][0].documento, sezioni[-1][0].direttiva, sezioni[-1][0].percorso_sezione, sezioni[-1][0].sezione) == chiave:
            sezioni[-1].append(b)
        else:
            sezioni.append([b])

    for sezione in sezioni:
        primo = sezione[0]
        documento = corpus.documento(primo.documento)
        titolo_direttiva = DIRETTIVE[primo.direttiva].titolo if primo.direttiva else None
        titolo = " › ".join([titolo_direttiva or documento.nome, *primo.percorso_sezione])
        unita = _unita(sezione, conta_token, dimensione, massimo)
        for gruppo in _raggruppa_sezione(unita, conta_token, dimensione, massimo):
            testo = _componi(gruppo.unita)
            pagina = gruppo.unita[0].pagina
            n = progressivi[(documento.id, pagina)] = progressivi.get((documento.id, pagina), 0) + 1
            ordine[documento.id] = ordine.get(documento.id, -1) + 1
            tipi = {u.tipo for u in gruppo.unita}
            frammenti.append(Frammento(
                id=f"{documento.id}-p{pagina:04d}-{n:02d}",
                testo=testo,
                testo_embedding=testo_documento(titolo, testo),
                documento=documento.nome,
                direttiva=primo.direttiva,
                titolo_direttiva=titolo_direttiva,
                sezione=primo.sezione,
                percorso_sezione=primo.percorso_sezione,
                pagina=pagina,
                pagina_fine=gruppo.unita[-1].pagina,
                url=f"{documento.indirizzi[0]}#page={gruppo.unita[0].pagina_pdf}" if documento.indirizzi else None,
                tipo="tabella" if "tabella" in tipi else "elenco" if "voce_elenco" in tipi else "testo",
                ordine=ordine[documento.id],
            ))
    return frammenti


def conta_parole(testo: str) -> int:
    """Contatore approssimato (parole), per i test e per il controllo a mano senza il tokenizer."""
    return len(testo.split())


def main() -> None:
    from mcp_linee_guida.configurazione import Impostazioni, carica_corpus
    from mcp_linee_guida.estrai import estrai

    parser = argparse.ArgumentParser(description="Statistiche dei frammenti sul corpus vero.")
    parser.add_argument("--statistiche", action="store_true", required=True)
    parser.add_argument("--dimensione", type=int, default=None, help="token (predefinito: DIMENSIONE_FRAMMENTO)")
    argomenti = parser.parse_args()
    impostazioni = Impostazioni.da_ambiente()
    dimensione = argomenti.dimensione or impostazioni.dimensione_frammento
    corpus = carica_corpus()
    # Senza il tokenizer di EmbeddingGemma (fase 3) si contano le parole: in italiano un token
    # vale circa 0,75 parole, quindi la dimensione in parole è ridotta di conseguenza.
    def conta(testo: str) -> int:
        return round(conta_parole(testo) / 0.75)

    frammenti = frammenta(estrai(corpus, impostazioni.cartella_pdf), corpus, conta, dimensione)
    lunghezze = [conta(f.testo) for f in frammenti]
    print(f"Frammenti: {len(frammenti)} (dimensione {dimensione} token stimati)")
    for doc in corpus.documenti:
        print(f"  {doc.id}: {sum(1 for f in frammenti if f.documento == doc.nome)}")
    print(f"Lunghezza: media {statistics.mean(lunghezze):.0f}, mediana {statistics.median(lunghezze):.0f}, "
          f"min {min(lunghezze)}, max {max(lunghezze)}")
    quantili = statistics.quantiles(lunghezze, n=10)
    print("Decili:", [round(q) for q in quantili])
    print("Per tipo:", {t: sum(1 for f in frammenti if f.tipo == t) for t in ("testo", "elenco", "tabella")})
    for f in random.Random(0).sample(frammenti, 5):
        print(f"\n--- {f.id} | {f.direttiva} | {' › '.join(f.percorso_sezione) or f.sezione} | p. {f.pagina}-{f.pagina_fine}")
        print(f.testo[:600])


if __name__ == "__main__":
    main()
