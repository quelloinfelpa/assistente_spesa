import json,sys
d=json.load(open(sys.argv[1],encoding="utf-8"))
for t in d["turni"]:
    print("=====",t["domanda"],"HTTP",t["http"],t["durata_s"],"s, chiamate",t["chiamate_modello_log"])
    print("AVVISI",t["avvisi_log_agente"])
    r=t["risposta_api"]
    if not isinstance(r,dict) or "risposta" not in r:
        print("CORPO",json.dumps(r,ensure_ascii=False)[:2000]); continue
    rr=r["risposta"]
    print("TESTO:",rr.get("testo"))
    print("limite_raggiunto",rr.get("limite_raggiunto"),"| chiavi",list(rr.keys()))
    for f in rr.get("fonti",[]): print("FONTE",f["numero"],f["documento"],"|",f["sezione"],"| p.",f["pagina"])
    for s in rr.get("strumenti",[]):
        print("STRUMENTO",json.dumps({k:v for k,v in s.items() if k!="risultato"},ensure_ascii=False)[:600])
print("RILETTURA",d["rilettura"]["http"])
