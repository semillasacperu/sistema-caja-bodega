from __future__ import annotations

from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

DOS_DECIMALES = Decimal("0.01")
CERO_DECIMAL = Decimal("0.00")


def a_decimal(valor: Decimal | int | float | str) -> Decimal:
    if isinstance(valor, Decimal):
        dec = valor
    elif isinstance(valor, int):
        dec = Decimal(valor)
    elif isinstance(valor, float):
        dec = Decimal(str(valor))
    elif isinstance(valor, str):
        limpio = valor.strip().replace(",", ".")
        if not limpio:
            raise ValueError("El valor numérico no puede estar vacío.")
        try:
            dec = Decimal(limpio)
        except InvalidOperation as exc:
            raise ValueError(f"Valor numérico inválido: '{valor}'.") from exc
    else:
        raise ValueError(f"Tipo no soportado para conversión decimal: {type(valor).__name__}.")

    if not dec.is_finite():
        raise ValueError("El valor decimal debe ser finito.")
    return dec


def redondear_decimal(valor: Decimal | int | float | str, cuantizacion: Decimal = DOS_DECIMALES) -> Decimal:
    dec = a_decimal(valor)
    try:
        return dec.quantize(cuantizacion, rounding=ROUND_HALF_UP)
    except InvalidOperation as exc:
        raise ValueError(f"No se pudo redondear el valor '{valor}'.") from exc


def formatear_moneda(monto: Decimal | int | float | str, simbolo: str = "S/") -> str:
    redondeado = redondear_decimal(monto, DOS_DECIMALES)
    return f"{simbolo} {redondeado:,.2f}"


def normalizar_nombre(texto: str) -> str:
    partes = [p.capitalize() for p in texto.strip().split() if p.strip()]
    return " ".join(partes) if partes else "Usuario Bodega"