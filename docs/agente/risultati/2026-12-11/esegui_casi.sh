#!/bin/bash
# Casi di prova dall'interfaccia, uno alla volta. Ogni caso salta se il suo JSON esiste già.
D=C:/Users/Ciccio/AppData/Local/Temp/claude/s/494083889424/scratchpad/prova_web
R=$D/repo
OUT=$D/risultati
mkdir -p $OUT
caso() { local nome=$1; shift; [ -f "$OUT/$nome.json" ] && { echo "salto $nome"; return; }; python -X utf8 $D/caso.py "$nome" "$OUT/$nome.json" "$@"; }
attendi_healthy() { until [ "$(docker inspect -f '{{.State.Health.Status}}' $1)" = healthy ]; do sleep 2; done; }
DC="docker compose -p prova_web --project-directory $R -f $R/docker-compose.yml"

caso 01_documenti "Quanto sale al giorno consigliano le linee guida?"
caso 02_dati "Quanti zuccheri hanno i Baiocchi?"
caso 03_combinato "Sono allergico alla frutta a guscio: i Baiocchi vanno bene? E quanti zuccheri al giorno consigliano le linee guida?"
caso 04b_privo_evidenze "Cosa dicono le linee guida sulla kombucha?"
caso 04_alghe "Cosa dicono le linee guida sul consumo di alghe marine?"
caso 06_ambiguo "La Nutella va bene?"
caso 07_fuori_ambito "Che tempo fa a Roma?"
if [ ! -f "$OUT/05_errore_strumento.json" ]; then
  echo "stop mcp_prodotti $(date)"; $DC stop mcp_prodotti
  caso 05_errore_strumento "Quanti zuccheri hanno i Baiocchi?"
  echo "start mcp_prodotti $(date)"; $DC start mcp_prodotti
  attendi_healthy prova_web-mcp_prodotti-1; echo "mcp_prodotti healthy $(date)"
fi
caso 12_turni_allergia "Sono allergico alla frutta a guscio." "Posso mangiare le Gocciole?"
caso 13_turni_linee_guida "Quanti zuccheri aggiunti consigliano al massimo le linee guida?" "E quali alimenti li contengono di più?"
echo FINE_CASI $(date)
