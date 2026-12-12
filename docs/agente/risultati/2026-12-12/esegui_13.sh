#!/bin/bash
O=C:/Users/Ciccio/AppData/Local/Temp/claude/s/264797055247/scratchpad/prove_12_12
echo "=== 13_turni_linee_guida, inizio $(date)" >> $O/casi.log
python -X utf8 $O/caso.py 13_turni_linee_guida "$O/13_turni_linee_guida.json" \
  "Quanti zuccheri aggiunti consigliano al massimo le linee guida?" \
  "E quali alimenti li contengono di più?" >> $O/casi.log 2>&1
echo "FINE rc=$? $(date)" >> $O/casi.log
