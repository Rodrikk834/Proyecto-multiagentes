import json
import time
from bisect import bisect_left
from collections import deque
from dataclasses import dataclass
from itertools import accumulate
from math import atan2, cos, dist, pi, sin
from random import Random

import agentpy as ap
from websockets.sync.client import connect

TODO_ROJO = "Todo rojo"


def recorrido(*puntos):
    celdas = [puntos[0]]
    for (x, y), (xf, yf) in zip(puntos, puntos[1:]):
        assert (x == xf) != (y == yf)
        dx = (xf > x) - (xf < x)
        dy = (yf > y) - (yf < y)
        while (x, y) != (xf, yf):
            x, y = x + dx, y + dy
            celdas.append((x, y))
    return tuple(celdas)


class Geometria:
    def __init__(self, nombre, dimensiones, zona, rutas_por_via):
        self.nombre = nombre
        self.dimensiones = dimensiones
        self.zona = frozenset(zona)
        self.vias = tuple(rutas_por_via)
        self.rutas_por_via = {via: tuple(rutas) for via, rutas in rutas_por_via.items()}
        self.rutas = {}
        self.via_por_ruta = {}
        self.alto = {}
        self.detectores = {}
        ancho, alto = dimensiones
        entradas = {}

        for via, rutas in rutas_por_via.items():
            detectores = {}
            for nombre_ruta, ruta in rutas.items():
                assert nombre_ruta not in self.rutas and len(ruta) == len(set(ruta))
                assert all(0 <= x < ancho and 0 <= y < alto for x, y in ruta)
                for x, y in (ruta[0], ruta[-1]):
                    assert x in (0, ancho - 1) or y in (0, alto - 1)
                interior = [i for i, celda in enumerate(ruta) if celda in self.zona]
                assert interior and 0 < interior[0] <= interior[-1] < len(ruta) - 1
                assert interior == list(range(interior[0], interior[-1] + 1))
                detector = ruta[interior[0] - 1]
                entrada = ruta[:interior[0]]
                assert entradas.setdefault(detector, (via, entrada)) == (via, entrada)
                detectores[detector] = ruta[interior[0]]
                self.rutas[nombre_ruta] = ruta
                self.via_por_ruta[nombre_ruta] = via
                self.alto[nombre_ruta] = interior[0]
            self.detectores[via] = detectores

        celdas_entrada = set()
        for _, entrada in entradas.values():
            assert celdas_entrada.isdisjoint(entrada)
            celdas_entrada.update(entrada)

        for nombre_ruta, ruta in self.rutas.items():
            salida = set(ruta[self.alto[nombre_ruta]:]) - self.zona
            assert celdas_entrada.isdisjoint(salida)

        self.calles = frozenset(celda for ruta in self.rutas.values() for celda in ruta)
        self.salidas = tuple(dict.fromkeys(ruta[-2:] for ruta in self.rutas.values()))


GARZA_SADA = Geometria(
    "Garza Sada Sur × Luis Elizondo",
    (13, 13),
    {(6, 6)},
    {
        "Luis Elizondo": {
            "Luis Elizondo hacia el poniente": recorrido((12, 6), (0, 6)),
            "Luis Elizondo gira hacia Garza Sada norte": recorrido((12, 6), (6, 6), (6, 0)),
        },
        "Garza Sada": {
            "Garza Sada Sur hacia el norte": recorrido((6, 12), (6, 0)),
            "Garza Sada gira a Luis Elizondo hacia el poniente": recorrido((6, 12), (6, 6), (0, 6)),
        },
    },
)

ahuehuetes = ((1, 0), (1, 2), (4, 2), (4, 4), (8, 4))
nogales_entrada = ((17, 0), (17, 1), (15, 1), (15, 3), (13, 3))
nogales_salida = ((15, 4), (17, 4), (17, 3), (19, 3), (19, 0))

GARCIA_ROEL = Geometria(
    "Fernando García Roel × Nogales y Ahuehuetes",
    (23, 15),
    {(x, y) for x in range(7, 16) for y in range(5, 8)},
    {
        "García Roel oriente": {
            "Oriente → poniente": recorrido((22, 6), (0, 6)),
            "Oriente → Nogales": recorrido((22, 6), (15, 6), *nogales_salida),
        },
        "García Roel poniente": {
            "Poniente → oriente": recorrido((0, 7), (22, 7)),
            "Poniente → Nogales": recorrido((0, 7), (15, 7), *nogales_salida),
        },
        "Ahuehuetes": {
            "Ahuehuetes → poniente": recorrido(*ahuehuetes, (8, 6), (0, 6)),
            "Ahuehuetes → oriente": recorrido(*ahuehuetes, (8, 7), (22, 7)),
        },
        "Nogales": {
            "Nogales: derecha hacia García Roel poniente": recorrido(*nogales_entrada, (13, 6), (0, 6)),
            "Nogales: izquierda hacia García Roel oriente": recorrido(*nogales_entrada, (13, 7), (22, 7)),
        },
    },
)

