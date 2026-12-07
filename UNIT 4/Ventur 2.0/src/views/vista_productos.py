"""Vista del módulo de Productos (capa Vista del MVC de Ventur 2.0).

Muestra el catálogo en una tabla con búsqueda por código, nombre, marca o
proveedor, filtro por marca, filtro de activos / dados de baja y paginación
con el botón "ver más". Desde aquí se crea, edita, da de baja o reactiva un
producto, pero la vista no toca la base de datos: todo lo pide al controlador
mediante las funciones (callbacks) que recibe en su constructor.
"""

import flet as ft

from models.productos import AGOTADO, DISPONIBLE, STOCK_BAJO

from . import tabla, tema
from .componentes import boton, campo, opciones_selector, pildora, selector, texto
from .tabla import Columna
from .vista_base import VistaBase

# Valor "sin filtro" del selector de marcas.
TODAS = "todas"
# Valores del selector de estado: productos vigentes o dados de baja.
ACTIVOS = "activos"
BAJAS = "bajas"

# Para cada estado de existencia: (etiqueta, color de fondo, color de texto, color de acento
# de la fila). Solo "Disponible" no lleva acento.
_ESTADOS = {
    DISPONIBLE: ("Disponible", tema.OK_FONDO, tema.OK_TEXTO, None),
    STOCK_BAJO: ("Stock bajo", tema.AVISO_FONDO, tema.AVISO_TEXTO, tema.AVISO_BORDE),
    AGOTADO: ("Agotado", tema.ERROR_FONDO, tema.ERROR_TEXTO, tema.ROJO),
}

# Columnas de la tabla: nombre, peso relativo del ancho y alineación. Las columnas con
# en_vertical=False se ocultan en pantallas verticales (modo compacto).
_COLUMNAS = [
    Columna("Código", 2, en_vertical=False),
    Columna("Producto", 4),
    Columna("Marca", 2, en_vertical=False),
    Columna("Precio venta", 2, "der"),
    Columna("Existencia", 2, "centro"),
    Columna("Estado", 2, en_vertical=False),
    Columna("Acciones", 4, "centro"),
]


