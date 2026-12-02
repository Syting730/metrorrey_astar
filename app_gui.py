import json     # para leer el grafo
import os       # para comprobar si existen carpetas y archivos
import tkinter as tk                    # librería de ventanas de Python
from tkinter import ttk, messagebox     # listas desplegables y avisos
from tkinter import font as tkfont      # tipo de letras

# trabajamos siempre desde la carpeta de este archivo: así se encuentran el
# grafo y la carpeta mapas/ aunque se lance el programa desde otra carpeta
os.chdir(os.path.dirname(os.path.abspath(__file__)))

# =====================================================================
# 1. CONFIGURACIÓN DE COLORES Y TAMAÑOS
# =====================================================================
COLORES = {1: "#FF8C00", 2: "#00A000", 3: "#E0000F"}  # color de cada línea de metro (naranja, verde, rojo)

# COLORES DE LA INTERFAZ:
AZUL = "#0B3C7D"          # para botón principal y textos destacados
AZUL_CLARO = "#1A55A3"    # para botón principal cuando el ratón pasa por encima
BLANCO = "#FFFFFF"
TEXTO = "#1F2A37"         # para el texto normal
GRIS = "#6B7785"          # para textos secundarios
BORDE = "#D5DDE8"         # para bordes finos
FONDO_TRAMO = "#F6F8FB"   # fondo de los bloques de cada tramo
TIERRA = "#EADFD2"        # para la franja marrón de la columna "Bajo tierra"
TIERRA_BORDE = "#A0785A"
TIERRA_TEXTO = "#5A4030"
GRIS_CAJA = "#F1F4F8"     # fondo de la caja de origen/destino y de los criterios
FONDO_DATO = "#EEF3FA"    # fondo de los datos (min, km, transbordos)
FONDO_MAPA = "#ECE7DD"           # el mismo beige que el fondo del plano
FONDO_MAPA_DISMIN = "#F1EFEA"    # el beige del plano disminuido
TRANS_FONDO = "#FFF4DC"   # fondo amarillo del aviso de transbordo
TRANS_TEXTO = "#8A5A00"

# TAMAÑOS:
MARGEN = 18               # separación de la tarjeta y los botones respecto al borde
ANCHO_TARJETA = 340
PAD = 16                  # relleno interior de la tarjeta
INSET = 7                 # hueco entre el borde redondeado y el contenido de cada tarjeta
RADIO_TARJETA = 18        # radio de las esquinas de las tarjetas flotantes

# CRITERIOS DE OPTIMIZACIÓN: (nombre que recibe A*, texto del botón)
CRITERIOS = [("tiempo", "Rápida"),("distancia", "Corta"),("transbordos", "Transbordos"),("accesible", "Accesible")]

# NIVELES DE ZOOM (las veces que se puede reducir el plano original):
NIVELES = [14, 10, 7, 5]
MAPAS_OK = os.path.exists(os.path.join("mapas", "mapa_14.png"))
if not MAPAS_OK:        # si falta la carpeta "mapas", solo hay un nivel de zoom
    NIVELES = [14]

# =====================================================================
# 2. DATOS: se carga el grafo
# =====================================================================
with open("grafo_metrorrey.json", "r", encoding="utf-8") as f:
    datos = json.load(f)
nodos = datos["nodos"]          # id del nodo -> datos de la estación
aristas = datos["aristas"]      # tramos de vía y transbordos

# nombres de estaciones sin repetir (para las listas deplegables)
estaciones = sorted(set(n["nombre"] for n in nodos.values()))

# posición de cada nodo (sirve para saber la dirección del tren)
ORDEN = {id_nodo: i for i, id_nodo in enumerate(nodos)}

# minutos de cada transbordo por estación
TIEMPO_TRANSBORDO = {nodos[a["origen"]]["nombre"]: a["tiempo"]
                    for a in aristas if a["tipo"] != "normal"}

# vecinos de cada nodo (en los dos sentidos, el metro va y vuelve)
vecinos = {i: [] for i in nodos}
for a in aristas:
    vecinos[a["origen"]].append((a["destino"], a))
    vecinos[a["destino"]].append((a["origen"], a))

def buscar_id(nombre): # devuelve el id del nodo con ese nombre
    for id_nodo, n in nodos.items():
        if n["nombre"] == nombre:
            return id_nodo

# =====================================================================
# 3. CONEXIÓN CON EL A*
# =====================================================================
from astar import calcular_ruta

# =====================================================================
# 4. LÓGICA DE LA RUTA
# =====================================================================
def direccion(a, b):
    """Estación terminal hacia la que va el tren al ir de a a b."""
    linea = nodos[a]["linea"]
    ids_linea = [i for i in nodos if nodos[i]["linea"] == linea]
    final = ids_linea[-1] if ORDEN[b] > ORDEN[a] else ids_linea[0]
    return nodos[final]["nombre"]

def agrupar_tramos(camino):
    """Convierte la lista de nodos en tramos por línea y transbordos."""
    camino = list(camino)
    # un transbordo justo al salir o al llegar no aporta nada
    while len(camino) > 1 and nodos[camino[0]]["nombre"] == nodos[camino[1]]["nombre"]:
        camino.pop(0)
    while len(camino) > 1 and nodos[camino[-1]]["nombre"] == nodos[camino[-2]]["nombre"]:
        camino.pop()

    tramos = []
    actual = [camino[0]]        # paradas del tramo que se está montando
    for a, b in zip(camino, camino[1:]):
        if nodos[a]["nombre"] == nodos[b]["nombre"]:      # mismo nombre = cambio de línea
            tramos.append({"tipo": "linea", "linea": nodos[a]["linea"], "nodos": actual})
            tramos.append({"tipo": "transbordo", "estacion": nodos[a]["nombre"], "de": nodos[a]["linea"], "a": nodos[b]["linea"]})
            actual = [b]
        else:
            actual.append(b)
    tramos.append({"tipo": "linea", "linea": nodos[actual[-1]]["linea"], "nodos": actual})
    return tramos

# =====================================================================
# 5. MAPA:
# =====================================================================
vista = {"nivel": 0, "ox": 0.0, "oy": 0.0}      # nivel de zoom y cuánto de ha movido el mapa
imagenes = {}           # imágenes del mapa ya cargadas
ruta_actual = None      # última ruta calculada (None si no hay)
abiertos = set()          # tramos del itinerario desplegados
plegada = False         # si la tarjeta está plegada
espera_redimension = None
ANCHO_PLANO, ALTO_PLANO = 13887, 8720      # tamaño del plano original en píxeles
arrastre = {"x": 0, "y": 0, "x0": 0, "y0": 0, "movido": False}     # para arrastrar el mapa

def reduccion(): # cuántas veces está reducido el plano con el zoom actual
    return NIVELES[vista["nivel"]]

def tam_mapa(): # ancho y alto del mapa en pantalla
    return ANCHO_PLANO / reduccion(), ALTO_PLANO / reduccion()