JUNCO_ELIZONDO = Geometria(
    "Junco de la Vega × Luis Elizondo",
    (17, 17),
    {(11, 8)},
    {
        "Luis Elizondo": {
            "Elizondo → salida Elizondo": recorrido((16, 8), (0, 8)),
            "Elizondo → salida Junco": recorrido((16, 8), (5, 8), (5, 16)),
        },
        "Junco de la Vega": {
            "Junco → salida Elizondo": recorrido((11, 0), (11, 8), (0, 8)),
            "Junco → salida Junco": recorrido((11, 0), (11, 8), (5, 8), (5, 16)),
        },
    },
)

JUNCO_GARCIA_ROEL = Geometria(
    "Junco de la Vega × Fernando García Roel",
    (25, 25),
    {(x, y) for x in range(9, 16) for y in range(9, 16)},
    {
        "García Roel oriente": {
            "García Roel oriente → poniente": recorrido((24, 11), (0, 11)),
        },
        "García Roel poniente": {
            "García Roel → derecha a Junco": recorrido((0, 13), (11, 13), (11, 24)),
            "García Roel poniente → oriente": recorrido((0, 13), (24, 13)),
        },
        "Junco de la Vega": {
            "Junco → conexión inferior": recorrido((0, 7), (9, 7), (9, 24)),
        },
        "Lirios": {
            "Lirios → salida inferior": recorrido((12, 0), (12, 24)),
        },
        "Cipreses": {
            "Cipreses → salida inferior": recorrido((24, 5), (16, 5), (16, 9), (9, 9), (9, 24)),
        },
    },
)

GLORIETA = Geometria(
    "Glorieta × Fernando García Roel",
    (25, 25),
    {(x, y) for x in range(8, 17) for y in range(8, 17)},
    {
        "Acceso norte": {
            "Norte → poniente": recorrido((11, 0), (11, 8), (16, 8), (16, 13), (24, 13)),
        },
        "Acceso oriente": {
            "Oriente → sur": recorrido((24, 11), (16, 11), (16, 16), (13, 16), (13, 24)),
        },
        "Acceso sur": {
            "Sur → oriente": recorrido((15, 24), (15, 16), (8, 16), (8, 15), (0, 15)),
        },
        "Acceso poniente": {
            "Poniente → norte": recorrido((0, 17), (8, 17), (8, 8), (13, 8), (13, 0)),
        },
    },
)

CRUCES = {
    "Garza Sada": GARZA_SADA,
    "García Roel": GARCIA_ROEL,
    "Junco de la Vega": JUNCO_ELIZONDO,
    "Junco García Roel": JUNCO_GARCIA_ROEL,
    "Glorieta": GLORIETA,
}


class Detector:
    def __init__(self, posicion, ventana):
        self.posicion = posicion
        self.ventana = deque(maxlen=ventana)
        self.detectados = set()
        self.pasos_ocupados = 0
        self.pasos_observados = 0

    def observar(self, numero):
        ocupado = numero is not None
        nuevo = ocupado and numero not in self.detectados
        if nuevo:
            self.detectados.add(numero)
        self.pasos_ocupados += int(ocupado)
        self.pasos_observados += 1
        self.ventana.append((int(nuevo), int(ocupado)))

    def mediciones(self, reciente=False):
        if reciente:
            n = sum(n for n, _ in self.ventana)
            ocupados = sum(o for _, o in self.ventana)
            t = len(self.ventana)
        else:
            n = len(self.detectados)
            ocupados = self.pasos_ocupados
            t = self.pasos_observados
        return {
            "N": n,
            "T": t,
            "volumen": n / t if t else 0,
            "ocupacion": ocupados / t if t else 0,
        }


class Vehiculo(ap.Agent):
    def setup(self, numero, nombre_ruta):
        self.numero = numero
        self.tiempo_espera = 0
        self.velocidad_maxima = self.model.random.uniform(0.5, 1.0)
        self.avance_acumulado = 0.0
        self.asignar_ruta(nombre_ruta, self.model)

    def asignar_ruta(self, nombre_ruta, cruce):
        self.cruce = cruce
        self.nombre_ruta = nombre_ruta
        geometria = cruce.geometria
        self.ruta = geometria.rutas[nombre_ruta]
        self.via = geometria.via_por_ruta[nombre_ruta]
        self.alto = geometria.alto[nombre_ruta]
        self.indice = 0
        self.velocidad = 0
        self.avance_acumulado = 0.0
        self.estado = "esperando"

    @property
    def posicion(self):
        return self.cruce.cuadricula.positions[self]

    @property
    def direccion(self):
        tramo = min(self.indice, len(self.ruta) - 2)
        x1, y1 = self.ruta[tramo]
        x2, y2 = self.ruta[tramo + 1]
        return x2 - x1, y2 - y1

    def avanzar(self, ocupadas, reservadas, controlador):
        self.velocidad = 0
        if self.indice == len(self.ruta) - 1:
            if self.cruce.puede_salir(self):
                self.estado = "terminado"
            else:
                self.estado = "esperando"
                self.tiempo_espera += 1
            return

        destino = self.ruta[self.indice + 1]
        if self.indice + 1 == self.alto and not controlador.permite(self.via):
            self.estado = "detenido"
            self.tiempo_espera += 1
            return

        if destino in ocupadas or destino in reservadas:
            self.estado = "esperando"
            self.tiempo_espera += 1
            return

        self.avance_acumulado += self.velocidad_maxima
        if self.avance_acumulado < 1:
            self.estado = "avanzando"
            return

        self.cruce.cuadricula.move_to(self, destino)
        self.indice += 1
        self.avance_acumulado -= 1
        reservadas.add(destino)
        self.velocidad = 1
        self.estado = "avanzando"


