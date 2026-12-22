from datetime import date
from decimal import Decimal

from pydantic import BaseModel


class LineaLibroDiario(BaseModel):
    movimiento_id: int
    fecha: date
    tipo: str
    referencia: str
    concepto: str
    cuenta_codigo: str
    cuenta_nombre: str
    usuario: str
    debe: Decimal
    haber: Decimal


class LibroDiario(BaseModel):
    fecha_inicio: date
    fecha_fin: date
    lineas: list[LineaLibroDiario]
    total_debe: Decimal
    total_haber: Decimal
    resultado_neto: Decimal
    mensaje: str | None = None


class LineaHuesped(BaseModel):
    huesped_id: int
    nombre_completo: str
    documento: str
    nacionalidad: str | None
    habitacion: str
    reserva_codigo: str
    fecha_entrada: date
    fecha_salida: date
    fecha_check_in: date | None
    fecha_check_out: date | None


class RegistroHuespedes(BaseModel):
    fecha_inicio: date | None
    fecha_fin: date | None
    habitacion: str | None
    huespedes: list[LineaHuesped]
    mensaje: str | None = None


class OcupacionDia(BaseModel):
    fecha: date
    noches_disponibles: int
    noches_ocupadas: int
    porcentaje: Decimal


class OcupacionTipo(BaseModel):
    tipo: str
    habitaciones: int
    noches_disponibles: int
    noches_ocupadas: int
    porcentaje: Decimal


class ReporteOcupacion(BaseModel):
    fecha_inicio: date
    fecha_fin: date
    detalle: str
    noches_disponibles: int
    noches_ocupadas: int
    porcentaje: Decimal
    detalle_diario: list[OcupacionDia] | None = None
    detalle_por_tipo: list[OcupacionTipo] | None = None
