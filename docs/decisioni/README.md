# Registro delle decisioni

Qui finiscono le decisioni che riguardano più di un componente o che vanno spiegate alla presentazione: struttura, confini tra componenti, formati di scambio, scelte tecniche non ovvie. Il processo è descritto in [0001](0001-registro-decisioni-e-approvazione.md).

## Indice

| N. | Decisione | Stato |
|---|---|---|
| 0001 | [Registro delle decisioni e approvazione tramite Pull Request](0001-registro-decisioni-e-approvazione.md) | accettata |
| 0002 | [Struttura del repository e responsabilità](0002-struttura-repository-e-responsabilita.md) | accettata |
| 0003 | [Due server MCP separati](0003-server-mcp-separati.md) | accettata |
| 0004 | [Dati versionati e indicizzazione automatica](0004-dati-versionati-e-indicizzazione-automatica.md) | accettata, in parte sostituita da 0013 |
| 0005 | [Flusso Git e Conventional Commits](0005-flusso-git-e-conventional-commits.md) | sostituita da 0006 |
| 0006 | [Flusso Git e Conventional Commits (con branch `chore/`)](0006-flusso-git-con-branch-chore.md) | accettata |
| 0007 | [Procedura di lavoro e blocchi automatici](0007-procedura-di-lavoro-e-blocchi.md) | accettata |
| 0008 | [Autonomia nella propria cartella, approvazione dei coinvolti](0008-autonomia-e-approvazione-dei-coinvolti.md) | accettata |
| 0009 | [Formato degli strumenti di `mcp_prodotti`](0009-formato-strumenti-prodotti.md) | accettata |
| 0010 | [Stack tecnico di `agente` e `mcp_prodotti`](0010-stack-agente-e-mcp-prodotti.md) | accettata, in parte sostituita da 0014 |
| 0011 | [Formato dei messaggi tra interfaccia e agente](0011-formato-messaggi-interfaccia-agente.md) | accettata |
| 0012 | [Formato di `cerca_linee_guida`](0012-formato-ricerca-linee-guida.md) | accettata |
| 0013 | [Corpus scaricato durante il build e indice persistente](0013-corpus-scaricato-e-indice-persistente.md) | accettata |
| 0014 | [Client MCP dell'agente con l'SDK `mcp` 2.x](0014-client-mcp-agente-sdk-mcp.md) | accettata |
| 0015 | [Passi dell'agente mostrati durante l'elaborazione](0015-avanzamento-agente-a-passi.md) | accettata |

## Modello

Copiare in un nuovo file `NNNN-titolo-breve.md` (numero successivo all'ultimo).

```markdown
# NNNN. Titolo

- **Stato:** proposta | accettata | sostituita da NNNN
- **Data:** AAAA-MM-GG
- **Proponente:** nome
- **Componenti coinvolti:** web | agente | mcp_prodotti | mcp_linee_guida | tutti

## Contesto
Quale problema o vincolo rende necessaria la decisione (con riferimento a consegna.md se pertinente).

## Alternative considerate
Le opzioni valutate, ciascuna con vantaggi e svantaggi.

## Decisione
Cosa si fa.

## Conseguenze
Cosa cambia per ciascun componente, cosa diventa più facile o più difficile, limiti noti.
```