def limitar_vista():
    """Impide que se vea el fondo de la ventana alrededor del mapa."""
    ancho, alto = canvas.winfo_width(), canvas.winfo_height()
    w, h = tam_mapa()
    if w >= ancho:      # mapa más grande que la ventana: no deja sacarlo del borde
        vista["ox"] = min(0, max(ancho - w, vista["ox"]))
    else:               # mapa más pequeño: lo centra
        vista["ox"] = (ancho - w) / 2
    if h >= alto:
        vista["oy"] = min(0, max(alto - h, vista["oy"]))
    else:
        vista["oy"] = (alto - h) / 2

def pos(id_nodo): # posición de una estación en la pantalla
    n = nodos[id_nodo]
    r = reduccion()
    return vista["ox"] + n["x"] / r, vista["oy"] + n["y"] / r

def imagen_mapa(tenue): # imagen del mapa para el zoom actual (normal o disminuida)
    r = reduccion()
    clave = (r, tenue)
    if clave not in imagenes:       # solo se carga la primera vez
        if MAPAS_OK:
            sufijo = "_tenue" if tenue else ""
            imagenes[clave] = tk.PhotoImage(file=f"mapas/mapa_{r}{sufijo}.png")
        else:   # sin la carpeta mapas/: plano original reducido a lo bruto
            img = tk.PhotoImage(file="MapaMetroMonterrey.png")
            imagenes[clave] = img.subsample(r) if img.width() > 3000 else img
    return imagenes[clave]

def ovalo(x, y, r, etiqueta="ruta", **opciones): # círculo que se mueve con el mapa ("movil")
    canvas.create_oval(x - r, y - r, x + r, y + r, tags=(etiqueta, "movil"), **opciones)

def marcador_origen(x, y): # círculo blanco con borde azul
    ovalo(x, y, 9, fill=BLANCO, outline=AZUL, width=4)

def marcador_destino(x, y): # círculo azul relleno con halo blanco
    ovalo(x, y, 11, fill=BLANCO, outline="")
    ovalo(x, y, 8, fill=AZUL, outline=AZUL)

def dibujar_mapa(): # borra todo y dibuja mapa, ruta y elementos fijos
    canvas.delete("all")
    # el fondo de la ventana es del mismo color que el plano: al alejar no se nota el borde
    canvas.config(bg=FONDO_MAPA_DISMIN if ruta_actual else FONDO_MAPA)
    canvas.create_image(vista["ox"], vista["oy"], anchor="nw", tags=("mapa", "movil"),
                        image=imagen_mapa(ruta_actual is not None))
    if ruta_actual:
        dibujar_ruta(ruta_actual["camino_nodos"])
    else:       # sin ruta: solo origen y destino
        if combo_origen.get():
            marcador_origen(*pos(buscar_id(combo_origen.get())))
        if combo_destino.get():
            marcador_destino(*pos(buscar_id(combo_destino.get())))
    dibujar_fijos()

def dibujar_fijos():
    """Logo y flecha del norte: siempre en el mismo sitio de la ventana, no se mueven con el mapa."""
    canvas.delete("fijo")
    dibujar_paneles()
    x_logo = zoom.winfo_x() - INSET - 12       # a la izquierda de los botones de zoom
    if LOGO:
        canvas.create_image(x_logo, MARGEN, image=LOGO, anchor="ne", tags="fijo")
    if NORTE:
        canvas.create_image(x_logo - 38, MARGEN + 90, image=NORTE, anchor="n", tags="fijo")

def cargar_icono(ruta): # carga una imagen pequeña, si no existe, devuelve None
    try:
        return tk.PhotoImage(file=ruta)
    except tk.TclError:
        return None

def plegar_leyenda(): # abre o cierra la leyenda de abajo a la derecha
    global leyenda_abierta
    leyenda_abierta = not leyenda_abierta
    if leyenda_abierta:
        cuerpo_leyenda.pack(fill="x", padx=6, pady=(0, 4))
        btn_leyenda.config(text="Leyenda  ▾")
    else:
        cuerpo_leyenda.pack_forget()
        btn_leyenda.config(text="Leyenda  ▴")

def fila_leyenda(padre, dibujar, texto): # un dibujito a la izquierda y un texto a la derecha
    fila = tk.Frame(padre, bg=BLANCO)
    fila.pack(fill="x", pady=1)
    c = tk.Canvas(fila, width=26, height=18, bg=BLANCO, highlightthickness=0)
    c.pack(side="left")
    dibujar(c)
    tk.Label(fila, text=texto, font=F_MINI, fg=TEXTO, bg=BLANCO, anchor="w").pack(side="left", padx=(6, 0))

def crear_leyenda(): # rellena leyenda con líneas, símbolos de la ruta y estaciones subterráneas
    titulo = lambda t: tk.Label(cuerpo_leyenda, text=t, font=F_MINI_NEGRITA, fg=GRIS,
                                bg=BLANCO, anchor="w").pack(fill="x", pady=(6, 2))
    titulo("LÍNEAS")
    for num, color in COLORES.items():
        ids = [i for i in nodos if nodos[i]["linea"] == num]       # estaciones de la línea
        texto = f"Línea {num} · {nodos[ids[0]]['nombre']} – {nodos[ids[-1]]['nombre']}"
        fila_leyenda(cuerpo_leyenda, lambda c, col=color: c.create_line(2, 9, 24, 9, fill=col, width=5, capstyle="round"), texto)
    titulo("TU RUTA")
    fila_leyenda(cuerpo_leyenda, lambda c: c.create_oval(7, 3, 19, 15, fill=BLANCO, outline=AZUL, width=3), "Origen")
    fila_leyenda(cuerpo_leyenda, lambda c: c.create_oval(7, 3, 19, 15, fill=AZUL, outline=AZUL), "Destino")
    fila_leyenda(cuerpo_leyenda, lambda c: (c.create_oval(6, 2, 20, 16, fill=BLANCO, outline=TEXTO, width=3),
                                            c.create_oval(11, 7, 15, 11, fill=TEXTO, outline="")), "Transbordo")
    fila_leyenda(cuerpo_leyenda, lambda c: c.create_oval(9, 5, 17, 13, fill=BLANCO, outline=TEXTO, width=2), "Parada")
    titulo("ESTACIONES SUBTERRÁNEAS")
    # si una estación de transbordo solo es subterránea en una de sus líneas, se indica cuál
    subterraneas = []
    for n in nodos.values():
        if not n["subterranea"]:
            continue
        mismo_nombre = [m for m in nodos.values() if m["nombre"] == n["nombre"]]
        if all(m["subterranea"] for m in mismo_nombre):
            texto = n["nombre"]
        else:
            texto = f"{n['nombre']} (L{n['linea']})"       # "Cuauhtémoc (L2)"
        if texto not in subterraneas:
            subterraneas.append(texto)
    tk.Label(cuerpo_leyenda, text=", ".join(subterraneas), font=F_MINI, fg=TEXTO, bg=BLANCO, anchor="w", justify="left", wraplength=210).pack(fill="x")

