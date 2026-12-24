# Radar de Ventanas de Entrada y Salida (Fase 2 · v1.0)

- **Fecha:** `2026-12-24` · **Activos vigilados:** `7` *(solo Candidatas, Vigilancia Alta, Cartera y activos con hito manual)*
- **Macro Stablecoins (30d):** `-1.10%` *(fuente: informe_crypto_onchain.md)*
- **Principio de decisión:** Mandan los datos de auditoría, SEC y On-Chain; el precio solo confirma momento o activa la red de seguridad.

## 1. Posiciones en Cartera (Vigilancia de Salida)

_No hay posiciones marcadas en cartera todavía. Usa la acción `CARTERA` en GitHub Actions cuando compres un activo._

## 2. Candidatas y Vigilancia Alta (Ventanas de Entrada)

| Ticker | Vertical | Nivel (Nota) | MCap | Contexto Precio (SMA50 / Vol / RS) | Estado | Motivo principal (Datos → Precio) |
|---|---|---|---:|---|---|---|
| **KRMN** | `SP500` | `CANDIDATA` (7.0) | $5.08B | $37.99 (+5.9% SMA50 · 0.2× vol · RS+) | **🟡 PRE-VENTANA** | Candidata aprobada (7.0/10); Esperando confirmación de flujo (En base cerca de SMA50 (esperando flujo)) |
| **SKY** | `CRYPTO_ONCHAIN` | `CANDIDATA` (7.0) | $1.04B | $0.04 (-11.8% SMA50 · 1.6× vol · RS-) | **🟡 PRE-VENTANA** | Stablecoins en contracción 30d (-1.10%): sin ventana de entrada; Candidata aprobada (7.0/10) |
| **RIOT** | `CRYPTO_SEC` | `PENDIENTE` (pend.) | $6.68B | $17.63 (+7.3% SMA50 · 0.3× vol · RS-) | **🟡 PRE-VENTANA** | Hito en 7d (2026-12-31): Vencimiento puente Morgan Stanley (refinanciación sin dilución abusiva); Hito en 12d (2027-01-05): Inicio juicio GMO (despejar incertidumbre legal) |
| **XE** | `NASDAQ100` | `VIGILANCIA_ALTA` (6.5) | s/d | $10.75 (+9.6% SMA50 · 0.8× vol · RS+) | **⚪ ESPERAR** | Sin desbloqueo documental ni hito en ventana (<=45d) |
| **WOLF** | `NASDAQ100` | `VIGILANCIA_ALTA` (6.0) | $1.46B | $26.89 (+17.3% SMA50 · 0.3× vol · RS+) | **⚪ ESPERAR** | Sin desbloqueo documental ni hito en ventana (<=45d) |
| **AAVE** | `CRYPTO_ONCHAIN` | `PENDIENTE` (pend.) | $1.46B | $93.12 (-6.3% SMA50 · 0.6× vol · RS-) | **⚪ ESPERAR** | Sin desbloqueo documental ni hito en ventana (<=45d) |
| **HUT** | `CRYPTO_SEC` | `PENDIENTE` (pend.) | $7.08B | $58.90 (-0.5% SMA50 · 0.3× vol · RS+) | **⚪ ESPERAR** | Sin desbloqueo documental ni hito en ventana (<=45d) |

## 3. Calendario de Hitos Clave y Desbloqueos

| Fecha est. | Cuenta atrás | Ticker | Tipo | Estado | Condición / Hito |
|---|---:|---|---|---|---|
| `2026-12-31` | +7d | **RIOT** | `CLEARING` | `PENDIENTE` | Vencimiento puente Morgan Stanley (refinanciación sin dilución abusiva) |
| `2027-01-05` | +12d | **RIOT** | `CLEARING` | `PENDIENTE` | Inicio juicio GMO (despejar incertidumbre legal) |
| `2027-02-28` | +66d | **AAVE** | `GOBERNANZA` | `PENDIENTE` | Cierre debate DAO $53M bad debt + reactivación real de holder revenue |
| `2027-03-15` | +81d | **KRMN** | `RESULTADOS` | `PENDIENTE` | 10-K FY2026: remediación ICFR + confirmar FCF positivo y deuda controlada |
| `2027-03-31` | +97d | **HUT** | `PERMISOS` | `PENDIENTE` | Aprobación site plan River Bend fases 2-3 sin escalada de SBC |
| `2027-03-31` | +97d | **SKY** | `GOBERNANZA` | `PENDIENTE` | Mejora de cobertura ALM (>80-100%) y expansión sostenida de USDS |
| `2027-03-31` | +97d | **WOLF** | `CONTRATO` | `PENDIENTE` | Condiciones definitivas financiación DoW/OSC y digestión de convertibles ITM |
| `2027-03-31` | +97d | **XE** | `CONTRATO` | `PENDIENTE` | Renovación ARDP y avance hacia FID con Vistra / Amazon |

