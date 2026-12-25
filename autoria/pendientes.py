"""Muestra las frases que retienen un video, con lo pedido y lo oído."""
import glob, json
for f in sorted(glob.glob("producciones/m*/*/informe_rendimiento.json")):
    r = json.load(open(f)); c, v = f.split("/")[1:3]
    mal = [(k, x["error_palabras"], x["avisos"], x["texto_sintetizado"], x.get("oido")) for k, x in r["voz"].items() if x.get("error_palabras", 0) > 0 or x["avisos"]]
    print(c, v, round(r["duracion_video"] / 60, 1), "min,", round(r["segundos_totales"] / 60), "min de máquina,", len(mal), "frases por mirar")
    for m in mal: print("   ", *m, sep=" | ")
