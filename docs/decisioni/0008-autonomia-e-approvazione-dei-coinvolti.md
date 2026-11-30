# 0008. Autonomia nella propria cartella, approvazione dei coinvolti

- **Stato:** accettata (2026-11-30, PR #7)
- **Data:** 2026-11-30
- **Proponente:** Michele Molent
- **Componenti coinvolti:** tutti

## Contesto

La [0001](0001-registro-decisioni-e-approvazione.md) (punto 2) chiede l'approvazione di tutti e tre per le decisioni, e la [0006](0006-flusso-git-con-branch-chore.md) e la [0007](0007-procedura-di-lavoro-e-blocchi.md) estendono la regola alle PR che toccano formati di scambio o cartelle altrui. Su GitHub, intanto, `dev` chiede un'approvazione per ogni PR, anche per quelle che toccano solo la cartella di chi le apre.

Il risultato è che tutti aspettano tutti. Chi lavora nella propria cartella deve trovare qualcuno che approvi lavoro che non lo riguarda. Chi cambia un'interfaccia condivisa con una persona sola aspetta anche la terza. Mancavano poi una regola su chi unisce e un posto dove chiedere lavoro agli altri.

## Alternative considerate

- **Tre approvazioni per le PR condivise, una per le altre (regola attuale).** Tutti vedono tutto, ma ogni PR aspetta qualcuno, spesso il membro meno coinvolto.
- **Una approvazione per ogni PR, da chiunque.** Semplice e già imposta da GitHub, ma non garantisce che approvi chi è davvero coinvolto e continua a bloccare il lavoro nella propria cartella.
- **Nessuna approvazione nella propria cartella, approvazione obbligatoria di chi è coinvolto sui file condivisi, tramite `CODEOWNERS`.** GitHub chiede in automatico la revisione alle persone giuste e blocca il merge solo dove serve. Le cartelle dei singoli non si possono proteggere allo stesso modo (vedi Conseguenze).

## Decisione

1. **Cartella propria.** Una PR che tocca solo file senza proprietari in [`.github/CODEOWNERS`](../../.github/CODEOWNERS) (in pratica la propria cartella e il proprio `docs/<componente>/`) non richiede approvazioni: l'autore la unisce quando è pronta. La PR resta obbligatoria, perché `dev` è protetto e la storia deve restare lineare.
2. **File condivisi.** Formati di scambio (`docs/contratti/`), decisioni, README, Docker Compose, `.env.example`, istruzioni comuni (`CLAUDE.md`, `.claude/`) e documenti di gruppo hanno proprietari in `CODEOWNERS`. Una PR che li tocca richiede l'approvazione di un proprietario diverso dall'autore. GitHub la chiede in automatico.
3. **Contratti.** Ogni formato di scambio sta in un file di `docs/contratti/` e ha per proprietari solo le persone coinvolte: chi lo espone e chi lo usa. Il README li richiama. Il contenuto si concorda prima tra loro; la PR registra l'accordo.
4. **Cartelle altrui.** Non si modificano. Se serve un cambiamento nella cartella di un altro, gli si apre una Issue su GitHub assegnata a lui, con cosa serve e perché. Se lo si fa comunque, con il suo accordo, la PR lo mette come revisore e si aspetta la sua approvazione.
5. **Chi unisce.** L'autore, da GitHub, con squash merge, appena GitHub lo consente. Claude Code non approva e non unisce.
6. **Richieste e compiti.** Il lavoro da chiedere agli altri passa dalle Issue di GitHub, con assegnatario: resta traccia di chi deve fare cosa senza mescolarlo alle PR.
7. Sostituisce il punto 2 della 0001 (nella parte sulle approvazioni) e le regole sulle approvazioni in 0006 e 0007. Il resto di quelle decisioni resta valido.

## Conseguenze

- Su GitHub, protezione di `dev`: "Require a pull request before merging" con **0 approvazioni** richieste e **"Require review from Code Owners"** attivo; restano storia lineare, conversazioni risolte, annullamento delle approvazioni a ogni nuova modifica, niente force push né cancellazione. `main` resta com'è.
- Le cartelle dei singoli non sono in `CODEOWNERS`: se lo fossero, il responsabile come unico proprietario probabilmente non potrebbe unire le proprie PR, perché GitHub non conta l'approvazione dell'autore. La loro protezione resta affidata all'accordo nel gruppo e alle istruzioni di `CLAUDE.md`.
- File condivisi da tutti e tre (README, Compose, decisioni) hanno tre proprietari: basta l'approvazione di uno degli altri due. Chi modifica una parte che riguarda una persona precisa la mette come revisore.
- Una decisione già concordata tra i coinvolti può entrare direttamente come `accettata`.
- La consegna chiede i formati "nel README": il README ne riporta l'elenco con i collegamenti ai file di `docs/contratti/`.
- Guida pratica in [`docs/guida-pull-request.md`](../guida-pull-request.md).
