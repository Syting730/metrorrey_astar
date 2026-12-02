# Metrorrey: buscador de rutas con A*

Práctica de Inteligencia Artificial (UPM, curso 2026-2027), grupo 120.

Es una aplicación de escritorio que calcula con el algoritmo A* la mejor ruta entre dos estaciones de las líneas 1, 2 y 3 del metro de Monterrey (Metrorrey) y la dibuja sobre el plano.

Se puede elegir entre cuatro criterios:

| Opción | Qué busca |
| --- | --- |
| Rápida | La ruta con menos minutos |
| Corta | La ruta con menos kilómetros |
| Transbordos | Una ruta con pocos cambios de línea (cada transbordo cuenta 15 min más) |
| Accesible | Una ruta que evite estaciones subterráneas (cada una cuenta 10 min más) |

## Requisitos

- Python 3.8 o superior con Tkinter (Tk 8.6).
- En Windows y macOS, Tkinter ya viene con el instalador de [python.org](https://www.python.org/downloads/).
- En Linux (Debian/Ubuntu) hay que instalarlo con `sudo apt install python3-tk`.

No hace falta `pip install`: solo se usa la biblioteca estándar de Python (json, math, os, heapq y tkinter).

## Cómo ejecutarlo

1. Descargar el repositorio (botón verde **Code → Download ZIP**) y descomprimirlo, o clonarlo:
   ```
   git clone <enlace del repositorio>
   ```
2. Entrar en la carpeta del proyecto (`metrorrey_astar`, o `metrorrey_astar-main` si se ha descargado como ZIP).
3. Abrir la interfaz:
   ```
   python app_gui.py
   ```
   (en algunos sistemas el comando es `python3` en vez de `python`).
4. Elegir origen y destino (en las listas o pulsando las estaciones del plano), elegir el criterio y pulsar **Calcular ruta**.

El programa busca el grafo y los mapas en su propia carpeta, así que también funciona si se lanza desde otra ruta.

### Probar solo el algoritmo (sin interfaz)

```
python astar.py
```

Imprime en la terminal cuatro rutas de prueba. Tiene que salir esto:

```
64 17.42 1 20
73 19.13 1 22
['L2_Cuahtemoc', 'L2_Alameda']
None
```

### Volver a generar el grafo

Si se cambia `datos/grafo_crudo.json`, el grafo final se vuelve a generar con:

```
python datos/calcular_tiempo_distancia.py
```

## Estructura del repositorio

```
metrorrey_astar/
├── README.md                     Este archivo
├── app_gui.py                    Interfaz gráfica (Tkinter); llama a calcular_ruta()
├── astar.py                      Algoritmo A*: grafo, h(n), coste de las aristas y calcular_ruta()
├── grafo_metrorrey.json          Grafo final: 41 nodos y 41 aristas (38 tramos + 3 transbordos)
├── MapaMetroMonterrey.png        Plano original; solo se usa si falta la carpeta mapas/
├── mapas/
│   ├── mapa_14.png … mapa_5.png  Plano reducido 14, 10, 7 y 5 veces (niveles de zoom)
│   ├── mapa_14_tenue.png …       Las mismas versiones atenuadas (para cuando hay una ruta)
│   ├── logo.png                  Logo de Metrorrey
│   └── norte.png                 Flecha del norte
└── datos/
    ├── grafo_crudo.json              Estaciones y conexiones sin distancias ni tiempos
    └── calcular_tiempo_distancia.py  Genera grafo_metrorrey.json a partir del crudo
```

## Cómo usar el algoritmo desde otro programa

```python
from astar import calcular_ruta

r = calcular_ruta("Talleres", "Hospital Metropolitano", "tiempo")
print(r["tiempo_total"], r["num_transbordos"])   # 64 1
```

El criterio puede ser `"tiempo"`, `"distancia"`, `"transbordos"` o `"accesible"`. Los nombres de las estaciones tienen que ir igual que en el JSON, con tildes (por ejemplo `"Cuauhtémoc"`, `"Félix U. Gómez"`, `"General I. Zaragoza"`). Si una estación no existe, devuelve `None`.

La función devuelve un diccionario con:

| Clave | Contenido |
| --- | --- |
| `camino_nodos` | Lista de ids de los nodos del camino, del origen al destino |
| `coordenadas_mapa` | Posición (x, y) en píxeles del plano de cada nodo del camino |
| `tiempo_total` | Minutos reales del trayecto (sin los castigos de los criterios) |
| `distancia_total` | Kilómetros reales, redondeados a 2 decimales |
| `num_transbordos` | Número de cambios de línea |
| `estaciones_detalle` | Nombre y línea de cada estación del camino |

## Autores

Grupo 120: Fei Ruan (coordinadora), Jie Zhou Ji, Yating Sun, Weiyi Xu y Jingjing Yan.
