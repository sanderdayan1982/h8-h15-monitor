# USD Liquidity Desk (H.4.1) · Reglas v3.4

Página de contexto: **VOTE 0**. Las reglas v3.0 se escribieron el 26-dic-2026 antes de pasar el histórico por ellas. Las v3.1 a v3.4, del mismo día, corrigen los fallos de cuatro auditorías externas. Los cambios y su efecto están en los puntos 12 a 15.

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
Reservas = activos de la Fed − billetes − TGA − repos inversos con otros − repo inverso oficial extranjero − otros depósitos − otros pasivos y capital.
- Los activos se abren en Treasuries, MBS, préstamos, repos, swaps y resto, sin contar nada dos veces.
- La serie semanal WLRRAOL se llama «Reverse repos, others». La facilidad ON RRP es la serie diaria RRPONTTLD, aparte.
- La suma de las barras cierra por construcción, así que no prueba nada por sí sola. Por eso cada línea se contrasta con otra línea publicada por la Fed:

| Control | Contra qué | Tolerancia |
|---|---|---|
| Balance | activos = pasivos + capital | 5 millones |
| Valores | Treasuries + MBS + agencias = valores en cartera | 5 |
| Préstamos y repo | valores + primas + descuentos + repo + préstamos = su total | 5 |
| Repos inversos | otros + oficial extranjero = su total | 5 |
| Reservas | tabla 1 = tabla 5 | 150 |
| Depósitos | reservas + TGA + oficial extranjero + otros = depósitos totales | 5 |

Si uno falla en cualquier semana desde 2015, no se publica. Las tablas 1 y 5 de la propia Fed difieren en 79 millones el 24-feb-2021 y en 92 el 1-may-2024: de ahí los 150. El control de depósitos es exacto desde el 4-sep-2019; antes había depósitos a plazo sin serie viva y solo se vigila que nada falte.
- El nivel de la TGA no es drenaje. Solo su variación mueve reservas, con lo demás constante.

## 4. Liquidez neta
Activos − TGA − repos inversos con otros, todo a cierre del miércoles. Es una aproximación de mercado, secundaria. Se enseña junto a las reservas y se explica la diferencia: billetes, repo extranjero, otros depósitos y resto.

## 5. Suficiencia de reservas
Reservas sobre activos bancarios, sobre depósitos y sobre PIB. Se compara con su historia desde 2015 y con el miércoles 18-sep-2019. Los umbrales fijos de 3.0 y 2.5 billones dejan de clasificar. Un trimestre del PIB solo se usa desde el día real de su primera publicación, según los archivos de ALFRED. Tres salieron tarde: 2018-T4, 2025-T3 y 2025-T4. Para los trimestres nuevos cuenta el día en que el motor los ve por primera vez. El importe del PIB es el revisado, no el que se conocía ese día.

## 6. Tensión de financiación
| Familia | Medidor | Ancla económica |
|---|---|---|
| Precio | SOFR − IORB | mayor que 0 |
| Precio | SOFR percentil 99 − techo del rango de la Fed | mayor que 0 |
| Precio | EFFR − IORB | mayor o igual que 0 |
| Facilidad | Operaciones de repo a un día de la Fed (Standing Repo Facility desde el 28-jul-2021) | al menos 0.1 % de las reservas |
| Facilidad | Primary credit | al menos 0.1 % de las reservas |
| Facilidad | Swaps de dólar | al menos 0.1 % de las reservas |

