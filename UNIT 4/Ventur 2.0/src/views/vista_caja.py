"""Vista del módulo de Caja (capa Vista del MVC de Ventur 2.0).

Contiene dos clases:
    - VistaCaja: pantalla de venta. Permite capturar o escanear un producto,
      ver sugerencias mientras se escribe, ajustar cantidades, quitar líneas y
      mostrar el total con avisos de stock bajo.
    - DialogoCobro: ventana emergente donde se elige la forma de pago.

Como el resto de las vistas, no calcula ni guarda ventas: avisa al controlador
mediante las funciones (callbacks) que recibe y se redibuja con lo que este le
devuelve.
"""

import flet as ft

from models.productos import UMBRAL_STOCK_BAJO
from models.venta import EFECTIVO, PORCENTAJE_TARJETA, TARJETA, TRANSFERENCIA

from . import tabla, tema
from .componentes import Aviso, boton, boton_icono, campo, enfocar, texto
from .tabla import Columna
from .vista_base import VistaBase

# Máximo de productos que se muestran como sugerencia al escribir en el buscador.
MAX_SUGERENCIAS = 5

# Columnas de la tabla del ticket: nombre, peso relativo del ancho y alineación.
_COLUMNAS = [
    Columna("Producto", 5),
    Columna("Cant.", 3, "centro"),
    Columna("Precio", 2, "der"),
    Columna("Subtotal", 2, "der"),
    Columna("Quitar", 2, "centro"),
]