def dibujar_ruta(camino):       # dibuja la ruta sobre el mapa
    tramos = agrupar_tramos(camino)
    inicio = nodos[tramos[0]["nodos"][0]]["nombre"]
    fin = nodos[tramos[-1]["nodos"][-1]]["nombre"]
    pares = [(a, b) for a, b in zip(camino, camino[1:])     # pares de estaciones seguidas
            if nodos[a]["nombre"] != nodos[b]["nombre"]]

    for a, b in pares:      # borde blanco para que la línea resalte sobre el mapa
        canvas.create_line(*pos(a), *pos(b), fill=BLANCO, width=13, capstyle="round", tags=("ruta", "movil"))
    for a, b in pares:      # encima, la línea en el color de su línea de metro
        canvas.create_line(*pos(a), *pos(b), fill=COLORES[nodos[a]["linea"]], width=7, capstyle="round", tags=("ruta", "movil"))

    # puntos de las paradas intermedias
    transbordos = {t["estacion"] for t in tramos if t["tipo"] == "transbordo"}
    dibujadas = {inicio, fin}       # origen y destino se dibujan al final
    for id_nodo in camino:
        nombre = nodos[id_nodo]["nombre"]
        if nombre in dibujadas:
            continue
        dibujadas.add(nombre)
        x, y = pos(id_nodo)
        if nombre in transbordos:   # anillo especial en los transbordos
            ovalo(x, y, 8, fill=BLANCO, outline=TEXTO, width=3)
            ovalo(x, y, 3, fill=TEXTO, outline="")
        else:
            ovalo(x, y, 5, fill=BLANCO, outline=TEXTO, width=2)

    marcador_origen(*pos(buscar_id(inicio)))
    marcador_destino(*pos(buscar_id(fin)))

def estacion_cercana(x, y, radio=14): # estación más cercana al ratón (None si ninguna está cerca)
    mejor = None
    for id_nodo in nodos:
        px, py = pos(id_nodo)
        d = (px - x) ** 2 + (py - y) ** 2       # distancia al cuadrado
        if d <= radio ** 2 and (mejor is None or d < mejor[0]):
            mejor = (d, id_nodo)
    return mejor[1] if mejor else None

def al_mover_raton(e): # al pasar por una estación, la rodea y muestra su nombre
    canvas.delete("hover")
    id_nodo = estacion_cercana(e.x, e.y)
    if not id_nodo:
        canvas.config(cursor="")
        return
    canvas.config(cursor="hand2")       # cursor de mano
    x, y = pos(id_nodo)
    ovalo(x, y, 13, etiqueta="hover", outline=AZUL, width=2)
    texto = canvas.create_text(x + 16, y - 14, text=nodos[id_nodo]["nombre"], anchor="sw", font=F_PEQ_NEGRITA, fill=TEXTO, tags=("hover", "movil"))
    x1, y1, x2, y2 = canvas.bbox(texto)     # recuadro blanco detrás del nombre
    fondo = canvas.create_rectangle(x1 - 6, y1 - 3, x2 + 6, y2 + 3, fill=BLANCO,
                                    outline=BORDE, tags=("hover", "movil"))
    canvas.tag_lower(fondo, texto)

def al_pulsar(e): # guarda dónde se pulsó, por si luego se arrastra
    arrastre.update(x=e.x, y=e.y, x0=e.x, y0=e.y, movido=False)

def al_arrastrar(e): # mueve el mapa con el ratón
    if not arrastre["movido"]:
        if abs(e.x - arrastre["x0"]) + abs(e.y - arrastre["y0"]) < 5:
            return            # movimiento mínimo: sigue contando como un clic
        arrastre["movido"] = True
        canvas.delete("hover")
        canvas.config(cursor="fleur")
    antes = vista["ox"], vista["oy"]
    vista["ox"] += e.x - arrastre["x"]
    vista["oy"] += e.y - arrastre["y"]
    limitar_vista()
    canvas.move("movil", vista["ox"] - antes[0], vista["oy"] - antes[1])    # solo lo "movil"
    arrastre["x"], arrastre["y"] = e.x, e.y

def al_soltar(e): # si no se arrastró, es un clic: elige la estación tocada
    if arrastre["movido"]:
        canvas.config(cursor="")
        return
    id_nodo = estacion_cercana(e.x, e.y)
    if id_nodo:
        elegir_desde_mapa(nodos[id_nodo]["nombre"])

def hacer_zoom(paso, cx=None, cy=None): # paso +1 acerca, -1 aleja
    nuevo = vista["nivel"] + paso
    if not 0 <= nuevo < len(NIVELES):
        return      # ya está en el zoom máximo o mínimo
    if cx is None:
        cx, cy = canvas.winfo_width() / 2, canvas.winfo_height() / 2
    r0 = reduccion()
    vista["nivel"] = nuevo
    r1 = reduccion()
    # el punto bajo el ratón (o el centro) se queda quieto al hacer zoom
    vista["ox"] = cx - (cx - vista["ox"]) * r0 / r1
    vista["oy"] = cy - (cy - vista["oy"]) * r0 / r1
    limitar_vista()
    dibujar_mapa()

def al_redimensionar(e):
    """Al maximizar o cambiar el tamaño de la ventana, el mapa se recoloca."""
    global espera_redimension
    if espera_redimension:      # espera 80 ms para no recolocar muchas veces seguidas
        ventana.after_cancel(espera_redimension)
    espera_redimension = ventana.after(80, recolocar_mapa)

def recolocar_mapa():
    global espera_redimension
    espera_redimension = None
    limitar_vista()
    dibujar_mapa()

def encuadrar(ids=None, margen=40):
    """Elige zoom y posición para que se vean las estaciones (o la ruta) junto a la tarjeta."""
    ventana.update_idletasks()
    ancho, alto = canvas.winfo_width(), canvas.winfo_height()
    x0 = MARGEN if plegada else MARGEN + ANCHO_TARJETA + 10     # zona libre a la derecha de la tarjeta
    x1, y0, y1 = ancho - 60, MARGEN, alto - MARGEN
    ids = ids or list(nodos)        # sin ruta: todas las estaciones
    xs = [nodos[i]["x"] for i in ids]
    ys = [nodos[i]["y"] for i in ids]

    elegido = 0     # el zoom más cercano con el que todo cabe
    for k, r in enumerate(NIVELES):
        if ((max(xs) - min(xs)) / r + 2 * margen <= x1 - x0
                and (max(ys) - min(ys)) / r + 2 * margen <= y1 - y0):
            elegido = k
    vista["nivel"] = elegido
    r = reduccion()
    # centra las estaciones en la zona libre
    vista["ox"] = x0 + ((x1 - x0) - (max(xs) - min(xs)) / r) / 2 - min(xs) / r
    vista["oy"] = y0 + ((y1 - y0) - (max(ys) - min(ys)) / r) / 2 - min(ys) / r
    limitar_vista()
    dibujar_mapa()

