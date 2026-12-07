"""Capa Vista (MVC) de Ventur 2.0: clase base de las pantallas de módulo.

Este archivo define VistaBase, la raíz de la jerarquía de vistas. Cada pantalla
del sistema (VistaProductos, VistaCaja, VistaEmpleados, VistaProveedores, etc.)
hereda de ella para reutilizar la estructura visual común y solo implementar
lo que la distingue.

Jerarquía:
    VistaBase
     ├── VistaProductos
     ├── VistaCaja
     ├── VistaEmpleados
     ├── VistaProveedores
     └── ... (demás vistas de módulo)

Conceptos de POO que se aplican aquí:
    - HERENCIA: las hijas reciben el encabezado y la tarjeta ya armados.
    - POLIMORFISMO: el controlador llama vista.refrescar() sin saber qué
      pantalla es; cada hija responde a su manera.
"""

import flet as ft

from . import tema
from .componentes import boton, papel_picado, texto


class VistaBase:
    """Clase padre de todas las pantallas de módulo (HERENCIA).

    Arma lo que comparten: papel picado, botón Volver, título del módulo y la tarjeta
    blanca (self.cuerpo) donde cada clase hija pone su contenido. Las hijas
    (VistaProductos, VistaCaja, VistaEmpleados, VistaProveedores, etc.) sobrescriben
    refrescar() y, si lo necesitan, ajustar_teclado() (POLIMORFISMO): el controlador llama
    vista.refrescar() sin saber qué pantalla es, y cada una se vuelve a dibujar a su manera.

    Atributos:
        cuerpo: columna dentro de la tarjeta blanca; aquí las hijas agregan su contenido.
        control: contenedor raíz de la pantalla, el que se muestra en la ventana.
    """

    def __init__(self, modulo, al_volver, texto_volver=None):
        """Construye el esqueleto visual común de una pantalla de módulo.

        Args:
            modulo: objeto con los datos del módulo; se usan modulo.titulo y
                modulo.descripcion para el encabezado.
            al_volver: función sin argumentos que se ejecuta al presionar el
                botón Volver (normalmente regresa al panel principal).
            texto_volver: texto opcional del botón Volver. Si es None se usa
                "Volver" en pantallas compactas y "Volver al panel" en las demás.
        """
        # Modo compacto: se activa en pantallas pequeñas y reduce tamaños y espacios.
        compacto = tema.compacto()

        # Barra superior: botón Volver a la izquierda, título y descripción a la derecha.
        self._barra = ft.Row(
            [
                boton(texto_volver or ("Volver" if compacto else "Volver al panel"),
                      lambda e: al_volver(),
                      estilo="oscuro", ancho=120 if compacto else 200, alto=52),
                ft.Column(
                    [texto(modulo.titulo, 26 if compacto else 32, True),
                     texto(modulo.descripcion, 15 if compacto else 17, color=tema.TINTA_SUAVE)],
                    spacing=0,
                    expand=True,
                ),
            ],
            spacing=20 if compacto else 30,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        )

        # Franja decorativa de papel picado en la parte superior.
        self._picado = papel_picado(alto=14, banderas=12 if compacto else 24, separacion=6)

        # Margen lateral e inferior de la pantalla (más chico en modo compacto).
        margen = 16 if compacto else 40

        # Columna vacía donde cada clase hija agrega su propio contenido.
        self.cuerpo = ft.Column(spacing=0, expand=True, horizontal_alignment=ft.CrossAxisAlignment.STRETCH)

        # Tarjeta blanca con borde redondeado que envuelve a self.cuerpo.
        tarjeta = ft.Container(
            content=self.cuerpo,
            bgcolor=tema.TARJETA,
            border=ft.Border.all(1, tema.BORDE),
            border_radius=ft.BorderRadius.all(8),
            expand=True,
        )

        # Se guarda el margen para poder restaurarlo en ajustar_teclado().
        self._margen = margen

        # Contenedor raíz: apila papel picado, barra superior y tarjeta.
        self.control = ft.Container(
            content=ft.Column([self._picado, self._barra, tarjeta], spacing=20, expand=True),
            padding=ft.Padding.only(left=margen, right=margen, top=0, bottom=margen),
            bgcolor=tema.FONDO,
            expand=True,
        )

    def refrescar(self):
        """POLIMORFISMO: método base que cada pantalla hija sobrescribe para recargar sus datos."""

    def ajustar_teclado(self, abierto):
        """Oculta el encabezado cuando el teclado está abierto. Las hijas pueden sobrescribirlo.

        Args:
            abierto: True si el teclado en pantalla está visible, False si no.
        """
        # Con el teclado abierto se esconden el papel picado y la barra para ganar espacio.
        self._picado.visible = not abierto
        self._barra.visible = not abierto
        # Se reducen los márgenes mientras el teclado está abierto.
        abajo = 8 if abierto else self._margen
        self.control.padding = ft.Padding.only(left=self._margen, right=self._margen,
                                               top=8 if abierto else 0, bottom=abajo)