class VistaCaja(VistaBase):
    """Clase hija de VistaBase (HERENCIA).

    Reutiliza el encabezado y la tarjeta de VistaBase y arma en self.cuerpo la zona
    de captura, la tabla del ticket y la barra de cobro. En lugar de refrescar(),
    se actualiza con actualizar(venta), que el controlador llama cada vez que
    cambia la venta en curso.
    """

    def __init__(self, modulo, al_volver, al_agregar, al_cambiar_cantidad,
                 al_quitar, al_vaciar, al_cobrar, venta, al_buscar, al_elegir):
        """Construye la pantalla de caja con la venta en curso.

        Args:
            modulo: datos del módulo (título y descripción del encabezado).
            al_volver: función que regresa al panel principal.
            al_agregar: función que recibe el texto o código escrito, agrega el producto
                a la venta y devuelve True si lo logró.
            al_cambiar_cantidad: función (id_producto, cambio) que suma o resta piezas.
            al_quitar: función que recibe un id_producto y lo quita de la venta.
            al_vaciar: función que cancela la venta y la deja vacía.
            al_cobrar: función que inicia el proceso de cobro.
            venta: venta en curso con la que se dibuja la pantalla al inicio.
            al_buscar: función que recibe un texto y devuelve productos para sugerir.
            al_elegir: función que recibe un producto sugerido, lo agrega a la venta y
                devuelve True si lo logró.
        """
        super().__init__(modulo, al_volver)
        self._al_agregar = al_agregar
        self._al_buscar = al_buscar
        self._al_elegir = al_elegir
        self._al_cambiar_cantidad = al_cambiar_cantidad
        self._al_quitar = al_quitar

        # Campo para escribir o escanear el código; Enter agrega y cada letra sugiere.
        self._busqueda = campo("Escribe o escanea el código", buscador=True, expand=True,
                               autofocus=True, al_enviar=self._agregar,
                               al_cambiar=self._sugerir)
        # Lista desplegable de sugerencias, oculta hasta que haya algo que mostrar.
        self._sugerencias = ft.Column(spacing=0, visible=False)
        # Contenedor con scroll donde se dibujan las líneas del ticket.
        self._filas = tabla.cuerpo_con_scroll()
        # Mensajes de error o de aviso de stock.
        self._aviso = Aviso()
        self._total = texto("Total: $0.00", 36, True)
        self._boton_cobrar = boton("Procesar cobro ($0.00)", lambda e: al_cobrar(),
                                   ancho=300, alto=56, tam=17)

        # Zona superior: campo de captura, botón Agregar y sugerencias.
        captura = ft.Column(
            [
                texto("Código o nombre del producto", 16, True),
                ft.Row([self._busqueda, boton("Agregar", self._agregar, ancho=136, alto=48)],
                       spacing=16, vertical_alignment=ft.CrossAxisAlignment.CENTER),
                self._sugerencias,
            ],
            spacing=8,
        )
        # Barra inferior: total a la izquierda, botones Vaciar y Procesar cobro a la derecha.
        cobro = ft.Row(
            [
                self._total,
                ft.Row([boton("Vaciar", lambda e: al_vaciar(), estilo="secundario", ancho=140,
                              alto=56, tam=17), self._boton_cobrar], spacing=20),
            ],
            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        )
        # Se arma el cuerpo de la tarjeta: captura, tabla, avisos, línea divisoria y cobro.
        self.cuerpo.controls = [
            ft.Container(content=captura,
                         padding=ft.Padding.only(left=24, right=24, top=24, bottom=20)),
            ft.Container(
                content=ft.Column([tabla.encabezado(_COLUMNAS), self._filas], spacing=0,
                                  expand=True, horizontal_alignment=ft.CrossAxisAlignment.STRETCH),
                padding=ft.Padding.symmetric(horizontal=24, vertical=0),
                expand=True,
            ),
            ft.Container(content=self._aviso.control,
                         padding=ft.Padding.only(left=24, right=24, top=16, bottom=0)),
            ft.Container(height=2, bgcolor=tema.BORDE, margin=ft.Margin.only(left=24, right=24, top=16)),
            ft.Container(content=cobro, padding=ft.Padding.symmetric(horizontal=24, vertical=20)),
        ]
        self.actualizar(venta)

    async def _agregar(self, e):
        """Agrega a la venta lo escrito en el buscador (botón Agregar o tecla Enter).

        Si se agregó, limpia el campo; si no, vuelve a mostrar sugerencias. En ambos
        casos regresa el cursor al campo para seguir capturando.
        """
        if self._al_agregar(self._busqueda.value or ""):
            self._limpiar_busqueda()
        else:
            self._sugerir(None)
        await enfocar(self._busqueda)

    def _limpiar_busqueda(self):
        """Vacía el campo de búsqueda y oculta las sugerencias."""
        self._busqueda.value = ""
        self._sugerencias.controls = []
        self._sugerencias.visible = False

    def _sugerir(self, e):
        """Muestra sugerencias de productos mientras el usuario escribe.

        Solo busca con 2 o más caracteres, muestra hasta MAX_SUGERENCIAS y avisa
        cuántos más hay o si no se encontró nada. Si e es None se llamó desde código
        (no desde el campo), por lo que no se fuerza la actualización de la lista.
        """
        texto_busqueda = (self._busqueda.value or "").strip()
        productos = self._al_buscar(texto_busqueda) if len(texto_busqueda) >= 2 else []
        mostrar = productos[:MAX_SUGERENCIAS]
        filas = [self._sugerencia(i, p) for i, p in enumerate(mostrar)]
        if len(productos) > MAX_SUGERENCIAS:
            filas.append(ft.Container(
                content=texto(f"Hay {len(productos) - MAX_SUGERENCIAS} más. Escribe un poco más "
                              "para encontrarlo.", 14, color=tema.TINTA_SUAVE),
                padding=ft.Padding.symmetric(horizontal=16, vertical=8)))
        if texto_busqueda and len(texto_busqueda) >= 2 and not productos:
            filas = [ft.Container(
                content=texto(f"No hay productos con «{texto_busqueda}».", 14,
                              color=tema.TINTA_SUAVE),
                padding=ft.Padding.symmetric(horizontal=16, vertical=8))]
        self._sugerencias.controls = [ft.Container(
            content=ft.Column(filas, spacing=0, tight=True),
            border=ft.Border.all(1, tema.BORDE),
            border_radius=ft.BorderRadius.all(8),
            bgcolor=tema.TARJETA,
            clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
        )] if filas else []
        self._sugerencias.visible = bool(filas)
        if e is not None:
            self._sugerencias.update()

    def _sugerencia(self, indice, p):
        """Construye una fila de la lista de sugerencias para un producto.

        Muestra nombre, marca, existencia y precio. Si está agotado, lo marca en gris/rojo.
        Al hacer clic se agrega a la venta con al_elegir.

        Args:
            indice: posición en la lista (sirve para alternar el color de fondo).
            p: producto sugerido.
        """
        agotado = p.existencia <= 0
        existencia = "Agotado" if agotado else f"{p.existencia} en tienda"

        async def elegir(e):
            if self._al_elegir(p):
                self._limpiar_busqueda()
            await enfocar(self._busqueda)

        return ft.Container(
            content=ft.Row([
                texto(p.nombre, 16, True, max_lines=1, overflow=ft.TextOverflow.ELLIPSIS,
                      expand=3, color=tema.TINTA_SUAVE if agotado else tema.TINTA),
                texto(p.marca, 14, color=tema.TINTA_SUAVE, max_lines=1,
                      overflow=ft.TextOverflow.ELLIPSIS, expand=2),
                texto(existencia, 14, color=tema.ROJO if agotado else tema.TINTA_SUAVE,
                      width=110),
                texto(tema.dinero(p.precio), 16, True, width=100, text_align=ft.TextAlign.RIGHT),
            ], spacing=12, vertical_alignment=ft.CrossAxisAlignment.CENTER),
            padding=ft.Padding.symmetric(horizontal=16, vertical=0),
            height=46,
            bgcolor=tema.TARJETA if indice % 2 == 0 else tema.FILA_ALTERNA,
            ink=True,
            on_click=elegir,
        )

    def _stepper(self, linea):
        """Devuelve el control de cantidad de una línea: botón menos, cantidad y botón más."""
        id_producto = linea.producto.id
        return ft.Row(
            [
                boton_icono(ft.Icons.REMOVE,
                            lambda e: self._al_cambiar_cantidad(id_producto, -1)),
                ft.Container(content=texto(str(linea.cantidad), 17, True), width=40,
                             alignment=ft.Alignment.CENTER),
                boton_icono(ft.Icons.ADD,
                            lambda e: self._al_cambiar_cantidad(id_producto, +1)),
            ],
            spacing=4,
            tight=True,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        )

    def _fila(self, indice, linea):
        """Construye la fila del ticket para una línea de la venta.

        Args:
            indice: posición de la fila (sirve para alternar el color de fondo).
            linea: línea de venta con producto, cantidad y subtotal.
        """
        p = linea.producto
        id_producto = p.id
        return tabla.fila(_COLUMNAS, [
            texto(p.nombre, max_lines=1, overflow=ft.TextOverflow.ELLIPSIS),
            self._stepper(linea),
            texto(tema.dinero(p.precio)),
            texto(tema.dinero(linea.subtotal), negrita=True),
            boton("Quitar", lambda e: self._al_quitar(id_producto), estilo="peligro",
                  ancho=96, alto=32, tam=14),
        ], indice, alto=60)

    def actualizar(self, venta, error=""):
        """Redibuja la pantalla con el estado actual de la venta.

        Actualiza las filas del ticket, el total y el texto del botón de cobro. Si
        llega un error lo muestra y termina; si no, muestra los avisos de stock bajo
        (si los hay) o esconde el aviso.

        Args:
            venta: venta en curso.
            error: mensaje de error opcional que se muestra en lugar de los avisos.
        """
        self._filas.controls = [self._fila(i, linea) for i, linea in enumerate(venta.lineas)]
        self._total.value = f"Total: {tema.dinero(venta.total)}"
        self._boton_cobrar.content.value = f"Procesar cobro ({tema.dinero(venta.total)})"

        if error:
            self._aviso.mostrar(error, "error")
            return
        avisos = self._avisos_de_stock(venta)
        if avisos:
            self._aviso.mostrar(avisos, "aviso")
        else:
            self._aviso.ocultar()

    @staticmethod
    def _avisos_de_stock(venta):
        """Arma el texto de avisos para las líneas que dejarían poco o nada de stock.

        Revisa cada línea: si las piezas restantes después de la venta son
        UMBRAL_STOCK_BAJO o menos, agrega un mensaje (se acaban, queda 1 o quedan N).

        Returns:
            Texto con un aviso por renglón; cadena vacía si no hay nada que avisar.
        """
        lineas = []
        for linea in venta.lineas:
            if linea.restantes > UMBRAL_STOCK_BAJO:
                continue
            nombre = linea.producto.nombre
            if linea.restantes <= 0:
                lineas.append(f"Con esta venta se acaban las piezas de {nombre}.")
            elif linea.restantes == 1:
                lineas.append(f"Ojo: después de esta venta solo queda 1 pieza de {nombre}.")
            else:
                lineas.append(f"Ojo: después de esta venta solo quedan "
                              f"{linea.restantes} piezas de {nombre}.")
        return "\n".join(lineas)