def prioridad(fila, ocupacion, peso_ocupacion):
    return fila + peso_ocupacion * ocupacion


class Controlador(ap.Agent):
    def setup(self, modo):
        self.modo = modo
        self.vias = self.model.geometria.vias
        self.via = self.vias[0]
        self.plan = None
        self.fase = "verde"
        self.tiempo = 0
        self.motivo = "Inicio"
        self.espera_en_rojo = dict.fromkeys(self.vias, 0)

    def iniciar_q(self, tabla, entrenar, epsilon, semilla):
        self.tabla_q = tabla
        self.entrenar = entrenar
        self.epsilon = epsilon
        self.azar_q = Random(semilla)
        self.anterior = None
        self.retorno = 0.0
        self.descuento = 1.0

    def observar_recompensa(self, puntos):
        if self.anterior is not None and self.entrenar:
            self.retorno += self.descuento * puntos
            self.descuento *= 0.97

    def actualizar_q(self, valor_futuro):
        if self.anterior is not None and self.entrenar:
            previo = self.tabla_q.get(self.anterior, 0.0)
            objetivo = self.retorno + self.descuento * valor_futuro
            self.tabla_q[self.anterior] = previo + 0.15 * (objetivo - previo)
        self.retorno = 0.0
        self.descuento = 1.0

    def planificar(self, filas):
        cantidad = len(self.vias)
        libre = self.p.ciclo - cantidad * (self.p.amarillo + self.p.seguridad + self.p.verde_min)
        assert libre >= 0
        pesos = [1] * cantidad
        demanda = tuple(filas[v] for v in self.vias)
        if self.modo == "Heuristico" and sum(demanda):
            pesos = demanda
        elif self.modo == "Q-learning":
            estado = tuple(min(2, (q + 2) // 3) for q in demanda)
            acciones = range(cantidad + 1)
            valores = [self.tabla_q.get((estado, a), 0.0) for a in acciones]
            self.actualizar_q(max(valores))
            accion = max(acciones, key=valores.__getitem__)
            if self.entrenar and self.azar_q.random() < self.epsilon:
                accion = self.azar_q.choice(acciones)
            self.anterior = (estado, accion)
            if accion:
                pesos[accion - 1] = 3
        total = sum(pesos)
        extras = [libre * p // total for p in pesos]
        orden = sorted(range(cantidad), key=lambda i: libre * pesos[i] % total, reverse=True)
        for i in orden[:libre - sum(extras)]:
            extras[i] += 1
        self.plan = [self.p.verde_min + e for e in extras]

    @property
    def via_verde(self):
        return self.via if self.fase == "verde" else TODO_ROJO

    def permite(self, via):
        return self.fase == "verde" and self.via == via

    def decidir(self, filas, prioridades, cruce_ocupado):
        if self.plan is None:
            self.planificar(filas)
        indice = self.vias.index(self.via)
        if self.fase == "verde" and self.tiempo >= self.plan[indice]:
            self.fase = "amarillo"
        elif self.fase == "amarillo" and self.tiempo >= self.p.amarillo:
            self.fase = "todo_rojo"
        elif self.fase == "todo_rojo" and self.tiempo >= self.p.seguridad:
            indice = (indice + 1) % len(self.vias)
            if indice == 0:
                self.planificar(filas)
            self.via = self.vias[indice]
            self.fase = "verde"
        else:
            return
        self.tiempo = 0
        self.motivo = self.fase

    def avanzar_tiempo(self):
        self.tiempo += 1


class Cruce(ap.Model):
    def setup(self):
        self.geometria = self.p.geometria
        self.cuadricula = ap.Grid(self, self.geometria.dimensiones)
        self.controlador = Controlador(self, modo=self.p.modo)
        self.detectores = {
            via: [Detector(posicion, self.p.ventana) for posicion in posiciones]
            for via, posiciones in self.geometria.detectores.items()
        }
        self.pendientes = {ruta[0]: deque() for ruta in self.geometria.rutas.values()}
        self.filas = dict.fromkeys(self.geometria.vias, 0)
        self.prioridades = dict.fromkeys(self.geometria.vias, 0.0)
        self.historial = []
        self.creados = self.cruzaron = self.espera_total = self.demanda_total = 0
        self.suma_filas = 0
        self.despejes = 0
        self.castigo_paso = 0.0
        self.pasaron_en_paso = 0
        self.verdes = dict.fromkeys(self.geometria.vias, 0)

    def puede_salir(self, vehiculo):
        return True

    def registrar_salida(self, vehiculo):
        pass

    def recibir_del_enlace(self):
        pass

    def crear_vehiculo(self, ruta, numero=None, transferido=None):
        entrada = self.geometria.rutas[ruta][0]
        if entrada in self.cuadricula.positions.values():
            return False
        if transferido is None:
            agente = Vehiculo(self, numero=numero, nombre_ruta=ruta)
        else:
            agente = transferido
            agente.asignar_ruta(ruta, self)
        self.cuadricula.add_agents([agente], [entrada])
        self.creados += 1
        return True

    def step(self):
        self.pasaron_en_paso = 0
        self.despejes = 0

        for _, ruta, numero in self.p.llegadas.get(self.t, ()):
            self.pendientes[self.geometria.rutas[ruta][0]].append((ruta, numero))
            self.demanda_total += 1

        for cola in self.pendientes.values():
            if cola and self.crear_vehiculo(*cola[0]):
                cola.popleft()

        ocupadas = set(self.cuadricula.positions.values())
        self.controlador.decidir(
            self.filas,
            self.prioridades,
            bool(self.geometria.zona & ocupadas),
        )

        reservadas = set()
        vehiculos = list(self.cuadricula.positions)
        self.random.shuffle(vehiculos)

        for vehiculo in vehiculos:
            indice_previo = vehiculo.indice
            vehiculo.avanzar(ocupadas, reservadas, self.controlador)
            ruta = self.geometria.rutas[vehiculo.nombre_ruta]

            if ruta[indice_previo] in self.geometria.zona and vehiculo.posicion not in self.geometria.zona:
                self.despejes += 1

            if indice_previo == vehiculo.alto - 1 and vehiculo.indice == vehiculo.alto:
                self.pasaron_en_paso += 1

            if vehiculo.estado == "terminado":
                self.cuadricula.remove_agents([vehiculo])
                self.cruzaron += 1
                self.registrar_salida(vehiculo)
            elif vehiculo.estado in ("detenido", "esperando"):
                self.espera_total += 1

        self.recibir_del_enlace()
        self.espera_total += sum(map(len, self.pendientes.values()))
        self.controlador.avanzar_tiempo()

        if self.controlador.via_verde in self.verdes:
            self.verdes[self.controlador.via_verde] += 1

        self.filas = dict.fromkeys(self.geometria.vias, 0)
        for cola in self.pendientes.values():
            if cola:
                self.filas[self.geometria.via_por_ruta[cola[0][0]]] += len(cola)

        vehiculos_por_pos = {}
        for vehiculo in self.cuadricula.positions:
            vehiculos_por_pos[vehiculo.posicion] = vehiculo.numero
            if vehiculo.indice < vehiculo.alto and vehiculo.estado in ("detenido", "esperando"):
                self.filas[vehiculo.via] += 1

        for via, detectores in self.detectores.items():
            for detector in detectores:
                detector.observar(vehiculos_por_pos.get(detector.posicion))
            ocupacion = sum(d.mediciones(reciente=True)["ocupacion"] for d in detectores)
            self.prioridades[via] = prioridad(
                self.filas[via],
                ocupacion / len(detectores),
                self.p.peso_ocupacion,
            )

        fila = sum(self.filas.values())
        self.suma_filas += fila
        self.castigo_paso = min(fila, 10) * self.p.costo_espera

        if self.p.modo == "Q-learning":
            recompensa = self.despejes * self.p.premio_despeje - self.castigo_paso
            self.controlador.observar_recompensa(recompensa)

    def update(self):
        self.historial.append({
            "vehiculos": [
                (v.numero, v.nombre_ruta, v.posicion, v.estado)
                for v in self.cuadricula.positions
            ],
            "verde": self.controlador.via_verde,
            "amarillo": self.controlador.via if self.controlador.fase == "amarillo" else None,
            "tiempo_fase": self.controlador.tiempo,
            "motivo": self.controlador.motivo,
            "filas": self.filas.copy(),
            "prioridades": self.prioridades.copy(),
            "salidas": self.cruzaron,
            "despejes": self.despejes,
            "premio": self.despejes * self.p.premio_despeje,
            "castigo": self.castigo_paso,
            "recompensa": self.despejes * self.p.premio_despeje - self.castigo_paso,
            "pasaron_con_verde": self.pasaron_en_paso,
        })


@dataclass(frozen=True)
class Enlace:
    origen: str
    salidas: tuple
    destino: str
    entrada: tuple
    celdas: int
    ruta_recepcion: str | None = None


ENLACES = {
    "Junco hacia Luis Elizondo": Enlace(
        "Junco García Roel", ((11, 24),), "Junco de la Vega", (11, 0), 16, "Junco → salida Elizondo"
    ),
    "García Roel → Junco": Enlace(
        "García Roel", ((0, 6),), "Junco de la Vega", (11, 0), 26, "Junco → salida Elizondo"
    ),
    "Luis Elizondo": Enlace(
        "Junco de la Vega", ((0, 8),), "Garza Sada", (12, 6), 12
    ),
    "Garza Sada → Glorieta": Enlace(
        "Garza Sada", ((6, 0),), "Glorieta", (15, 24), 12, "Sur → oriente"
    ),
    "Glorieta → Junco García Roel": Enlace(
        "Glorieta", ((0, 15),), "Junco García Roel", (0, 7), 12, "Junco → conexión inferior"
    ),
    "Junco García Roel → García Roel": Enlace(
        "Junco García Roel", ((9, 24),), "García Roel", (0, 7), 12, "Poniente → oriente"
    ),
}

ENTRANTES = {enlace.destino: nombre for nombre, enlace in ENLACES.items()}
SALIENTES = {
    (enlace.origen, celda): nombre
    for nombre, enlace in ENLACES.items()
    for celda in enlace.salidas
}


class CruceConectado(Cruce):
    def __init__(self, parametros, red, nombre):
        super().__init__(parametros)
        self.red = red
        self.nombre = nombre

    def puede_salir(self, vehiculo):
        clave = SALIENTES.get((self.nombre, vehiculo.ruta[-1]))
        return clave is None or 0 not in self.red.corredores[clave]

    def registrar_salida(self, vehiculo):
        clave = SALIENTES.get((self.nombre, vehiculo.ruta[-1]))
        if clave is None:
            self.red.salidas[vehiculo.numero] = self.t
            return
        rutas = self.red.recepcion[clave]
        azar = Random(f"{self.red.semilla}/{clave}/{vehiculo.numero}")
        ruta = azar.choice(rutas)
        self.red.corredores[clave][0] = (vehiculo, ruta)
        self.red.enviados[clave] += 1

    def recibir_del_enlace(self):
        for clave, enlace in ENLACES.items():
            if enlace.destino == self.nombre:
                self.recibir_corredor(clave)

    def recibir_corredor(self, clave):
        corredor = self.red.corredores[clave]
        ultima = ENLACES[clave].celdas - 1
        if ultima in corredor:
            vehiculo, ruta = corredor[ultima]
            if self.crear_vehiculo(ruta, transferido=vehiculo):
                del corredor[ultima]
                self.demanda_total += 1
                self.red.recibidos[clave] += 1


class RedCampus:
    def __init__(self, parametros, modo, llegadas, calendario, semilla):
        self.semilla = semilla
        self.modo = modo
        self.calendario = calendario
        self.corredores = {clave: {} for clave in ENLACES}
        self.enviados = dict.fromkeys(ENLACES, 0)
        self.recibidos = dict.fromkeys(ENLACES, 0)
        self.salidas = {}
        self.espera_enlaces = 0
        self.historial = []
        self.recepcion = {}

        for clave, enlace in ENLACES.items():
            rutas = CRUCES[enlace.destino].rutas
            for celda in enlace.salidas:
                assert any(
                    ruta[-1] == celda
                    for ruta in CRUCES[enlace.origen].rutas.values()
                )
            if enlace.ruta_recepcion:
                self.recepcion[clave] = (enlace.ruta_recepcion,)
            else:
                self.recepcion[clave] = tuple(
                    ruta for ruta, celdas in rutas.items() if celdas[0] == enlace.entrada
                )
            assert self.recepcion[clave]
            assert all(rutas[ruta][0] == enlace.entrada for ruta in self.recepcion[clave])

        self.cruces = {
            nombre: CruceConectado(
                {
                    **parametros,
                    "geometria": geometria,
                    "modo": modo,
                    "llegadas": llegadas[nombre],
                    "seed": semilla + i,
                },
                self,
                nombre,
            )
            for i, (nombre, geometria) in enumerate(CRUCES.items())
        }
        self.pasos = parametros["steps"]

    def registrar(self):
        self.historial.append({
            "enlaces": {
                clave: tuple(
                    (i, vehiculo.numero)
                    for i, (vehiculo, _) in sorted(corredor.items())
                )
                for clave, corredor in self.corredores.items()
            },
            "salidas": len(self.salidas),
            "espera_enlaces": self.espera_enlaces,
        })

    def avanzar_corredores(self):
        for clave, corredor in self.corredores.items():
            ultima = ENLACES[clave].celdas - 1
            posiciones = sorted(list(corredor.keys()), reverse=True)
            for i in posiciones:
                siguiente = i + 1
                if siguiente > ultima:
                    continue
                if siguiente not in corredor:
                    corredor[siguiente] = corredor.pop(i)
                else:
                    self.espera_enlaces += 1

    def ejecutar(self, tablas=None, entrenar=False, epsilon=0.0):
        for cruce in self.cruces.values():
            cruce.sim_setup()
            if self.modo == "Q-learning":
                cruce.controlador.iniciar_q(
                    tablas[cruce.nombre],
                    entrenar,
                    epsilon,
                    cruce.p.seed + 50000,
                )

        self.registrar()

        for _ in range(self.pasos):
            self.avanzar_corredores()
            for cruce in self.cruces.values():
                cruce.sim_step()
            for clave, corredor in self.corredores.items():
                ultima = ENLACES[clave].celdas - 1
                if ultima in corredor:
                    self.espera_enlaces += 1
            self.registrar()

        if self.modo == "Q-learning":
            for cruce in self.cruces.values():
                cruce.controlador.actualizar_q(0.0)


PARAMETROS = {
    "steps": 540,
    "premio_despeje": 2.0,
    "costo_espera": 0.01,
    "pasos_demanda": 360,
    "seed": 12,
    "ciclo": 90,
    "verde_min": 4,
    "amarillo": 1,
    "seguridad": 2,
    "espera_rojo_prioritaria": 28,
    "ventana": 10,
    "peso_ocupacion": 1.0,
    "margen": 1.0,
}

ESCALA = 50

AFOROS = {
    "Glorieta": (1771, 2287, 2372),
    "Junco García Roel": (1777, 1955, 2051),
    "García Roel": (2086, 1380, 1415),
}

ESCENARIOS = {
    "Mañana": (0.09, 0.09),
    "Mediodía": (0.24, 0.24),
    "Tarde": (0.08, 0.42),
}

AFOROS_VIA = {
    "Glorieta": {
        "Acceso norte": (454, 512, 516),
        "Acceso oriente": (305, 571, 493),
        "Acceso sur": (464, 585, 641),
        "Acceso poniente": (548, 619, 722),
    },
    "Junco García Roel": {
        "García Roel poniente": (854, 729, 968),
        "García Roel oriente": (369, 454, 444),
        "Junco de la Vega": (384 + 170, 461 + 311, 381 + 258),
    },
    "García Roel": {
        "Ahuehuetes": (82, 179, 204),
        "Nogales": (84, 79, 119),
        "García Roel oriente": (810, 553, 437),
        "García Roel poniente": (1110, 569, 655),
    },
}

MODOS = ("Fijo", "Heuristico", "Q-learning")


def cuotas_por_via(escenario):
    periodo = list(ESCENARIOS).index(escenario)
    cuotas = {}
    for cruce, vias in AFOROS_VIA.items():
        datos = {v: serie[periodo] for v, serie in vias.items()}
        assert sum(datos.values()) == AFOROS[cruce][periodo]
        base = {v: x // ESCALA for v, x in datos.items()}
        faltan = round(sum(datos.values()) / ESCALA) - sum(base.values())
        for v in sorted(datos, key=lambda v: datos[v] % ESCALA, reverse=True)[:faltan]:
            base[v] += 1
        cuotas.update({(cruce, v): cantidad for v, cantidad in base.items()})
    return cuotas


def generar_llegadas(geometria, probabilidades, pasos, semilla):
    azar = Random(semilla)
    llegadas = {}
    for t in range(1, pasos + 1):
        grupo = []
        for via, probabilidad in zip(geometria.vias, probabilidades):
            if azar.random() < probabilidad:
                grupo.append((via, azar.choice(geometria.rutas_por_via[via])))
        if grupo:
            llegadas[t] = tuple(grupo)
    return llegadas


def calendario_red(escenario, semilla):
    secundaria, principal = ESCENARIOS[escenario]
    objetivos = cuotas_por_via(escenario)
    pasos = PARAMETROS["pasos_demanda"]
    principal *= 90 / pasos
    secundaria *= 90 / pasos

    def construir(cupos):
        calendario = {}
        llegadas = {n: {} for n in CRUCES}
        for i, (nombre, geo) in enumerate(CRUCES.items()):
            entrada = ENLACES[ENTRANTES[nombre]].entrada
            azar = Random(semilla + 13 * i)
            if nombre in AFOROS_VIA:
                eventos = []
                for via in AFOROS_VIA[nombre]:
                    for _ in range(cupos[nombre, via]):
                        ruta = azar.choice(geo.rutas_por_via[via])
                        eventos.append((azar.randint(1, pasos), via, ruta))
            elif nombre == "Garza Sada":
                via = "Garza Sada"
                cantidad = max(1, round(pasos * secundaria))
                eventos = [
                    (t, via, azar.choice(geo.rutas_por_via[via]))
                    for t in sorted(azar.sample(range(1, pasos + 1), cantidad))
                ]
            else:
                probs = (principal,) + (secundaria,) * (len(geo.vias) - 1)
                grupos = generar_llegadas(geo, probs, pasos, semilla + 13 * i)
                eventos = [
                    (t, v, r)
                    for t, grupo in grupos.items()
                    for v, r in grupo
                    if geo.rutas[r][0] != entrada
                ]
            for t, via, ruta in sorted(eventos, key=lambda evento: evento[0]):
                numero = len(calendario) + 1
                calendario[numero] = (t, nombre, ruta)
                llegadas[nombre].setdefault(t, []).append((via, ruta, numero))
        return llegadas, calendario

    cupos = objetivos.copy()
    mejor_error = float("inf")
    for _ in range(3):
        llegadas, calendario = construir(cupos)
        piloto = RedCampus(PARAMETROS, "Fijo", llegadas, calendario, semilla)
        piloto.ejecutar()
        recibidos = dict.fromkeys(objetivos, 0)
        for n in AFOROS_VIA:
            clave = ENTRANTES[n]
            ruta = ENLACES[clave].ruta_recepcion
            via = CRUCES[n].via_por_ruta[ruta]
            recibidos[n, via] = piloto.recibidos[clave]
        error = sum(abs(cupos[n] + recibidos[n] - objetivos[n]) for n in objetivos)
        if error < mejor_error:
            mejor_error = error
            mejor = llegadas, calendario
        if error == 0:
            break
        cupos = {n: max(0, objetivos[n] - recibidos[n]) for n in objetivos}
    return mejor


G = (315, 665)
J = (808, 250)
N = (1165, 177)
L = (1410, 853)
S = (765, 1405)


def recorrido_visual(trazo, cantidad):
    distancias = [0, *accumulate(dist(a, b) for a, b in zip(trazo, trazo[1:]))]
    puntos = []
    for i in range(cantidad):
        d = distancias[-1] * i / (cantidad - 1)
        k = min(len(trazo) - 1, max(1, bisect_left(distancias, d)))
        denom = distancias[k] - distancias[k - 1]
        f = (d - distancias[k - 1]) / denom if denom else 0.0
        puntos.append(tuple(a + f * (b - a) for a, b in zip(trazo[k - 1], trazo[k])))
    return puntos


def arco(inicio, fin):
    a, b = [atan2(y - G[1], x - G[0]) for x, y in (inicio, fin)]
    vuelta = (a - b) % (2 * pi)
    return [(G[0] + 48 * cos(a - vuelta * i / 35), G[1] + 48 * sin(a - vuelta * i / 35)) for i in range(36)]


def ruta_glorieta(entrada, salida):
    accesos = {"norte": (209, 491), "oriente": (434, 574), "sur": (422, 811), "poniente": (173, 777)}
    salidas = {"norte": (232, 480), "oriente": (445, 589), "sur": (399, 823), "poniente": (162, 763)}
    a, b = accesos[entrada], salidas[salida]
    return [a, *arco(a, b), b]


def datos_campus(redes, escenario, modo):
    red = redes[escenario, modo]
    rutas = {
        "Glorieta": {r: ruta_glorieta(*r.lower().split(" → ")) for r in CRUCES["Glorieta"].rutas},
        "García Roel": {
            "Oriente → poniente": [(1440, 155), (1260, 151), (1160, 168), (1040, 193)],
            "Poniente → oriente": [(1043, 207), (1166, 181), (1260, 165), (1440, 169)],
            "Oriente → Nogales": [(1440, 155), (1260, 151), (1179, 164), (1274, 62)],
            "Poniente → Nogales": [(1043, 207), (1166, 181), (1180, 160), (1274, 62)],
            "Ahuehuetes → poniente": [(1040, 52), (1150, 164), (1140, 173), (1040, 193)],
            "Ahuehuetes → oriente": [(1040, 52), (1150, 164), (1166, 181), (1260, 165), (1440, 169)],
            "Nogales: derecha hacia García Roel poniente": [(1262, 53), (1164, 161), (1152, 170), (1040, 193)],
            "Nogales: izquierda hacia García Roel oriente": [(1262, 53), (1164, 161), (1166, 181), (1260, 165), (1440, 169)],
        },
        "Junco García Roel": {
            "García Roel oriente → poniente": [(925, 217), (805, 241), (714, 316)],
            "García Roel → derecha a Junco": [(722, 328), (806, 258), (816, 260), (908, 351)],
            "García Roel poniente → oriente": [(722, 328), (813, 256), (927, 231)],
            "Junco → conexión inferior": [(722, 328), (813, 256), (927, 231)],
            "Lirios → salida inferior": [(690, 128), (807, 250), (908, 351)],
            "Cipreses → salida inferior": [(909, 340), (813, 244), (698, 119)],
        },
        "Junco de la Vega": {
            "Elizondo → salida Elizondo": [(1560, 730), L, (1300, 946)],
            "Elizondo → salida Junco": [(1560, 730), L, (1305, 938), (1390, 1030)],
            "Junco → salida Elizondo": [(1299, 750), (1398, 854), (1397, 864), (1300, 946)],
            "Junco → salida Junco": [(1299, 750), (1398, 854), (1305, 938), (1390, 1030)],
        },
        "Garza Sada": {
            "Garza Sada Sur hacia el norte": [(851, 1530), (782, 1400), (698, 1254)],
            "Garza Sada gira a Luis Elizondo hacia el poniente": [(851, 1530), (782, 1400), (733, 1419), (649, 1490)],
            "Luis Elizondo hacia el poniente": [(900, 1292), (782, 1391), (733, 1419), (649, 1490)],
            "Luis Elizondo gira hacia Garza Sada norte": [(900, 1292), (791, 1383), (778, 1388), (698, 1254)],
        },
    }
    enlaces = {
        "Junco hacia Luis Elizondo": [(908, 351), (1299, 750)],
        "Garza Sada → Glorieta": [(698, 1254), (422, 811)],
        "Glorieta → Junco García Roel": [(445, 589), (722, 328)],
        "Junco García Roel → García Roel": [(927, 231), (1043, 207)],
        "García Roel → Junco": [(1040, 193), (925, 217), (811, 242), (810, 252), (908, 351), (1299, 750)],
        "Luis Elizondo": [(1300, 946), (900, 1292)],
    }

    posiciones = {}
    senales = []
    for nombre, geo in CRUCES.items():
        for via, nombres in geo.rutas_por_via.items():
            for i, r in enumerate(nombres):
                trazo = rutas[nombre][r]
                pts = recorrido_visual(trazo, len(geo.rutas[r]))
                posiciones[nombre, r] = dict(zip(geo.rutas[r], pts))
                if i == 0:
                    alto = geo.alto[r]
                    senales.append((nombre, via, pts[alto - 1], pts[alto]))

    corredores = {}
    for clave, trazo in enlaces.items():
        cantidad = ENLACES[clave].celdas
        pts = recorrido_visual(trazo, cantidad + 2)
        corredores[clave] = pts[1:-1]

    cuadros = []
    for t, foto in enumerate(red.historial):
        autos, verdes, amarillos = [], {}, {}
        for nombre, cruce in red.cruces.items():
            cuadro = cruce.historial[t]
            amarillos[nombre] = cuadro["amarillo"]
            verdes[nombre] = cuadro["verde"]
            autos.extend(
                (num, *posiciones[nombre, r][celda], estado)
                for num, r, celda, estado in cuadro["vehiculos"]
            )
        for clave, grupo in foto["enlaces"].items():
            autos.extend((num, *corredores[clave][i], "en tránsito") for i, num in grupo)
        cuadros.append({"autos": autos, "verdes": verdes, "amarillos": amarillos, "salidas": foto["salidas"]})

    return {"cuadros": cuadros, "senales": senales}


def construir_prueba(prueba_id, datos, paso):
    foto = datos["cuadros"][paso]
    carros = [
        {
            "id": int(num),
            "x": round(x, 3),
            "y": round(y, 3),
            "estado": estado,
        }
        for num, x, y, estado in foto["autos"]
    ]
    semaforos = []
    for cruce, via, a, b in datos["senales"]:
        if foto["verdes"][cruce] == via:
            estado = "verde"
        elif foto["amarillos"][cruce] == via:
            estado = "amarillo"
        else:
            estado = "rojo"
        semaforos.append({
            "cruce": cruce,
            "via": via,
            "x": round((a[0] + b[0]) / 2, 3),
            "y": round((a[1] + b[1]) / 2, 3),
            "estado": estado,
        })
    return {
        "prueba": prueba_id,
        "paso": paso,
        "carros": carros,
        "semaforos": semaforos,
    }


def ejecutar_simulaciones():
    print("Entrenando Q-learning (300 episodios)...")
    tablas_q = {nombre: {} for nombre in CRUCES}
    episodios = 300
    lista_escenarios = list(ESCENARIOS)

    for episodio in range(episodios):
        escenario = lista_escenarios[episodio % len(ESCENARIOS)]
        semilla = 1000 + episodio
        llegadas, calendario = calendario_red(escenario, semilla)
        red = RedCampus(PARAMETROS, "Q-learning", llegadas, calendario, semilla)
        epsilon = 0.8 - 0.75 * episodio / (episodios - 1)
        red.ejecutar(tablas_q, entrenar=True, epsilon=epsilon)

    print("Ejecutando escenarios...")
    redes = {}
    for i, escenario in enumerate(ESCENARIOS):
        semilla = PARAMETROS["seed"] + i
        llegadas, calendario = calendario_red(escenario, semilla)
        for modo in MODOS:
            red = RedCampus(PARAMETROS, modo, llegadas, calendario, semilla)
            red.ejecutar(tablas_q)
            redes[escenario, modo] = red

    return redes


def enviar_simulacion(redes, url="ws://localhost:8765", escenario="Tarde", intervalo=0.2):
    pruebas = [
        (1, datos_campus(redes, escenario, "Fijo")),
        (2, datos_campus(redes, escenario, "Heuristico")),
        (3, datos_campus(redes, escenario, "Q-learning")),
    ]
    total_pasos = len(pruebas[0][1]["cuadros"])

    print(f"Conectando a {url} ({escenario}, {total_pasos} pasos)...")
    input("Escribe cualquier cosa para comenzar la prueba")
    with connect(url) as ws:
        for paso in range(total_pasos):
            paquete = [
                construir_prueba(prueba_id, datos, paso)
                for prueba_id, datos in pruebas
            ]
            ws.send(json.dumps(paquete, ensure_ascii=False))
            time.sleep(intervalo)
    print("Simulación enviada.")


if __name__ == "__main__":
    redes_simuladas = ejecutar_simulaciones()
    enviar_simulacion(
        redes_simuladas,
        url="ws://localhost:8765",
        escenario="Tarde",
        intervalo=0.2,
    )