- **Valor confirmado:** en series diarias, el segundo más alto de las tres últimas sesiones (dos de tres). En semanales, el último miércoles.
- **UNUSUAL:** cumple el ancla y está en el percentil 95 o más de sus 3 años anteriores. **EXTREME:** percentil 99 o más. La ventana no incluye las sesiones que se juzgan. En el percentil, los empates cuentan la mitad: un valor que nunca se mueve queda en 50, no en 100.
- **Sesiones seguidas:** las tres sesiones y los días hasta la fecha de lectura tienen que estar completos. Si falta una, el medidor queda en NO DATA. Los festivos y los cierres del mercado de repos no son huecos. EFFR sigue el calendario de la Fed: sí hay dato el Viernes Santo.
- **Vigencia:** cada medidor hereda la peor fecha de sus series, incluidas IORB y el techo del rango. Con una serie LATE, el medidor no participa.
- **Fecha común:** el último día que alcanzan todos los medidores de precio vigentes. Lo que llega después se enseña aparte, sin juzgar.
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
Cada serie lleva su fecha y su estado. FRESH: es la última que debería existir. DUE: ha salido o sale ya y aún no está. LATE: más de un día hábil de retraso. El calendario se lee de FRED; si falla, se usa la regla del jueves y se marca EST. Las operaciones de la Fed (Standing Repo y ON RRP) salen el mismo día; SOFR y EFFR, el día hábil siguiente.

La página repite el cálculo cada minuto con el reloj. Una serie que caduca deja de contar en ese momento, y con ella cambian el estado, los textos y los escenarios. Cada diez minutos busca un archivo más nuevo.

**Perder un dato no es una mejora.** Un archivo nuevo se rechaza, y queda el último bueno, en estos casos:
- Desaparece una fecha ya recibida de cualquiera de las 39 series. El archivo guarda, por serie, la primera fecha, la última y los huecos que ya tenía, así que la comparación es completa.
- La fecha de financiación retrocede.
- Hay una fecha imposible: fin de semana, festivo, o un dato que aún no puede haberse publicado. Se mira también la hora de Nueva York: SOFR nunca antes de las 8:00 del día hábil siguiente y EFFR nunca antes de las 9:00, que son sus horas habituales; operaciones de la Fed, nunca antes de las 8:00 de su día; H.4.1, nunca antes de las 16:00 del día siguiente.

Excepción: IORB y el techo del rango se anuncian antes y admiten hasta 7 días por delante. Una fecha anunciada puede retirarse mientras no haya llegado su día, según el reloj de la actualización en curso. Desde ese mismo día queda protegida como las demás.

Si el archivo bueno envejece, la página lo marca LATE y pasa a INCOMPLETE. Si la fuente retira un dato de forma oficial, se acepta a mano con un motivo. Queda escrito en la página dato por dato: serie, fecha, valor anterior si se conserva, motivo y día.

Si la fuente corrige un valor ya publicado, se acepta y se anota en «Revisions seen»: balance semanal, medidores diarios y operaciones enseñadas antes de juzgarse.

La próxima fecha del PIB es una estimación y lleva EST.

## 10. Lente MMT
Las reservas son un activo de los bancos y un pasivo de la Fed. Frente al Estado, forman parte de los activos financieros del sector no gubernamental. Lo que importa es **qué operación las mueve**: comprar un bono cambia un activo por otro y no añade activos netos; gastar más de lo que se recauda sí los añade. Esta página ve el movimiento de la TGA, no si fue gasto, impuestos o deuda. Eso lo dice DTS Tracker.

**Escenarios.** Cada uno tiene una condición que lo define. Sin ella queda NOT ACTIVE, aunque se cumplan las otras. Con todas, OBSERVED HERE; con parte, PARTIAL MATCH. La página no recibe el estado de la suite, así que siempre pide confirmación fuera.

## 11. Repaso histórico del medidor de tensión (26-dic-2026)
Datos revisados, desde el 15-abr-2019. Es descriptivo: no mide qué hizo el dólar luego.

| Episodio | Lo que dice |
|---|---|
| Crisis del repo, 17-sep-2019 | TIGHTENING, tres medidores de precio en EXTREME. La facilidad no tenía historia suficiente |
| Pandemia, 18-mar-2020 | SEVERE STRESS |
| Silicon Valley Bank, 15-mar-2023 | WATCH, con primary credit en EXTREME |
| Octubre a diciembre de 2025 | FUNDING STRESS y SEVERE STRESS repetidos |
| 30-nov a 2-dic-2026 | FUNDING STRESS a fin de mes |

