# 0008. Una approvazione per PR, unisce chi approva

- **Stato:** accettata (2026-11-30, PR della 0008)
- **Data:** 2026-11-30
- **Proponente:** Michele Molent
- **Componenti coinvolti:** tutti

## Contesto

La [0001](0001-registro-decisioni-e-approvazione.md) (punto 2) chiede l'approvazione di tutti e tre per le decisioni, e la [0006](0006-flusso-git-con-branch-chore.md) e la [0007](0007-procedura-di-lavoro-e-blocchi.md) estendono la regola alle PR che toccano formati di scambio o cartelle altrui. In pratica le modifiche condivise riguardano quasi sempre due persone alla volta (chi espone un'interfaccia e chi la usa) e si concordano prima della PR, sui canali del gruppo. Aspettare tre approvazioni su GitHub rallenta senza aggiungere controllo; nessuna decisione diceva poi chi unisce la PR.

## Alternative considerate

- **Tre approvazioni per le PR condivise (regola attuale).** Tutti vedono tutto, ma ogni PR condivisa aspetta il membro meno disponibile, anche quando non lo riguarda.
- **Una approvazione per ogni PR, accordi presi prima fuori da GitHub.** Coincide con la protezione già attiva su GitHub; il confronto avviene tra le persone coinvolte. Resta traccia dell'accordo solo nella PR e nella decisione, non della discussione.

## Decisione

1. Ogni PR verso `dev` entra con **una approvazione** di un membro diverso dall'autore, qualunque cosa tocchi.
2. Le modifiche che riguardano più persone (decisioni, formati di scambio, interfacce tra componenti) si concordano prima tra le persone coinvolte, sui canali del gruppo. Quando possibile approva la PR l'altra persona coinvolta.
3. **Unisce chi approva**, da GitHub, con squash merge.
4. Sostituisce il punto 2 della 0001 (nella parte sulle tre approvazioni) e la regola delle tre approvazioni in 0006 e 0007. Il resto di quelle decisioni resta valido.

## Conseguenze

- La regola coincide con quella che GitHub impone già: non serve più un controllo a mano prima del merge.
- Una decisione già concordata può entrare direttamente come `accettata`.
- Guida pratica aggiornata in [`docs/guida-pull-request.md`](../guida-pull-request.md).
