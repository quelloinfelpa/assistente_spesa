#!/bin/bash
# Uso: esegui_giu.sh <servizio> <nome_caso> "<domanda>"
O=C:/Users/Ciccio/AppData/Local/Temp/claude/s/264797055247/scratchpad/prove_12_12
R=C:/Users/Ciccio/AppData/Local/Temp/claude/s/494083889424/scratchpad/prova_web/repo
DC="docker compose -p prova_web --project-directory $R -f $R/docker-compose.yml"
SERV=$1; NOME=$2; DOMANDA=$3
salute() { docker exec prova_web-agente-1 python -c "import urllib.request;print(urllib.request.urlopen('http://127.0.0.1:8000/salute').read().decode())"; }
echo "=== $NOME, inizio $(date), clone $(git -C $R log -1 --format=%h)" >> $O/casi.log
echo "stop $SERV $(date)" >> $O/casi.log; $DC stop $SERV >> $O/casi.log 2>&1
for i in $(seq 1 30); do S=$(salute); echo "$S" | grep -q "\"$SERV\":false" && break; sleep 2; done
echo "salute prima del caso: $S" >> $O/casi.log
python -X utf8 $O/caso.py $NOME "$O/$NOME.json" "$DOMANDA" >> $O/casi.log 2>&1
echo "start $SERV $(date)" >> $O/casi.log; $DC start $SERV >> $O/casi.log 2>&1
until [ "$(docker inspect -f '{{.State.Health.Status}}' prova_web-$SERV-1)" = healthy ]; do sleep 2; done
echo "$SERV healthy $(date)" >> $O/casi.log
echo "salute dopo: $(salute)" >> $O/casi.log
echo "FINE $NOME $(date)" >> $O/casi.log