De 1 921 sesiones: 1 606 NORMAL, 203 WATCH, 80 TIGHTENING, 17 FUNDING STRESS y 15 SEVERE STRESS. El estado de cada día está en `USD_LIQUIDITY_DESK_REPLAY.csv`. Se repite con `python engine/usd_desk.py --replay salida.csv`, que baja la historia completa y pasa los mismos controles de fechas y de balance que la página: la página solo lleva una parte, y con ella los percentiles antiguos salen distintos.

**Límites.** Es un histórico por fecha económica: sirve para estudiar qué pasaba, no para medir qué podía saber la mesa ese día. No usarlo como prueba de capacidad de predicción. Mide financiación en dólares, no salud de los bancos: por eso Silicon Valley Bank queda en WATCH. SEVERE significa «raro frente a sus 3 años», no crisis global; la crisis la declara RISK-G8. Después de un episodio largo, el listón de «raro» sube. Las series semanales se fechan el miércoles, aunque se publican al día siguiente.

## 12. Cambios de la v3.0 a la v3.1
- **Regla retocada después de ver el histórico:** el tratamiento de los empates. Se cambió porque un valor constante salía EXTREME, no para mejorar un episodio. Cambia 15 de 1 921 días, todos hacia un estado más bajo, y 3 de los últimos 260 (18-dic-2025, 3 y 4-mar-2026, de WATCH a NORMAL). Los umbrales no se han tocado.
- **Sin efecto en los 1 921 estados generales:** la exigencia de sesiones seguidas y la vigencia de IORB y del techo del rango. Actúan cuando faltan datos. La exigencia sí deja sin dato nueve lecturas de medidores sueltos: SOFR99 el 31-may, 3 y 4-jun-2019 y el 5, 6 y 9-ago-2021; repo el 1, 5 y 6-abr-2021.
- Seis controles contra líneas independientes, nombre de WLRRAOL, calendario de las operaciones, escenarios con condición que los define y PIB por fecha de publicación.

## 13. Cambios de la v3.1 a la v3.2
Umbrales, anclas, percentiles y familias: **sin tocar**. El histórico de 1 921 días sale idéntico, línea por línea, en estados y en medidores.
- Rechazo de retrocesos, de datos que desaparecen y de fechas imposibles (punto 9).
- PIB por su fecha real de publicación: cambia el ratio de 25 semanas pasadas, como mucho 0.19 puntos. La lectura de hoy no cambia.
- Nombre de la serie de repos, válido también antes de julio de 2021.
- Juneteenth como festivo solo desde 2022. EFFR con su propio calendario.
- La página dice cuántos medidores participan, cuánto dura el estado y cuál había antes.

## 14. Cambios de la v3.2 a la v3.3
Umbrales, anclas, percentiles y familias: **sin tocar**. El histórico sale idéntico, línea por línea.
- Registro completo de fechas recibidas por serie. Sustituye a los controles parciales de la v3.2, que dejaban pasar una operación de repo enseñada antes de juzgarse o un trimestre antiguo del PIB.
- Hora mínima de publicación, controles también en el histórico y registro de cada pérdida aceptada.
- Correcciones de tipos y operaciones anotadas.
- Comprobado que la protección no bloquea días normales: 66 actualizaciones simuladas con datos reales en Semana Santa, Juneteenth, Acción de Gracias, fin de mes y Navidad de 2026, sin un solo rechazo.

## 15. Cambios de la v3.3 a la v3.4
Umbrales, anclas, percentiles y familias: **sin tocar**. El histórico sale idéntico, línea por línea.
- La excepción de los tipos anunciados usa la fecha de hoy, no la del archivo anterior.
- SOFR y EFFR, cada uno con su hora.
- Prueba de borrado masivo con datos reales, en 7 parejas de momentos (Semana Santa, 4 de julio, PIB, Acción de Gracias, fin de mes y Navidad): 3.9 millones de datos ya recibidos borrados a propósito, todos detectados y nombrados.
- El primer archivo publicado ya lleva el registro de fechas. Los archivos de prueba v3.0 a v3.2 no sirven como archivo anterior: el motor los rechaza.
