# Modello dell'agente: `google/gemma-4-e4b` su CPU

- **Stato:** accettata (2026-12-05)
- **Data:** 2026-12-05
- **Proponente:** Emanuele Oi
- **Componenti coinvolti:** agente (decisione interna: il modello si sceglie con la variabile `MODELLO` e non cambia i contratti)

## Contesto

Il modello gira in LM Studio sull'host, senza GPU dedicata (Intel i7-1355U, grafica integrata, 48 GB di RAM). Con `google/gemma-4-e4b` i casi di prova del 5/12 sono tutti superati o superati con riserve, ma i tempi sono lunghi: da 111 a 547 s per risposta. Il caso combinato resta a 53 s da `TEMPO_MASSIMO` (600 s), e un rimando del revisore lo farebbe scadere ([`casi-di-prova.md`](casi-di-prova.md)). Da qui l'idea di provare un modello più veloce a parità di CPU.

Fatti verificati il 5/12 (`lms ls` e memoria del sistema operativo):

- `google/gemma-4-e4b`: Q4_K_M, 7,5 miliardi di parametri, 6,33 GB.
- `qwen/qwen4-35b-a3b`: Q4_K_M, 35 miliardi di parametri (MoE, circa 3 miliardi attivi per token), **36,98 GB**.
- Memoria libera con Gemma caricato e Compose spento: **17,6 GB su 47,7**. Scaricando Gemma si arriva a circa 23 GB; con Compose acceso servono altri 3-4 GB (`mcp_linee_guida` da solo ne usa circa 2).

## Alternative considerate

- **`qwen/qwen4-35b-a3b` (MoE).** Pro: a ogni token lavorano solo circa 3 miliardi di parametri, quindi ogni chiamata dovrebbe essere più veloce di un modello denso equivalente. Contro: senza GPU tutti i 37 GB devono stare in RAM, ma con il sistema acceso ne restano circa 20. LM Studio dovrebbe leggere i pesi dal disco di continuo, con tempi peggiori e un PC poco reattivo, oppure non riuscirebbe a caricarlo. Scartato senza eseguire i casi.
- **`qwen/qwen3.8-27b` (denso, Q8_0).** Già scartato in precedenza perché troppo lento su questa CPU.
- **`google/gemma-4-e2b`** (più piccolo, già in LM Studio). Probabilmente più veloce, ma forse meno preciso su citazioni e regole del prompt. Non provato.
- **`google/gemma-4-e4b`** (scelta). Sta in memoria insieme a Compose, e su questo modello sono stati scritti e corretti prompt e casi di prova.

## Decisione

Si resta con `google/gemma-4-e4b` (scelta di Emanuele, 5/12). È il valore di `MODELLO` in `.env.example`, e la prova di Qwen non si fa per la memoria.

## Conseguenze

- I tempi restano un limite noto: con un rimando del revisore il combinato può arrivare al 504 `tempo_scaduto`. Il timeout dell'interfaccia deve essere di almeno 660 s ([`messaggi.md`](../contratti/messaggi.md), "Tempi").
- Il modello si cambia senza toccare il codice: basta indicare in `MODELLO` un altro modello caricato in LM Studio. Su una macchina con GPU o con più memoria, un modello più grande o un MoE si può provare rieseguendo i casi di [`casi-di-prova.md`](casi-di-prova.md).