def rueda(e):
    """Rueda del ratón: hace scroll en el itinerario o zoom en el mapa."""
    arriba = e.num == 4 or getattr(e, "delta", 0) > 0
    widget = ventana.winfo_containing(e.x_root, e.y_root)  # qué hay debajo del ratón
    if widget is None:
        return
    if str(widget).startswith(str(zona_res)):
        canvas_res.yview_scroll(-1 if arriba else 1, "units")
    elif widget is canvas:
        hacer_zoom(1 if arriba else -1, e.x_root - canvas.winfo_rootx(), e.y_root - canvas.winfo_rooty())

# =====================================================================
# 6. TARJETA (ACCIONES de los usuarios)
# =====================================================================
def texto_ayuda(): # frase de ayuda cuando todavía no hay ruta
    if not combo_origen.get():
        return "Toca una estación del mapa para elegir el origen, o usa la búsqueda."
    if not combo_destino.get():
        return "Ahora toca la estación de destino."
    return "Pulsa «Calcular ruta»."

def quitar_ruta(): # borra la ruta y deja la frase de ayuda
    global ruta_actual
    ruta_actual = None
    abiertos.clear()
    mostrar_placeholder()
    actualizar_resumen()

def soltar_seleccion():
    """Quita el texto "seleccionado" de las listas: si no, a veces se pinta del mismo
    color que el fondo y parece que la lista está vacía."""
    for combo in (combo_origen, combo_destino):
        combo.selection_clear()
    ventana.focus_set()

def elegir_desde_mapa(nombre): # se ha tocado una estación en el mapa
    origen, destino = combo_origen.get(), combo_destino.get()
    if not origen or destino:          # empezar una selección nueva (1er toque = origen)
        combo_origen.set(nombre)
        combo_destino.set("")
        soltar_seleccion()
        quitar_ruta()
        dibujar_mapa()
    elif nombre != origen:             # 2º toque = destino, y se calcula la ruta
        combo_destino.set(nombre)
        calcular()

def al_elegir_combo(e=None): # se ha elegido una estación en una lista
    soltar_seleccion()
    quitar_ruta()
    if combo_origen.get() and combo_destino.get() \
            and combo_origen.get() != combo_destino.get():
        calcular()      # si están los dos, se calcula sola
    else:
        dibujar_mapa()

def calcular(event=None): # botón "Calcular ruta" (o tecla Intro)
    global ruta_actual
    origen = combo_origen.get()
    destino = combo_destino.get()
    if not origen or not destino:
        messagebox.showwarning("Aviso", "Elige origen y destino")
        return
    if origen == destino:
        messagebox.showwarning("Aviso", "Origen y destino son la misma estación")
        return
    
    res = calcular_ruta(origen, destino, criterio.get())    # llama al A*
    if not res:
        messagebox.showwarning("Aviso", "No se ha encontrado ninguna ruta")
        return
    ruta_actual = res
    soltar_seleccion()
    abiertos.clear()
    construir_resultados(res)                   # rellena la tarjeta
    actualizar_resumen()
    encuadrar(res["camino_nodos"], margen=70)   # acerca el mapa a la ruta

def intercambiar(): # botón de intercambio: cambiar origen por destino
    o, d = combo_origen.get(), combo_destino.get()
    combo_origen.set(d)
    combo_destino.set(o)
    al_elegir_combo()

def limpiar(): # botón "Limpiar": deja todo como al principio
    combo_origen.set("")
    combo_destino.set("")
    criterio.set("tiempo")
    actualizar_segmentos()
    quitar_ruta()
    encuadrar()

def elegir_criterio(clave): # se ha pulsado Rápida, Corta, Transbordos o Accesible
    criterio.set(clave)
    actualizar_segmentos()
    if ruta_actual:           # si ya hay una ruta, se recalcula con el nuevo criterio
        calcular()

def actualizar_segmentos(): # el criterio elegido en blanco y azul, los demás en gris
    for clave, seg in botones_criterio.items():
        if clave == criterio.get():
            seg.pintar(BLANCO)
            seg.etiqueta.config(fg=AZUL, font=F_PEQ_NEGRITA)
        else:
            seg.pintar(GRIS_CAJA)
            seg.etiqueta.config(fg=GRIS, font=F_PEQUENA)

def plegar(): # pliega la tarjeta (solo queda el resumen) o la despliega
    global plegada
    plegada = not plegada
    if plegada:
        cuerpo.pack_forget()
        resumen.pack(fill="x", padx=PAD - INSET, pady=(0, 12 - INSET))
        btn_plegar.config(text="▾")
    else:
        resumen.pack_forget()
        cuerpo.pack(fill="both", expand=True, padx=PAD - INSET, pady=(0, PAD - INSET))
        btn_plegar.config(text="▴")
        ventana.after_idle(ajustar_alto)

def actualizar_resumen(): # texto que se ve con la tarjeta plegada
    if ruta_actual:
        t = ruta_actual["tiempo_total"]
        n = ruta_actual["num_transbordos"]
        resumen.config(text=f"{combo_origen.get()} → {combo_destino.get()}  ·  {t} min"
                            f"  ·  {n} transbordo{'s' if n != 1 else ''}", fg=TEXTO)
    else:
        resumen.config(text=texto_ayuda(), fg=GRIS)

def alternar_tramo(indice): # despliega o pliega un tramo del itinerario
    if indice in abiertos:
        abiertos.remove(indice)
    else:
        abiertos.add(indice)
    posicion = canvas_res.yview()[0]        # recuerda dónde estaba el scroll
    construir_resultados(ruta_actual)
    ventana.after_idle(lambda: canvas_res.yview_moveto(posicion))

# =====================================================================
#  7. ESQUINAS REDONDEADAS, Tkinter no tiene esquinas redondeadas, así que se dibujan aquí: cada
#  caja es un "lienzo" que pinta un rectángulo redondeado de fondo y lleva dentro su contenido 
#  (textos, botones...). Pensamos que las esquinas redondas quedan más bonito que la normal.
# =====================================================================
def rect_redondo(c, x1, y1, x2, y2, r, **opciones):
    """Rectángulo con esquinas redondeadas (polígono suavizado)."""
    r = min(r, (x2 - x1) / 2, (y2 - y1) / 2)
    puntos = [x1 + r, y1, x2 - r, y1, x2, y1, x2, y1 + r, x2, y2 - r, x2, y2, x2 - r, y2, x1 + r, y2, x1, y2, x1, y2 - r, x1, y1 + r, x1, y1]
    return c.create_polygon(puntos, smooth=True, **opciones)    # smooth redondea las esquinas

