# Guida alle Pull Request

Come si apre, si rivede e si unisce una PR in questo repository. Riassume le decisioni [0006](decisioni/0006-flusso-git-con-branch-chore.md), [0007](decisioni/0007-procedura-di-lavoro-e-blocchi.md) e [0008](decisioni/0008-autonomia-e-approvazione-dei-coinvolti.md): in caso di dubbio fanno fede quelle.

## Quante approvazioni servono

Dipende da cosa tocca la PR:

| La PR tocca | Approvazioni | Chi approva |
|---|---|---|
| solo la propria cartella e il proprio `docs/<componente>/` | nessuna | nessuno: unisci tu quando è pronta |
| un contratto in `docs/contratti/` | una | l'altra persona coinvolta nel contratto |
| decisioni, README, Compose, `.env.example`, `CLAUDE.md`, `.claude/`, documenti di gruppo | una | uno degli altri due (meglio quello che la modifica riguarda) |
| la cartella di un altro | una, per accordo | il responsabile di quella cartella |

GitHub sa chi deve approvare grazie a [`.github/CODEOWNERS`](../.github/CODEOWNERS): chiede la revisione in automatico e blocca il merge finché non arriva. L'unico caso che GitHub non controlla è la cartella di un altro: lì vale l'accordo nel gruppo.

Le cartelle e i responsabili sono nella tabella di [0002](decisioni/0002-struttura-repository-e-responsabilita.md).

## Chiedere qualcosa agli altri: le Issue

Se ti serve un cambiamento nella cartella di un altro (per esempio un servizio nel Compose, un campo nel formato prodotti), non lo fai tu: apri una **Issue** su GitHub assegnata a lui, con cosa serve, perché e per quando. La chiude lui con la PR che la risolve (scrivendo `Chiude #n` nella descrizione della PR).

Le modifiche ai contratti si concordano prima tra le persone coinvolte, sui canali del gruppo o in una Issue. La PR arriva quando l'accordo c'è già.

## Chi apre la PR

1. Parte da `dev` aggiornato e lavora su un branch `feature/<componente>-<descrizione>`, `fix/…`, `docs/…` o `chore/…`.
2. Apre la PR **verso `dev`** (non verso `main`). I revisori obbligatori li aggiunge GitHub; se la PR tocca qualcosa che riguarda una persona precisa, la aggiunge lui.
3. Scrive il titolo come un commit: `<tipo>(<ambito>): <descrizione>`, per esempio `feat(mcp-linee-guida): aggiunge il filtro per direttiva`. Il titolo diventa il messaggio del commit su `dev`.
4. Nella descrizione indica cosa cambia, come l'ha verificato, se tocca contratti o decisioni e quali Issue chiude.
5. Se la PR introduce una decisione già concordata, può scriverla direttamente come `accettata (data, PR #n)` e aggiornare l'indice in `docs/decisioni/README.md`.

## Chi rivede

Su GitHub, scheda **Files changed** → **Review changes**:

- **Approve** se va bene così;
- **Request changes** se qualcosa va corretto prima del merge;
- **Comment** per domande o suggerimenti che non bloccano.

Si può anche correggere direttamente sul branch della PR, avvisando l'autore nei commenti. Ogni conversazione aperta va risolta (pulsante **Resolve conversation**) prima del merge: GitHub lo impone.

Il proprio Claude Code può aiutare a rivedere (`gh pr checkout <n>` e poi chiedergli una revisione), ma l'approvazione la dà una persona.

## Chi unisce e come

- La unisce **l'autore**, da GitHub, appena GitHub lo consente (approvazioni presenti se servono, conversazioni risolte).
- Si usa **Squash and merge** (su `dev` è l'unico consentito). Controllare che il messaggio proposto sia il titolo della PR.
- Dopo il merge si può cancellare il branch (pulsante su GitHub).
- Claude Code apre, aggiorna, commenta e chiude PR e Issue, ma non approva e non unisce: l'hook glielo impedisce.

## Casi frequenti

**Ho aggiunto un commit e l'approvazione è sparita.** È voluto: ogni nuova modifica annulla le approvazioni precedenti, così nessuno approva codice che non ha visto. Chiedere di riapprovare.

**GitHub dice che il branch non è aggiornato rispetto a `dev`.** Premere **Update branch** nella PR, oppure in locale:

```bash
git switch <mio-branch>
git fetch
git rebase origin/dev
git push --force-with-lease
```

Il force push è permesso sul proprio branch, non su `main` o `dev`. Anche questo annulla le approvazioni.

**Il mio lavoro dipende da una PR non ancora unita.** Aspettare il merge, oppure aprire la propria PR dichiarando la dipendenza nella descrizione e unirla solo dopo l'altra.

**Ho sbagliato branch di destinazione.** Nella PR, **Edit** accanto al titolo permette di cambiare la base in `dev`.

## Da `dev` a `main`

Solo ai traguardi della [pianificazione](pianificazione.md) (scheletro, sistema integrato, consegna). Si apre una PR da `dev` a `main`, si verifica che `docker compose up` parta su una macchina pulita, si unisce con **Create a merge commit** (non squash) e si aggiunge un tag (`v0.1`, `v0.2`, …, `v1.0` alla consegna).
