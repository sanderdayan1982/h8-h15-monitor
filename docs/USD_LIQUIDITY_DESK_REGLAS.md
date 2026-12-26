# USD Liquidity Desk (H.4.1) · Reglas v3.0

Escritas el 26-dic-2026, antes de pasar el histórico por ellas. Página de contexto: **VOTE 0**.

## 1. Qué responde
1. ¿Suben o bajan las reservas bancarias?
2. ¿Qué partida las ha movido?
3. ¿Hay escasez de financiación en dólares?
4. ¿Dónde mirar el motivo si el dólar se mueve?

Nunca da dirección del dólar. Una inyección no es «dólar débil» ni un drenaje «dólar fuerte». El régimen de riesgo es de RISK-G8.

## 2. Base temporal
- **Cierre del miércoles** para todo lo que se suma o se resta: activos, TGA, billetes, repos inversos, depósitos y reservas.
- **Media semanal** solo como lectura suavizada de reservas y TGA, siempre rotulada «weekly average». Nunca se mezcla con cierres.
- Tipos y facilidades diarias: su propia fecha. No se inventan días para series semanales.

## 3. Atribución de reservas
Reservas = activos de la Fed − billetes − TGA − ON RRP − repo inverso oficial extranjero − otros depósitos − otros pasivos y capital.
- Los activos se abren en Treasuries, MBS, préstamos, repos, swaps y resto, sin contar nada dos veces.
- Control independiente: activos = pasivos + capital, tolerancia de 5 millones. Si no cuadra, no se publica.
- El nivel de la TGA no es drenaje. Solo su variación mueve reservas, con lo demás constante.

## 4. Liquidez neta
Activos − TGA − ON RRP, todo a cierre del miércoles. Es una aproximación de mercado, secundaria. Se enseña junto a las reservas y se explica la diferencia: billetes, repo extranjero, otros depósitos y resto.

## 5. Suficiencia de reservas
Reservas sobre activos bancarios, sobre depósitos y sobre PIB. Se compara con su historia desde 2015 y con el miércoles 18-sep-2019. Los umbrales fijos de 3.0 y 2.5 billones dejan de clasificar.

## 6. Tensión de financiación
| Familia | Medidor | Ancla económica |
|---|---|---|
| Precio | SOFR − IORB | mayor que 0 |
| Precio | SOFR percentil 99 − techo del rango de la Fed | mayor que 0 |
| Precio | EFFR − IORB | mayor o igual que 0 |
| Facilidad | Standing Repo Facility | al menos 0.1 % de las reservas |
| Facilidad | Primary credit | al menos 0.1 % de las reservas |
| Facilidad | Swaps de dólar | al menos 0.1 % de las reservas |

- **Valor confirmado:** en series diarias, el segundo más alto de las tres últimas sesiones (dos de tres). En semanales, el último miércoles.
- **UNUSUAL:** cumple el ancla y está en el percentil 95 o más de sus 3 años anteriores. **EXTREME:** percentil 99 o más. La ventana no incluye las sesiones que se juzgan.
- Mínimo de historia: 250 sesiones o 52 semanas. Si no, NO DATA.

| Estado | Condición |
|---|---|
| NORMAL | ningún medidor inusual |
| WATCH | uno |
| TIGHTENING | dos o más, todos de la misma familia |
| FUNDING STRESS | al menos uno de precio y uno de facilidad |
| SEVERE STRESS | al menos uno EXTREME en cada familia |
| INCOMPLETE | faltan datos vigentes en más de un medidor de una familia |

Fin de mes, de trimestre, de año y fechas de impuestos se avisan aparte. No borran la lectura.

## 7. Movimiento
Nivel, Δ1, Δ4, Δ13 y Δ52 semanas, aceleración (Δ4 menos la Δ4 anterior), Z de la variación semanal frente a 52 semanas, percentil de 3 años y semanas seguidas en la misma dirección.

## 8. Custodia extranjera
Nivel, Δ4, Δ13, Δ52, Z y racha. Una caída puede ser un cambio de custodio. No prueba ventas ni desdolarización.

## 9. Vigencia
Cada serie lleva su fecha y su estado. FRESH: es la última que debería existir. DUE: ha salido o sale ya y aún no está. LATE: más de un día hábil de retraso. El calendario se lee de FRED; si falla, se usa la regla del jueves y se marca EST.

## 10. Lente MMT
Las reservas no son activos financieros netos. Si la Fed compra bonos, cambia un activo por otro y el sector privado no gana riqueza neta. El gasto del Tesoro sí crea activos financieros netos; eso se mide en DTS Tracker.

## 11. Repaso histórico del medidor de tensión (26-dic-2026)
Hecho con las reglas ya escritas y sin cambiarlas después. Datos revisados, desde el 15-abr-2019. Es descriptivo: no mide qué hizo el dólar luego.

| Episodio | Lo que dice |
|---|---|
| Crisis del repo, 17-sep-2019 | TIGHTENING, tres medidores de precio en EXTREME. La facilidad no tenía historia suficiente |
| Pandemia, 18-mar-2020 | SEVERE STRESS |
| Silicon Valley Bank, 15-mar-2023 | WATCH, con primary credit en EXTREME |
| Octubre a diciembre de 2025 | FUNDING STRESS y SEVERE STRESS repetidos |
| 30-nov a 2-dic-2026 | FUNDING STRESS a fin de mes |

De 1 921 sesiones: 1 596 NORMAL, 209 WATCH, 82 TIGHTENING, 18 FUNDING STRESS y 16 SEVERE STRESS.

**Límites.** Mide financiación en dólares, no salud de los bancos: por eso Silicon Valley Bank queda en WATCH. SEVERE significa «raro frente a sus 3 años», no crisis global; la crisis la declara RISK-G8. Después de un episodio largo, el listón de «raro» sube. Las series semanales se fechan el miércoles, aunque se publican al día siguiente.
