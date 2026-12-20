# ACTA T20DIC-H8 — proxy FRED, titular H.8 y presentación H.4.1 (20-dic-2026)

**Hallazgos (auditoría del 20-dic).**
1. `/fred-proxy` reenviaba cualquier endpoint y cualquier serie de FRED con la clave del propietario. Era un proxy abierto:
   un tercero podía agotar el cupo (120 req/min) y dejar el panel sin datos.
2. El semáforo H.8 daba «GREEN — … borrowings contained» con Borrowings +0,56 % = RISING FAST en la tabla de alertas.
3. Panel H.4.1: reservas de 2.995.713 M se mostraban como «$3.00T» con estado NERVOUS (< 3,0T). El `as_of` de
   `data/h41_liquidity.json` es la fecha máxima de todas las series (hoy 2026-12-21, futura, por la IORB).
4. Revisado y **sin defecto**: SOFR−IORB ya usa la última fecha común (`lastCommonRates`), y el gráfico de drenajes solo
   pinta fechas presentes en las dos series. La auditoría marcaba ambos puntos por error.

**Decisión (OK del propietario: «arréglalos todos de manera institucional»).**
- Proxy: lista blanca de las 9 series del panel, solo `GET /series/observations`, parámetros conocidos, `api_key` del
  cliente ignorada, `Cache-Control: max-age=300`. Para añadir una serie se toca `ALLOWED_SERIES` y su test.
- H.8: la regla de conteo **no cambia** (≥3 verdes / ≥3 rojas / mínimo 3 series). El detalle ahora cuenta verdes y
  rojas y nombra las series en rojo. Un verde con alguna serie en rojo se rotula «GREEN — … (con aviso)».
- H.4.1: `fmtM` muestra 3 decimales en billones ($2.996T). El log del panel muestra la semana H.4.1 (WALCL `last_date`)
  y el `as_of` del JSON por separado.

**Pendiente fuera de este repo.** El generador del JSON corre en el VPS (commits `[vps-push]`) y debería escribir
`as_of = WALCL.last_date`. Queda asignado a ENZO.

**Pruebas.** `test/t20dic_h8_proxy.test.js` (5 casos). Suite: 24/24.