class Redondo(tk.Canvas):
    """Caja con esquinas redondeadas. Su contenido se mete en self.dentro (un Frame)."""
    def __init__(self, padre, color, radio=10, relleno=8, borde=None):
        super().__init__(padre, bg=padre.cget("bg"), highlightthickness=0, bd=0)
        self.color, self.radio, self.borde = color, radio, borde
        self.dentro = tk.Frame(self, bg=color)
        # con pack, el contenido "empuja" a la caja: siempre mide contenido + relleno
        self.dentro.pack(fill="both", expand=True, padx=relleno, pady=relleno)
        self.bind("<Configure>", self._redibujar)   # al cambiar de tamaño, se redibuja

    def _redibujar(self, e): # dibuja el fondo redondeado con el tamaño actual
        self.delete("fondo")
        rect_redondo(self, 0, 0, e.width - 1, e.height - 1, self.radio, fill=self.color, outline=self.borde or self.color, tags="fondo")
        self.tag_lower("fondo")     # el fondo siempre por debajo

    def pintar(self, color):
        """Cambia el color de fondo (para el efecto al pasar el ratón)."""
        self.color = color
        self.itemconfigure("fondo", fill=color, outline=self.borde or color)
        self.dentro.config(bg=color)
        for hijo in self.dentro.winfo_children():
            try:
                hijo.config(bg=color)
            except tk.TclError:
                pass

def al_pulsar_todo(widget, funcion):
    """Hace clicable una caja entera, con todo lo que tiene dentro."""
    widget.bind("<Button-1>", lambda e: funcion())
    for hijo in widget.winfo_children():
        al_pulsar_todo(hijo, funcion)

def boton_redondo(padre, texto, comando, bg, fg, hover, fuente, radio=8, padx=12, pady=6): # botón con esquinas redondeadas
    b = Redondo(padre, bg, radio=radio, relleno=max(3, round(radio * 0.32)))
    b.etiqueta = tk.Label(b.dentro, text=texto, bg=bg, fg=fg, font=fuente, padx=padx, pady=pady, cursor="hand2")
    b.etiqueta.pack(fill="x")
    b.config(cursor="hand2")
    for w in (b, b.dentro, b.etiqueta):
        w.bind("<Button-1>", lambda e: comando())       # al pulsar
        w.bind("<Enter>", lambda e: b.pintar(hover))    # al entrar el ratón
        w.bind("<Leave>", lambda e: b.pintar(bg))       # al salir el ratón
    return b

def dibujar_paneles():
    """Fondo blanco redondeado de las tarjetas flotantes, dibujado sobre el mapa."""
    canvas.delete("panel")
    for panel in (tarjeta, leyenda, zoom):
        if not panel.winfo_ismapped():
            continue
        x, y = panel.winfo_x() - INSET, panel.winfo_y() - INSET
        w, h = panel.winfo_width() + 2 * INSET, panel.winfo_height() + 2 * INSET
        rect_redondo(canvas, x, y, x + w, y + h, RADIO_TARJETA, fill=BLANCO, outline=BORDE, tags=("fijo", "panel"))     # tarjeta blanca con borde fino

# =====================================================================
#  8. TARJETA (RESULTADOS)
# ====================================================================
def vaciar_resultados(): # borra todo lo de la zona de resultados
    for w in contenido_res.winfo_children():
        w.destroy()
    canvas_res.yview_moveto(0)

def mostrar_placeholder(): # zona de resultados sin ruta: solo la frase de ayuda
    vaciar_resultados()
    tk.Label(contenido_res, text=texto_ayuda(), wraplength=260, justify="center", font=F_PEQUENA, fg=GRIS, bg=BLANCO).pack(fill="x", pady=14)

def tiempo_arista(a, b): # minutos entre dos estaciones seguidas
    for vecino, arista in vecinos[a]:
        if vecino == b:
            return arista["tiempo"]
    return 0

def tiempos_por_tramo(tramos):
    """Para cada parada: (minutos desde la anterior, minutos acumulados desde la salida)."""
    tiempos = {}
    acumulado = 0
    anterior = None
    for indice, tramo in enumerate(tramos):
        if tramo["tipo"] == "transbordo":
            acumulado += TIEMPO_TRANSBORDO.get(tramo["estacion"], 6)
            continue
        lista = []
        for j, id_nodo in enumerate(tramo["nodos"]):
            if anterior is None:        # primera parada: sin número
                lista.append(("", acumulado))
            elif j == 0:           # misma estación después de un transbordo
                minutos = TIEMPO_TRANSBORDO.get(tramos[indice - 1]["estacion"], 6)
                lista.append((f"{minutos} min", acumulado))
            else:
                minutos = tiempo_arista(anterior, id_nodo)
                acumulado += minutos
                lista.append((f"{minutos} min", acumulado))
            anterior = id_nodo
        tiempos[indice] = lista
    return tiempos

# columnas del esquema vertical: calle a la izquierda, bajo tierra (franja marrón) a la derecha
COL_ANCHO = 56      # ancho del dibujo de cada parada
COL_CALLE = 13      # x de la columna "Calle"
BANDA = (28, 54)    # inicio y fin de la franja marrón
COL_BAJO = 41       # x de la columna "Bajo tierra"
FILA_ALTO = 26      # alto de cada fila

def x_columna(id_nodo): # columna de la parada: bajo tierra si es subterránea, si no calle
    return COL_BAJO if nodos[id_nodo]["subterranea"] else COL_CALLE

def crear_tramo(indice, tramo, tiempos): # bloque de un tramo, al pulsarlo se despliegan las paradas
    color = COLORES[tramo["linea"]]
    ids = tramo["nodos"]
    nombres = [nodos[i]["nombre"] for i in ids]
    abierto = indice in abiertos

    bloque = Redondo(contenido_res, FONDO_TRAMO, radio=10, relleno=8)
    bloque.pack(fill="x", pady=(8, 0))
    bloque.config(cursor="hand2")
    tk.Frame(bloque.dentro, bg=color, width=4).pack(side="left", fill="y")     # barrita de color
    caja = tk.Frame(bloque.dentro, bg=FONDO_TRAMO, padx=8)
    caja.pack(side="left", fill="x", expand=True)

    # "Origen --> Fin" y la flechita
    fila = tk.Frame(caja, bg=FONDO_TRAMO)
    fila.pack(fill="x")
    tk.Label(fila, text=f"{nombres[0]} → {nombres[-1]}", font=F_NEGRITA, fg=TEXTO,
            bg=FONDO_TRAMO, anchor="w", cursor="hand2").pack(side="left")
    tk.Label(fila, text="▾" if abierto else "▸", font=F_NEGRITA, fg=GRIS,
            bg=FONDO_TRAMO, cursor="hand2").pack(side="right")
    # línea, dirección, paradas y minutos
    paradas = len(ids) - 1
    duracion = tiempos[-1][1] - tiempos[0][1]
    detalle = f"Línea {tramo['linea']}"
    if paradas:
        detalle += (f", dirección {direccion(ids[0], ids[1])}"
                    f" · {paradas} parada{'s' if paradas != 1 else ''} · {duracion} min")
    tk.Label(caja, text=detalle, font=F_MINI, fg=GRIS, bg=FONDO_TRAMO, anchor="w",
            justify="left", wraplength=220, cursor="hand2").pack(fill="x")

    if abierto:
        crear_lista_paradas(caja, ids, nombres, color, tiempos)

    al_pulsar_todo(bloque, lambda i=indice: alternar_tramo(i))

