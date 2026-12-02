import json
import math
import os

# rutas a partir de la carpeta de este script (datos/), así funciona se lance desde donde se lance
CARPETA = os.path.dirname(os.path.abspath(__file__))
RUTA_CRUDO = os.path.join(CARPETA, "grafo_crudo.json")                  # datos/grafo_crudo.json
RUTA_FINAL = os.path.join(CARPETA, "..", "grafo_metrorrey.json")        # grafo_metrorrey.json en la carpeta principal

with open(RUTA_CRUDO, "r", encoding="utf-8") as f:
    datos = json.load(f)

nodos = datos["nodos"]

for arista in datos["aristas"]:
    origen = nodos[arista["origen"]]
    destino = nodos[arista["destino"]]

    # Diferencia de latitud y longitud pasada a km (aprox en Monterrey)
    dif_lat = (destino["lat"] - origen["lat"]) * 111.0
    dif_lon = (destino["lon"] - origen["lon"]) * 100.0
    distancia = math.sqrt(dif_lat**2 + dif_lon**2)
    arista["distancia"] = round(distancia, 2)

    # Tiempo estimado segun Google Maps
    if arista["tipo"] == "normal":
        if distancia < 1.1:
            arista["tiempo"] = 3
        else:
            arista["tiempo"] = 4
    else:
        # Tiempo medio de caminar y esperar en transbordo
        arista["tiempo"] = 6

with open(RUTA_FINAL, "w", encoding="utf-8") as f:
    json.dump(datos, f, indent=2, ensure_ascii=False)