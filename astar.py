import json
import math
import heapq #import para tener una lista abierta que siempre nos da el nodo con la f más pequeña
import os

# buscamos el json en la misma carpeta que este archivo (astar.py),
# así funciona aunque la interfaz se ejecute desde otra carpeta
ruta_json = os.path.join(os.path.dirname(os.path.abspath(__file__)), "grafo_metrorrey.json")

#abrimos el archivo en modo lectura
with open(ruta_json, "r", encoding="utf-8") as f:
    datos = json.load(f) #convertimos el json en un diccionario con nodos y aristas

#guardamos los nodos (las estaciones) en "nodos"
nodos = datos["nodos"]

#Creamos "adyacencia", donde guardamos una lista con los vecinos para cada estación
adyacencia ={}

#Poner una lista vacía a cada estación
for id_nodo in nodos:
    adyacencia[id_nodo] = [] #cada estación una lista vacía

#Recorremos todas las aristas
for arista in datos["aristas"]:
    origen = arista["origen"] #guardamos la estación de un lado de arista
    destino = arista["destino"] #otro lado

    #Sentido 1: origen a destino (añadimos el destino a la lista de vecinos del origen)
    adyacencia[origen].append({ #append = add()
        "vecino": destino, #estación a la que podemos ir
        "tiempo": arista["tiempo"], #los minutos que tarda en ese tramo
        "distancia": arista["distancia"], #km del tramo
        "tipo": arista["tipo"] #"normal" (en tren) o "trasbordo" (cambio de línea)
    })

    #Sentido 2: destino a origen (añadimos el origen a la lista de vecinos del destino)
    adyacencia[destino].append({
        "vecino": origen,
        "tiempo": arista["tiempo"],
        "distancia": arista["distancia"],
        "tipo": arista["tipo"]
    })


#función h(n): calculamos lo que creemos que falta desde la estación actual hasta el destino
#criterio = "tiempo" si queremos la ruta más rápida, "distancia" si queremos la más corta; también acepta transbordos y accesible
def h(id_actual, id_destino, criterio="tiempo"):
    actual = nodos[id_actual]     #estación donde estamos
    destino = nodos[id_destino]   #estación de destino

    #pasamos la diferencia de latitud y longitud a km
    #(1 grado de latitud ≈ 111 km y 1 grado de longitud ≈ 100 km en Monterrey)
    dif_lat = (destino["lat"] - actual["lat"]) * 111.0
    dif_lon = (destino["lon"] - actual["lon"]) * 100.0

    #Pitágoras: la distancia en línea recta es la raíz de (a² + b²)
    dist_recta = math.sqrt(dif_lat ** 2 + dif_lon ** 2)

    #si buscamos la ruta más corta, devolvemos directamente los km
    if criterio == "distancia":
        return dist_recta
    
    #en el resto de criterios(tiempo, transbordos, accesible), pasamos los km a minutos multiplicando por 2
    #como ningún tramo va más rápido que 2.31 min/km, multiplicamos por 2 nunca nos pasamos
    else:
        return dist_recta * 2.0