def crear_lista_paradas(padre, ids, nombres, color, tiempos):
    """Lista vertical de paradas con dos columnas (calle / bajo tierra) y los tiempos."""
    lista = tk.Frame(padre, bg=FONDO_TRAMO)
    lista.pack(fill="x", pady=(8, 2))
    # cabecera: los títulos van en su propia fila, así ninguna línea los toca
    cab = tk.Frame(lista, bg=FONDO_TRAMO)
    cab.pack(fill="x")
    c = tk.Canvas(cab, width=COL_ANCHO, height=24, bg=FONDO_TRAMO, highlightthickness=0)
    c.pack(side="left")
    rect_redondo(c, BANDA[0], 0, BANDA[1], 30, 6, fill=TIERRA, outline="")
    c.create_text(COL_CALLE, 12, text="Calle", font=F_MICRO_NEGRITA, fill=GRIS)
    c.create_text(COL_BAJO, 12, text="Bajo\ntierra", font=F_MICRO_NEGRITA, fill=TIERRA_TEXTO, justify="center")

    for j, id_nodo in enumerate(ids):       # una fila por parada
        extremo = j in (0, len(ids) - 1)    # primera o última del tramo
        fila = tk.Frame(lista, bg=FONDO_TRAMO)
        fila.pack(fill="x")
        c = tk.Canvas(fila, width=COL_ANCHO, height=FILA_ALTO, bg=FONDO_TRAMO, highlightthickness=0)
        c.pack(side="left")
        c.create_rectangle(BANDA[0], 0, BANDA[1], FILA_ALTO, fill=TIERRA, outline="")
        centro = FILA_ALTO / 2
        x = x_columna(id_nodo)
        # media vía hacia la parada anterior y media hacia la siguiente: si cambian de
        # nivel, la vía baja o sube en diagonal entre las dos filas
        if j > 0:
            x_ant = x_columna(ids[j - 1])
            c.create_line((x_ant + x) / 2, 0, x, centro, fill=color, width=4)
        if j < len(ids) - 1:
            x_sig = x_columna(ids[j + 1])
            c.create_line(x, centro, (x_sig + x) / 2, FILA_ALTO, fill=color, width=4)
        r = 6 if extremo else 5
        c.create_oval(x - r, centro - r, x + r, centro + r, fill=color if extremo else BLANCO, outline=color, width=2)

        desde = tiempos[j][0]      # minutos desde la parada anterior
        tk.Label(fila, text=desde, font=F_MINI, fg=GRIS, bg=FONDO_TRAMO, anchor="e").pack(side="right")
        tk.Label(fila, text=nombres[j], fg=TEXTO, bg=FONDO_TRAMO, anchor="w", font=F_PEQ_NEGRITA if extremo else F_PEQUENA).pack(side="left", padx=(2, 0))

def crear_transbordo(tramo): # bloque amarillo del transbordo
    minutos = TIEMPO_TRANSBORDO.get(tramo["estacion"], 6)
    bloque = Redondo(contenido_res, TRANS_FONDO, radio=10, relleno=8)
    bloque.pack(fill="x", pady=(8, 0))
    tk.Label(bloque.dentro, text=f"⇄  Transbordo en {tramo['estacion']}", font=F_PEQ_NEGRITA, fg=TRANS_TEXTO, bg=TRANS_FONDO).pack(anchor="w")
    tk.Label(bloque.dentro, text=f"Cambia a la Línea {tramo['a']} · ~{minutos} min", font=F_MINI, fg=TRANS_TEXTO, bg=TRANS_FONDO).pack(anchor="w")

def construir_resultados(res): # rellena la zona de resultados con la ruta calculada
    vaciar_resultados()
    tramos = agrupar_tramos(res["camino_nodos"])

    # tres datos grandes
    fila_datos = tk.Frame(contenido_res, bg=BLANCO)
    fila_datos.pack(fill="x")
    n_trans = res["num_transbordos"]
    datos_ruta = [
        (f"{res['tiempo_total']} min", "tiempo"),
        (f"{res['distancia_total']:.2f} km".replace(".", ","), "distancia"),     # coma decimal
        (f"{n_trans}", "transbordo" if n_trans == 1 else "transbordos"),
    ]
    for col, (valor, texto) in enumerate(datos_ruta):
        fila_datos.columnconfigure(col, weight=1, uniform="datos")     # 3 columnas iguales
        dato = Redondo(fila_datos, FONDO_DATO, radio=10, relleno=8)
        dato.grid(row=0, column=col, sticky="ew", padx=(0 if col == 0 else 3, 0 if col == 2 else 3))
        tk.Label(dato.dentro, text=valor, font=F_DATO, fg=AZUL, bg=FONDO_DATO, anchor="w").pack(fill="x")
        tk.Label(dato.dentro, text=texto, font=F_MINI, fg=GRIS, bg=FONDO_DATO, anchor="w").pack(fill="x")

    # resumen de línea, por ejemplo: L1 - 3 paradas > L2 - 1 parada
    chapas = tk.Frame(contenido_res, bg=BLANCO)
    chapas.pack(anchor="w", pady=(10, 2))
    lineas = [t for t in tramos if t["tipo"] == "linea"]
    for k, t in enumerate(lineas):
        if k:
            tk.Label(chapas, text="›", font=F_NEGRITA, fg=GRIS, bg=BLANCO).pack(side="left", padx=3)
        n = len(t["nodos"]) - 1
        chapa = Redondo(chapas, COLORES[t["linea"]], radio=7, relleno=2)
        chapa.pack(side="left")
        tk.Label(chapa.dentro, text=f"L{t['linea']} · {n} parada{'s' if n != 1 else ''}", font=F_MINI_NEGRITA, fg=BLANCO, bg=COLORES[t["linea"]], 
                 padx=5).pack()

    # tramos desplegables y transbordos
    tiempos = tiempos_por_tramo(tramos)
    for indice, tramo in enumerate(tramos):
        if tramo["tipo"] == "transbordo":
            crear_transbordo(tramo)
        else:
            crear_tramo(indice, tramo, tiempos[indice])

    # nota sobre estaciones subterráneas
    subterraneas = []
    for t in lineas:
        for i in t["nodos"]:
            if nodos[i]["subterranea"] and nodos[i]["nombre"] not in subterraneas:
                subterraneas.append(nodos[i]["nombre"])
    if subterraneas:
        n = len(subterraneas)
        texto = "1 estación subterránea" if n == 1 else f"{n} estaciones subterráneas"
        nota, color = f"▼ Pasa por {texto}", GRIS
    else:
        nota, color = "✓ Sin estaciones subterráneas", "#1B7F3B"
    tk.Label(contenido_res, text=nota, font=F_MINI, fg=color, bg=BLANCO, anchor="w").pack(fill="x", pady=(10, 2))

