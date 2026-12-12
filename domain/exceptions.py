from __future__ import annotations


class DomainError(Exception):
    """Error base del dominio de negocio."""


class TurnoCerradoError(RuntimeError, DomainError):
    """Se lanza cuando se intenta operar sin un turno de caja abierto."""


class TurnoDuplicadoError(RuntimeError, DomainError):
    """Se lanza cuando ya existe un turno abierto y se intenta abrir otro."""


class AccesoDenegadoError(PermissionError, DomainError):
    """Se lanza cuando un usuario no posee el rol requerido."""


class ProductoNoEncontradoError(LookupError, DomainError):
    """Se lanza cuando el SKU o ID de producto no existe en el catálogo."""


class StockInsuficienteError(ValueError, DomainError):
    """Se lanza cuando la cantidad solicitada supera el stock disponible."""


class ComprobanteInvalidoError(ValueError, DomainError):
    """Se lanza cuando los datos fiscales o de identidad para Boleta/Factura son inválidos."""