# función A*: buscamos el mejor camino según el criterio desde id_origen hasta id_destino
def a_estrella(id_origen, id_destino, criterio = "tiempo"):

    #lista abierta: los nodos que hemos encontrado pero todavía no hemos expandido
    #guardamos parejas (f, nodo) para que heapq nos saque siempre la f más pequeña
    abierta = []

    #metemos el origen en la abierta; su g = 0, su f = h
    heapq.heappush(abierta, (h(id_origen, id_destino, criterio), id_origen))

    #lista cerrada: los nodos que ya hemos expandido
    cerrada = set()

    #g = el coste real que llevamos desde el origen hasta cada nodo
    g = {id_origen: 0}

    #padre: para cada nodo guardamos desde qué nodo hemos llegado
    #luego al final lo utilizamos para reconstruir el camino hacia atrás
    padre = {id_origen: None}

    #mientras queden nodos en la abierta, seguimos buscando
    while len(abierta) > 0:

        #sacamos el nodo con la f más pequeña
        f_actual, actual = heapq.heappop(abierta)

        #si ya lo habíamos expandido antes, lo saltamos
        if actual in cerrada:
            continue

        #si es el destino, hemos terminado: reconstruimos el camino
        if actual == id_destino:
            camino = []
            nodo = actual

            #vamos hacia atrás de padre en padre hasta llegar al origen
            while nodo is not None:
                camino.append(nodo) #añadimos la estación al camino
                nodo = padre[nodo] #pasamos a la estación de la que veníamos
            camino.reverse()   #le damos la vuelta para que vaya del origen al destino
            
            return camino, g[actual]

        #si no es el destino, lo metemos en la cerrada
        cerrada.add(actual)

        #miramos todos sus vecinos
        for arista in adyacencia[actual]:
            vecino = arista["vecino"]

            #si el vecino ya está en la cerrada, lo ignoramos
            if vecino in cerrada:
                continue

            #calculamos la g nueva: la g del actual + lo que cuesta ir al vecino
            g_nueva = g[actual] + coste_arista(arista,criterio)

            #si es la primera vez que vemos al vecino, o hemos encontrado un camino mejor,
            #actualizamos su g, su padre y lo metemos en la abierta con su f = g + h
            if vecino not in g or g_nueva < g[vecino]:
                g[vecino] = g_nueva #actualizamos su g
                padre[vecino] = actual #apuntamos que llegamos desde el actual
                f_nueva = g_nueva + h(vecino, id_destino, criterio) #f = g + h
                heapq.heappush(abierta, (f_nueva, vecino)) #lo metemos en la abierta

    #si se vacía la abierta y no hemos llegado, es que no hay camino
    return None, None


#función coste_arista: calculamos cuánto cuesta pasar por una arista según el criterio que elija el usuario
def coste_arista(arista, criterio):

    #Si queremos la ruta más corta, el coste son los km del tramo
    if criterio == "distancia":
        return arista["distancia"]

    #En el resto de criterios empezamos con los minutos del tramo
    coste = arista["tiempo"]

    #Si queremos pocos transbordos, castigamos cada transbordo con 15 min extra
    if criterio == "transbordos" and arista["tipo"] == "trasbordo":
        coste = coste + 15

    #Si queremos una ruta accesible, castigamos con 10 min extra cada vez que entramos en una estación subterránea o sin ascensor
    if criterio == "accesible":
        estacion = nodos[arista["vecino"]] #cogemos los datos de la estación a la que entramos
        if estacion["subterranea"] or not estacion["ascensor"]:
            coste = coste + 10

    return coste


#función ids_de_estacion: dado el nombre de una estación, buscamos todos sus IDs
#(las estaciones de transbordo tienen 2 IDs, uno por cada línea; las demás solo 1)
def ids_de_estacion(nombre):
    ids = [] #guardamos los IDs que encontramos

    #Recorremos todos los nodos y nos quedamos con los que tienen ese nombre
    for id_nodo in nodos:
        if nodos[id_nodo]["nombre"] == nombre:
            ids.append(id_nodo)
    return ids