def ajustar_alto():
    """La zona de resultados crece con el contenido hasta llenar la ventana; luego hace scroll."""
    if plegada:
        return
    necesario = contenido_res.winfo_reqheight()                        # lo que ocupa el contenido
    fijo = tarjeta.winfo_reqheight() - canvas_res.winfo_reqheight()    # lo que ocupa el resto
    disponible = ventana.winfo_height() - 2 * (MARGEN + INSET) - fijo - 6
    alto = max(60, min(necesario, disponible))
    if int(canvas_res.cget("height")) != alto:
        canvas_res.config(height=alto)
    if necesario > alto:        # la barra de scroll solo sale si no cabe
        if barra_res.winfo_manager() != "pack":
            barra_res.pack(side="right", fill="y", before=canvas_res)
    elif barra_res.winfo_manager() == "pack":
        barra_res.pack_forget()

# ---- pequeños "constructores" para que todo tenga el mismo aspecto ----

def elegir_fuente(): # usa el primer tipo de letra que haya en el ordenador
    disponibles = set(tkfont.families())
    for familia in ("Segoe UI", "Helvetica Neue", "SF Pro Text", "Ubuntu",
                    "Noto Sans", "DejaVu Sans"):
        if familia in disponibles:
            return familia
    return "Helvetica"

def crear_boton(padre, texto, comando, bg, fg, hover, fuente, **kw): # botón rectangular (▴, leyenda, zoom)
    # Label en vez de Button: así los colores se respetan también en macOS
    b = tk.Label(padre, text=texto, bg=bg, fg=fg, font=fuente, cursor="hand2", **kw)
    b.bind("<Button-1>", lambda e: comando())
    b.bind("<Enter>", lambda e: b.config(bg=hover))
    b.bind("<Leave>", lambda e: b.config(bg=bg))
    return b

def dibujar_guia(e):
    """Circulito vacío (origen), puntos y circulito lleno (destino) junto a las listas."""
    guia.delete("all")
    y1 = combo_origen.winfo_height() / 2                # altura de la lista de origen
    y2 = e.height - combo_destino.winfo_height() / 2    # altura de la lista de destino
    guia.create_line(7, y1 + 6, 7, y2 - 6, fill=GRIS, dash=(2, 3))
    guia.create_oval(2, y1 - 5, 12, y1 + 5, fill=GRIS_CAJA, outline=AZUL, width=2)
    guia.create_oval(2, y2 - 5, 12, y2 + 5, fill=AZUL, outline=AZUL)

# =====================================================================
#  9. VENTANA: aquí se crean todos los elementos en 
# =====================================================================
ventana = tk.Tk()
ventana.title("Metrorrey - Buscador de rutas A*")
ventana.geometry("1320x740")    # tamaño inicial
ventana.minsize(1000, 620)      # tamaño mínimo
ventana.configure(bg=FONDO_MAPA)

# tipos de letra (familia, tamaño, estilo)
FAMILIA = elegir_fuente()
F_MINI = (FAMILIA, 8)
F_MINI_NEGRITA = (FAMILIA, 8, "bold")
F_MICRO_NEGRITA = (FAMILIA, 7, "bold")
F_PEQUENA = (FAMILIA, 9)
F_PEQ_NEGRITA = (FAMILIA, 9, "bold")
F_NORMAL = (FAMILIA, 10)
F_NEGRITA = (FAMILIA, 10, "bold")
F_DATO = (FAMILIA, 13, "bold")
F_TITULO = (FAMILIA, 14, "bold")
F_BOTON = (FAMILIA, 11, "bold")

# estilo de las listas desplegables y de la barra de scroll
estilo = ttk.Style()
estilo.theme_use("clam")   # el tema "clam" deja cambiar colores en todos los sistemas
estilo.configure("TCombobox", padding=4, arrowcolor=AZUL, bordercolor=BORDE, lightcolor=BLANCO, darkcolor=BLANCO, background=BLANCO)
estilo.map("TCombobox", fieldbackground=[("readonly", BLANCO)], foreground=[("readonly", TEXTO)],selectbackground=[("readonly", "focus", BLANCO), ("readonly", BLANCO)],
           selectforeground=[("readonly", "focus", TEXTO), ("readonly", TEXTO)], bordercolor=[("focus", AZUL)])
estilo.configure("Vertical.TScrollbar", background=GRIS_CAJA, troughcolor=BLANCO, bordercolor=BLANCO, arrowcolor=GRIS)
ventana.option_add("*TCombobox*Listbox.font", F_NORMAL)
ventana.option_add("*TCombobox*Listbox.selectBackground", AZUL)
ventana.option_add("*TCombobox*Listbox.selectForeground", BLANCO)

criterio = tk.StringVar(value="tiempo")     # empieza en "Rápida"

# ---- mapa: ocupa toda la ventana ----
canvas = tk.Canvas(ventana, bg=FONDO_MAPA, highlightthickness=0)
canvas.pack(fill="both", expand=True)
canvas.bind("<ButtonPress-1>", al_pulsar)       # pulsar
canvas.bind("<B1-Motion>", al_arrastrar)        # arrastrar
canvas.bind("<ButtonRelease-1>", al_soltar)     # soltar
canvas.bind("<Motion>", al_mover_raton)         # mover el ratón
canvas.bind("<Configure>", al_redimensionar)    # cambiar el tamaño de la ventana

# ---- tarjeta flotante: su fondo redondeado se dibuja en el mapa (dibujar_paneles) ----
tarjeta = tk.Frame(ventana, bg=BLANCO)
tarjeta.place(x=MARGEN + INSET, y=MARGEN + INSET, width=ANCHO_TARJETA - 2 * INSET)

# cabecera: título, chapitas de líneas y botón de plegar
cabecera = tk.Frame(tarjeta, bg=BLANCO)
cabecera.pack(fill="x", padx=PAD - INSET, pady=(12 - INSET, 10))
tk.Label(cabecera, text="¿A dónde vas?", font=F_TITULO, fg=TEXTO, bg=BLANCO).pack(side="left")
btn_plegar = crear_boton(cabecera, "▴", plegar, BLANCO, GRIS, GRIS_CAJA, (FAMILIA, 12, "bold"), padx=6)
btn_plegar.pack(side="right")
for num in (3, 2, 1):       # chapitas L1 L2 L3 (de derecha a izquierda)
    tk.Label(cabecera, text=f" L{num} ", font=F_MINI_NEGRITA, fg=BLANCO, bg=COLORES[num]).pack(side="right", padx=(4, 0) if num != 3 else (4, 8))
# solo con la tarjeta plegada
resumen = tk.Label(tarjeta, font=F_PEQUENA, fg=GRIS, bg=BLANCO, anchor="w", justify="left", wraplength=ANCHO_TARJETA - 2 * PAD)