class VistaProductos(VistaBase):
    """Clase hija de VistaBase (HERENCIA).

    Reutiliza el encabezado y la tarjeta de VistaBase y llena self.cuerpo con la
    barra de búsqueda, la tabla de productos y el resumen inferior. Sobrescribe
    refrescar() (POLIMORFISMO) para recargar marcas y productos.
    """

    def __init__(self, modulo, al_volver, al_buscar, al_marcas, al_nuevo, al_editar,
                 al_cambiar_activo):
        """Construye la pantalla de productos y la llena con los datos actuales.

        Args:
            modulo: datos del módulo (título y descripción del encabezado).
            al_volver: función que regresa al panel principal.
            al_buscar: función (texto, id_marca o None, activos) que devuelve la lista
                de productos que cumplen la búsqueda.
            al_marcas: función que devuelve las marcas disponibles para el selector.
            al_nuevo: función que abre el formulario de producto nuevo.
            al_editar: función que recibe un producto y abre su edición.
            al_cambiar_activo: función que recibe un producto y lo da de baja o lo
                reactiva, según su estado actual.
        """
        super().__init__(modulo, al_volver)
        self._al_buscar = al_buscar
        self._al_marcas = al_marcas
        self._al_editar = al_editar
        self._al_cambiar_activo = al_cambiar_activo
        # Cantidad máxima de filas visibles; crece con cada clic en "ver más".
        self._limite = tabla.PAGINA
        # Selector para alternar entre productos activos y dados de baja.
        self._estado = selector([(ACTIVOS, "Activos"), (BAJAS, "Dados de baja")], ACTIVOS,
                                lambda e: self._nueva_busqueda(), ancho=190)

        # Campo de búsqueda: cada cambio de texto reinicia la búsqueda.
        self._busqueda = campo("Ej. 7500000000011, Camisa, Hilos Ana", buscador=True,
                               expand=True, al_cambiar=lambda e: self._nueva_busqueda())
        # Selector para filtrar por marca.
        self._marca = selector(self._opciones_marca(), TODAS, lambda e: self._nueva_busqueda(),
                               ancho=260)
        # Contenedor con scroll donde se dibujan las filas de la tabla.
        self._filas = tabla.cuerpo_con_scroll()
        # Texto inferior con el conteo de productos o el mensaje de lista vacía.
        self._resumen = texto("", 15, color=tema.TINTA_SUAVE)

        # Zona superior: título de la búsqueda y controles de filtro.
        superior = ft.Column(
            [
                texto("Buscar por código, nombre, marca o proveedor", 16, True),
                *self._filas_busqueda(boton("Nuevo producto", lambda e: al_nuevo(),
                                            ancho=200, alto=48)),
            ],
            spacing=8,
        )
        # Se arma el cuerpo de la tarjeta: búsqueda arriba, tabla al centro y resumen abajo.
        self.cuerpo.controls = [
            ft.Container(content=superior, padding=ft.Padding.only(left=24, right=24, top=24, bottom=20)),
            ft.Container(
                content=ft.Column([tabla.encabezado(_COLUMNAS), self._filas], spacing=0,
                                  expand=True, horizontal_alignment=ft.CrossAxisAlignment.STRETCH),
                padding=ft.Padding.symmetric(horizontal=24, vertical=0),
                expand=True,
            ),
            ft.Container(content=self._resumen,
                         padding=ft.Padding.only(left=24, right=24, top=14, bottom=24)),
        ]
        self._llenar()

    def _filas_busqueda(self, nuevo):
        """Acomoda los controles de búsqueda según el tamaño de pantalla.

        En modo compacto usa dos renglones; en pantalla normal, uno solo.

        Args:
            nuevo: botón "Nuevo producto" que se incluye junto a los filtros.

        Returns:
            Lista de ft.Row lista para insertarse en la zona superior.
        """
        fila = dict(spacing=16, vertical_alignment=ft.CrossAxisAlignment.CENTER)
        if tema.compacto():
            return [ft.Row([self._busqueda, nuevo], **fila),
                    ft.Row([self._marca, self._estado], **fila)]
        return [ft.Row([self._busqueda, self._marca, self._estado, nuevo], **fila)]

    def refrescar(self):
        """POLIMORFISMO: sobrescribe VistaBase.refrescar().

        Recarga las marcas del selector (por si se agregó o borró alguna) y vuelve a
        dibujar la tabla. Si la marca elegida ya no existe, regresa a "todas".
        """
        opciones = self._opciones_marca()
        self._marca.options = opciones_selector(opciones)
        if self._marca.value not in [clave for clave, _ in opciones]:
            self._marca.value = TODAS
        self._llenar()

    def _opciones_marca(self):
        """Devuelve las opciones del selector: "Todas las marcas" más cada marca registrada."""
        return [(TODAS, "Todas las marcas")] + [(str(m.id), m.nombre) for m in self._al_marcas()]

    def _fila(self, indice, p):
        """Construye la fila de la tabla para un producto.

        Args:
            indice: posición de la fila (sirve para alternar el color de fondo).
            p: producto a mostrar.

        Returns:
            La fila armada con código, nombre, marca, precio, existencia, estado y acciones.
            Los productos dados de baja muestran la etiqueta "De baja" y no llevan acento.
        """
        etiqueta, fondo, color, acento = _ESTADOS[p.estado]
        return tabla.fila(_COLUMNAS, [
            texto(p.codigo or "—", 14, color=tema.TINTA_SUAVE, max_lines=1,
                  overflow=ft.TextOverflow.ELLIPSIS),
            texto(p.nombre, max_lines=1, overflow=ft.TextOverflow.ELLIPSIS),
            texto(p.marca, color=tema.TINTA_SUAVE, max_lines=1,
                  overflow=ft.TextOverflow.ELLIPSIS),
            texto(tema.dinero(p.precio)),
            texto(str(p.existencia), negrita=True),
            pildora(etiqueta, fondo, color) if p.activo
            else pildora("De baja", tema.CAMPO_SOLO_LECTURA, tema.TINTA_SUAVE),
            self._acciones(p),
        ], indice, alto=56, acento=acento if p.activo else None)

    def _acciones(self, p):
        """Devuelve los botones de una fila: Editar y Baja, o Reactivar si está de baja."""
        if not p.activo:
            return boton("Reactivar", lambda e: self._al_cambiar_activo(p),
                         estilo="secundario", ancho=110, alto=32, tam=14)
        return ft.Row([
            boton("Editar", lambda e: self._al_editar(p), estilo="secundario",
                  ancho=76, alto=32, tam=14),
            boton("Baja", lambda e: self._al_cambiar_activo(p), estilo="peligro",
                  ancho=64, alto=32, tam=14),
        ], spacing=8, tight=True)

    def _nueva_busqueda(self):
        """Reinicia la paginación al cambiar un filtro o el texto, y recarga la tabla."""
        self._limite = tabla.PAGINA
        self._llenar()

    def _ver_mas(self):
        """Amplía el límite de filas visibles una página más y recarga la tabla."""
        self._limite += tabla.PAGINA
        self._llenar()

    def _llenar(self):
        """Consulta los productos con los filtros actuales y actualiza tabla y resumen.

        Pide la lista al controlador con el texto, la marca y el estado elegidos,
        pagina el resultado y escribe en el resumen el conteo o el mensaje que
        corresponda (sin productos, sin resultados o lista vacía de bajas).
        """
        marca = self._marca.value
        activos = self._estado.value != BAJAS
        productos = self._al_buscar(self._busqueda.value or "",
                                    None if marca in (None, TODAS) else int(marca), activos)
        self._filas.controls = tabla.paginar(productos, self._fila, self._limite, self._ver_mas)

        total = len(productos)
        alertas = sum(1 for p in productos if p.con_alerta)
        if total == 0:
            if not activos:
                self._resumen.value = "No hay productos dados de baja."
            elif self._busqueda.value or marca not in (None, TODAS):
                self._resumen.value = "No encontramos productos con esa búsqueda."
            else:
                self._resumen.value = "Todavía no hay productos. Toca «Nuevo producto» para agregar el primero."
        elif not activos:
            self._resumen.value = (f"{total} producto{'' if total == 1 else 's'} dado"
                                   f"{'' if total == 1 else 's'} de baja · no aparecen en Caja "
                                   "ni en los reportes")
        else:
            self._resumen.value = (f"{total} producto{'' if total == 1 else 's'} · "
                                   f"{alertas} por acabarse")
                                   f"{alertas} por acabarse")