#función calcular_ruta: es la que va a usar la interfaz
#Recibimos los nombres de las estaciones y el criterio, y devolvemos toda la info de la ruta
def calcular_ruta(origen_nombre, destino_nombre, criterio="tiempo"):

    #Buscamos los IDs de origen y destino a partir del nombre
    ids_origen = ids_de_estacion(origen_nombre)
    ids_destino = ids_de_estacion(destino_nombre)

    #Si alguno no existe, devolvemos None (mostrará un error)
    if len(ids_origen) == 0 or len(ids_destino) == 0:
        return None

    #Probamos todas las combinaciones de origen y destino (como mucho 2 x 2 = 4)
    #y nos quedamos con la de menor coste
    #así evitamos hacer un transbordo inútil al salir o al llegar a una estación de transbordo
    mejor_camino = None
    mejor_coste = None
    for id_o in ids_origen:
        for id_d in ids_destino:
            camino, coste = a_estrella(id_o, id_d, criterio) #ejecutamos A* para esta combinación

            #Si hay camino y es el primero o es más barato que el que teníamos, lo guardamos
            # >>> CAMBIO: si empatan en coste, nos quedamos con el camino de menos estaciones
            # (con "distancia" un transbordo cuesta 0 km y podía salir un transbordo inútil al principio o al final)
            # antes era:  if camino is not None and (mejor_coste is None or coste < mejor_coste):
            if camino is not None and (mejor_coste is None or coste < mejor_coste
                                       or (coste == mejor_coste and len(camino) < len(mejor_camino))):
            # <<< FIN CAMBIO
                mejor_camino = camino
                mejor_coste = coste

    #si no hemos encontrado ningún camino, devolvemos None
    if mejor_camino is None:
        return None

    #Recorremos el camino tramo a tramo para sumar los valores reales (sin castigos)
    tiempo_total = 0
    distancia_total = 0
    num_transbordos = 0

    #i va de 0 hasta el penúltimo, para coger parejas (actual, siguiente)
    for i in range(len(mejor_camino) - 1):
        actual = mejor_camino[i] #La estación en la que estamos
        siguiente = mejor_camino[i + 1] #La siguiente estación del camino
        
        # buscamos la arista que va del actual al siguiente
        for arista in adyacencia[actual]:
            if arista["vecino"] == siguiente:
                tiempo_total = tiempo_total + arista["tiempo"] #sumamos los minutos
                distancia_total = distancia_total + arista["distancia"] #sumamos los km
                
                if arista["tipo"] == "trasbordo":
                    num_transbordos = num_transbordos + 1 #contamos el transbordo

    #Preparamos las coordenadas del mapa (para que la interfaz pinte la ruta)
    # y el detalle de cada estación (nombre y línea, para mostrar el paso a paso)
    coordenadas_mapa = []
    estaciones_detalle = []
    for id_nodo in mejor_camino:

        #guardamos la pareja (x, y) en píxeles del plano
        coordenadas_mapa.append((nodos[id_nodo]["x"], nodos[id_nodo]["y"]))
        
        #guardamos el nombre y la línea de la estación
        estaciones_detalle.append({"nombre": nodos[id_nodo]["nombre"], "linea": nodos[id_nodo]["linea"]})

    #Devolvemos todo en un diccionario
    return {
        "camino_nodos": mejor_camino, #lista de IDs del camino
        "coordenadas_mapa": coordenadas_mapa, #lista de (x, y) para dibujar
        "tiempo_total": tiempo_total, #Minutos reales
        "distancia_total": round(distancia_total, 2),   #km reales y redondeamos a 2 decimales
        "num_transbordos": num_transbordos, #número de transbordos
        "estaciones_detalle": estaciones_detalle #nombre y línea de cada estación
    }


#Este bloque solo se ejecuta si lanzamos "python astar.py" directamente
#si otro archivo hace "from astar import calcular_ruta", esto no se ejecuta
if __name__ == "__main__":

    # probamos una ruta con 1 transbordo
    r = calcular_ruta("Talleres", "Hospital Metropolitano")
    print(r["tiempo_total"], r["distancia_total"], r["num_transbordos"], len(r["camino_nodos"]))

    # probamos el criterio de menos transbordos
    r = calcular_ruta("Sendero", "Hospital Metropolitano", "transbordos")
    print(r["tiempo_total"], r["distancia_total"], r["num_transbordos"], len(r["camino_nodos"]))

    # probamos que no hace un transbordo inútil al salir de una estación de transbordo
    r = calcular_ruta("Cuauhtémoc", "Alameda")
    print(r["camino_nodos"])

    # probamos una estación que no existe
    print(calcular_ruta("Talleres", "Hola"))