cuerpo = tk.Frame(tarjeta, bg=BLANCO)       # todo lo que se esconde al plegar
cuerpo.pack(fill="both", expand=True, padx=PAD - INSET, pady=(0, PAD - INSET))

# origen / destino
caja_viaje = Redondo(cuerpo, GRIS_CAJA, radio=12, relleno=10)
caja_viaje.pack(fill="x")
viaje = caja_viaje.dentro
viaje.columnconfigure(1, weight=1)      # la columna de las listas se estira
tk.Label(viaje, text="Origen", font=F_MINI, fg=GRIS, bg=GRIS_CAJA).grid(row=0, column=1, sticky="w")
combo_origen = ttk.Combobox(viaje, values=estaciones, state="readonly", font=F_NORMAL)
combo_origen.grid(row=1, column=1, sticky="ew")
tk.Label(viaje, text="Destino", font=F_MINI, fg=GRIS, bg=GRIS_CAJA).grid(row=2, column=1, sticky="w", pady=(6, 0))
combo_destino = ttk.Combobox(viaje, values=estaciones, state="readonly", font=F_NORMAL)
combo_destino.grid(row=3, column=1, sticky="ew")
for combo in (combo_origen, combo_destino):
    combo.bind("<<ComboboxSelected>>", al_elegir_combo)     # al elegir en la lista

guia = tk.Canvas(viaje, width=14, height=10, bg=GRIS_CAJA, highlightthickness=0)     # circulitos de la izquierda
guia.grid(row=1, column=0, rowspan=3, sticky="ns", padx=(0, 8))
guia.bind("<Configure>", dibujar_guia)

btn_cambiar = boton_redondo(viaje, "⇅", intercambiar, BLANCO, AZUL, BORDE, (FAMILIA, 13, "bold"), radio=16, padx=6, pady=2)
btn_cambiar.grid(row=1, column=2, rowspan=3, padx=(8, 0))

# criterio: control segmentado
segmentos = Redondo(cuerpo, GRIS_CAJA, radio=10, relleno=3)
segmentos.pack(fill="x", pady=(10, 0))
botones_criterio = {}
for i, (clave, texto) in enumerate(CRITERIOS):
    segmentos.dentro.columnconfigure(i, weight=1, uniform="seg")   # 4 columnas iguales
    seg = Redondo(segmentos.dentro, GRIS_CAJA, radio=8, relleno=2)
    seg.grid(row=0, column=i, sticky="ew", padx=1)
    seg.etiqueta = tk.Label(seg.dentro, text=texto, pady=3, bg=GRIS_CAJA, cursor="hand2")
    seg.etiqueta.pack(fill="x")
    seg.config(cursor="hand2")
    al_pulsar_todo(seg, lambda c=clave: elegir_criterio(c))
    botones_criterio[clave] = seg

# botones
fila_botones = tk.Frame(cuerpo, bg=BLANCO)
fila_botones.pack(fill="x", pady=(10, 0))
boton_redondo(fila_botones, "Calcular ruta", calcular, AZUL, BLANCO, AZUL_CLARO, F_BOTON, radio=10).pack(side="left", fill="x", expand=True)
boton_redondo(fila_botones, "Limpiar", limpiar, GRIS_CAJA, TEXTO, BORDE, F_PEQ_NEGRITA, radio=10).pack(side="left", padx=(8, 0))

tk.Frame(cuerpo, bg=BORDE, height=1).pack(fill="x", pady=(14, 10))     # raya separadora

# resultados con scroll propio (un Canvas con un Frame dentro)
zona_res = tk.Frame(cuerpo, bg=BLANCO)
zona_res.pack(fill="both", expand=True)
canvas_res = tk.Canvas(zona_res, bg=BLANCO, highlightthickness=0, height=80,
                       width=ANCHO_TARJETA - 2 * PAD - 14, yscrollincrement=20)
barra_res = ttk.Scrollbar(zona_res, orient="vertical", command=canvas_res.yview)
canvas_res.configure(yscrollcommand=barra_res.set)
canvas_res.pack(side="left", fill="both", expand=True)
contenido_res = tk.Frame(canvas_res, bg=BLANCO)     # aquí van los resultados
ventana_res = canvas_res.create_window(0, 0, window=contenido_res, anchor="nw")

def _al_cambiar_contenido(e): # actualiza la zona de scroll y el alto
    canvas_res.configure(scrollregion=canvas_res.bbox("all"))
    ajustar_alto()

contenido_res.bind("<Configure>", _al_cambiar_contenido)
canvas_res.bind("<Configure>", lambda e: canvas_res.itemconfigure(ventana_res, width=e.width))   # ocupa todo el ancho

# ---- botones de zoom flotantes (arriba a la derecha) ----
zoom = tk.Frame(ventana, bg=BLANCO)
zoom.place(relx=1.0, x=-(MARGEN + INSET), y=MARGEN + INSET, anchor="ne")
for k, (texto, comando) in enumerate((("+", lambda: hacer_zoom(1)),("−", lambda: hacer_zoom(-1)),("◎", lambda: encuadrar()))):
    if k:
        tk.Frame(zoom, bg=BORDE, height=1).pack(fill="x")      # rayita entre botones
    crear_boton(zoom, texto, comando, BLANCO, TEXTO, GRIS_CAJA, (FAMILIA, 13, "bold"), width=2, pady=1).pack()

# ---- logo y flecha del norte (fijos) ----
LOGO = cargar_icono("mapas/logo.png")
NORTE = cargar_icono("mapas/norte.png")

# ---- leyenda flotante y plegable (abajo a la derecha) ----
leyenda_abierta = False
leyenda = tk.Frame(ventana, bg=BLANCO)
leyenda.place(relx=1.0, rely=1.0, x=-(MARGEN + INSET), y=-(MARGEN + INSET), anchor="se")
btn_leyenda = crear_boton(leyenda, "Leyenda  ▴", plegar_leyenda, BLANCO, TEXTO, GRIS_CAJA, F_PEQ_NEGRITA, padx=6, pady=2, anchor="w")
btn_leyenda.pack(fill="x")
cuerpo_leyenda = tk.Frame(leyenda, bg=BLANCO)       # empieza plegada
crear_leyenda()

# al cambiar de tamaño cualquier tarjeta, se redibuja su fondo redondeado
for panel in (tarjeta, leyenda, zoom):
    panel.bind("<Configure>", lambda e: dibujar_paneles())

ventana.bind("<Configure>", lambda e: ajustar_alto() if e.widget is ventana else None)
ventana.bind("<Return>", calcular)          # tecla Intro = calcular
for evento in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
    ventana.bind_all(evento, rueda)         # rueda del ratón

# estado inicial
actualizar_segmentos()
mostrar_placeholder()
actualizar_resumen()
ventana.after(150, encuadrar)       # encuadra el mapa cuando la ventana ya tiene tamaño

ventana.mainloop()      # arranca la app
