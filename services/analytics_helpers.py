from __future__ import annotations

from domain.models import NotaVenta

filtrar_digitales = lambda ventas: list(filter(lambda v: v.medio_pago.es_digital, ventas))

filtrar_efectivo = lambda ventas: list(filter(lambda v: not v.medio_pago.es_digital, ventas))

ordenar_por_neto_desc = lambda ventas: sorted(ventas, key=lambda v: v.monto_neto, reverse=True)