class DialogoCobro:
    """Ventana emergente para elegir la forma de pago de una venta.

    Muestra el total y tres opciones (Efectivo, Transferencia y Tarjeta). Con
    tarjeta se indica que al emprendedor se le descuenta el porcentaje del banco.
    Al elegir una opción cierra el diálogo y avisa al controlador con al_elegir.
    No hereda de VistaBase porque es un diálogo, no una pantalla de módulo.
    """

    def __init__(self, ventana, total, al_elegir):
        """Crea el diálogo y lo muestra en la ventana.

        Args:
            ventana: ventana principal; se usa para abrir y cerrar el diálogo.
            total: monto a cobrar que se muestra en el encabezado del diálogo.
            al_elegir: función que recibe la forma de pago elegida (EFECTIVO,
                TRANSFERENCIA o TARJETA).
        """
        self._ventana = ventana
        self._al_elegir = al_elegir

        def opcion(titulo, detalle, forma):
            # Tarjeta clicable que representa una forma de pago.
            return ft.Container(
                content=ft.Column([texto(titulo, 20, True), texto(detalle, 14, color=tema.TINTA_SUAVE)],
                                  spacing=4, tight=True),
                padding=ft.Padding.symmetric(horizontal=18, vertical=16),
                height=124,
                border=ft.Border.all(2, tema.TINTA),
                border_radius=ft.BorderRadius.all(8),
                bgcolor=tema.TARJETA,
                ink=True,
                expand=True,
                on_click=lambda e: self._elegir(forma),
            )

        # Porcentaje de comisión de tarjeta sin ceros sobrantes (por ejemplo 3.5 o 4).
        porcentaje = f"{PORCENTAJE_TARJETA:g}"
        contenido = ft.Column(
            [
                texto(f"Total a cobrar: {tema.dinero(total)}", 22, True),
                texto("¿Cómo paga el cliente?", 16, color=tema.TINTA_SUAVE),
                ft.Row([
                    opcion("Efectivo", "Al emprendedor se le paga completo.", EFECTIVO),
                    opcion("Transferencia", "Al emprendedor se le paga completo.",
                           TRANSFERENCIA),
                    opcion("Tarjeta", f"Al emprendedor se le descuenta el {porcentaje}% del banco.",
                           TARJETA),
                ], spacing=14),
            ],
            spacing=14,
            tight=True,
            width=640,
        )
        self._dialogo = ft.AlertDialog(
            modal=True,
            title=texto("Procesar cobro", 26, True),
            content=contenido,
            actions=[boton("Cancelar", lambda e: ventana.cerrar_dialogo(), estilo="secundario",
                           ancho=130, alto=48)],
            actions_alignment=ft.MainAxisAlignment.END,
            bgcolor=tema.TARJETA,
        )
        ventana.mostrar_dialogo(self._dialogo)

    def _elegir(self, forma_pago):
        """Cierra el diálogo y le pasa la forma de pago elegida al controlador."""
        self._ventana.cerrar_dialogo()
        self._al_elegir(forma_pago)
