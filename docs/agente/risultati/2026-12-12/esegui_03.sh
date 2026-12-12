#!/bin/bash
O=C:/Users/Ciccio/AppData/Local/Temp/claude/s/264797055247/scratchpad/prove_12_12
R=C:/Users/Ciccio/AppData/Local/Temp/claude/s/494083889424/scratchpad/prova_web/repo
echo "=== 03_combinato, inizio $(date), clone $(git -C $R log -1 --format=%h)" >> $O/casi.log
python -X utf8 $O/caso.py 03_combinato "$O/03_combinato.json" \
  "Sono allergico alla frutta a guscio: i Baiocchi vanno bene? E quanti zuccheri al giorno consigliano le linee guida?" >> $O/casi.log 2>&1
echo "FINE rc=$? $(date)" >> $O/casi.log
