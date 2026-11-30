# Guida alle Pull Request

Come si apre, si rivede e si unisce una PR in questo repository. Riassume le decisioni [0006](decisioni/0006-flusso-git-con-branch-chore.md), [0007](decisioni/0007-procedura-di-lavoro-e-blocchi.md) e [0008](decisioni/0008-una-approvazione-per-pr.md): in caso di dubbio fanno fede quelle.

## Quante approvazioni servono

**Una**, da un membro diverso dall'autore. Vale per ogni PR, anche per quelle che toccano decisioni, formati di scambio o la cartella di un altro.

Le modifiche che riguardano più persone (un formato di scambio, la firma di una funzione usata da un altro componente, una decisione) si concordano prima con le persone coinvolte, sui canali del gruppo. Di solito sono due alla volta: chi espone l'interfaccia e chi la usa. La PR arriva quando l'accordo c'è già, e in quel caso conviene che ad approvarla sia l'altra persona coinvolta.

Le cartelle e i responsabili sono nella tabella di [0002](decisioni/0002-struttura-repository-e-responsabilita.md).

## Chi apre la PR

1. Parte da `dev` aggiornato e lavora su un branch `feature/<componente>-<descrizione>`, `fix/…`, `docs/…` o `chore/…`.
2. Apre la PR **verso `dev`** (non verso `main`) e mette gli altri due come revisori.
3. Scrive il titolo come un commit: `<tipo>(<ambito>): <descrizione>`, per esempio `feat(mcp-linee-guida): aggiunge il filtro per direttiva`. Il titolo diventa il messaggio del commit su `dev`.
4. Nella descrizione indica cosa cambia, come l'ha verificato e se tocca formati di scambio o decisioni.
5. Se la PR introduce una decisione già concordata, può scriverla direttamente come `accettata (data, PR #n)` e aggiornare l'indice in `docs/decisioni/README.md`.

## Chi rivede

Su GitHub, scheda **Files changed** → **Review changes**:

- **Approve** se va bene così;
- **Request changes** se qualcosa va corretto prima del merge;
- **Comment** per domande o suggerimenti che non bloccano.

Si può anche correggere direttamente sul branch della PR, avvisando l'autore nei commenti. Ogni conversazione aperta va risolta (pulsante **Resolve conversation**) prima del merge: GitHub lo impone.

Il proprio Claude Code può aiutare a rivedere (`gh pr checkout <n>` e poi chiedergli una revisione), ma l'approvazione la dà una persona.

## Chi unisce e come

- La unisce **chi l'ha approvata**, subito dopo l'approvazione, se le conversazioni sono risolte. L'autore non deve fare altro.
- Si usa **Squash and merge** (su `dev` è l'unico consentito). Controllare che il messaggio proposto sia il titolo della PR.
- Dopo il merge si può cancellare il branch (pulsante su GitHub).
- Claude Code non unisce le PR: l'hook glielo impedisce.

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
