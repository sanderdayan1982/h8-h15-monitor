# US Bank Credit & Funding Desk (H.8) · Reglas v1.0

Página de contexto: **VOTE 0**. Reglas escritas el 26-dic-2026, **antes** de pasar el histórico por ellas.

**Lo que ya se había visto al escribirlas** (auditoría del mismo día): las cifras del 9-dic-2026, las variaciones semanales de marzo de 2023 y los fallos del semáforo antiguo. No se había calculado ningún estado de esta página en ninguna fecha. Cualquier cambio posterior se anota al final con su efecto.

## 1. Qué responde
1. ¿Crece el crédito bancario?
2. ¿A quién se presta?
3. ¿Se mueve el dinero entre bancos, y alguno tiene que pedir prestado para taparlo?
4. ¿Entran o salen dólares por las oficinas extranjeras de los bancos?

Nunca da dirección del dólar. Si la página y la suite G8 no coinciden, manda la suite.

## 2. Lente
- Un préstamo crea un depósito. El crédito bancario es dinero interno: suma un activo y una deuda a la vez, no activos financieros netos. Esos solo los añade el déficit público, que se mide en DTS Tracker.
- Los depósitos no son materia prima que los bancos presten. Que bajen no prueba tensión: también bajan cuando se pagan impuestos, se compra deuda pública o se devuelven préstamos.
- Las reservas son otra cosa y se leen en USD Liquidity Desk.

## 3. Datos
H.8 de la Reserva Federal vía FRED. Semanal, nivel del miércoles, ajustado de estacionalidad. PIB nominal de la BEA solo para el impulso de crédito.
- Tres grupos: bancos grandes (los 25 mayores del país), bancos pequeños (el resto de los nacionales) y extranjeros (sucursales y agencias en Estados Unidos).
- Todas las series deben compartir el último miércoles. Si no, no se publica y se espera.
- Ningún miércoles puede faltar desde el 7-ene-2015.

### Controles
Cada línea contra otra línea publicada, todas las semanas, tolerancia 2 millones: crédito = préstamos + valores; préstamos = empresas + inmobiliario + consumo + resto; depósitos = a plazo grandes + otros; pasivos = depósitos + deuda + neto con oficinas extranjeras + otros; activos = pasivos + residual; y grandes + pequeños + extranjeros = total en depósitos, préstamos, valores, efectivo, deuda, neto con oficinas y depósitos a plazo grandes. Si uno falla, no se publica.

## 4. Avisos de la Fed
La Fed avisa cuando un banco compra o vende carteras a entidades que no son bancos, o cuando cambia préstamos de casilla. FRED **no** corrige esos saltos. El 1-ene-2025 los préstamos a financieras no bancarias subieron 236 mil millones en una semana solo por un cambio de casilla.
- El motor lee la página oficial de avisos, saca los importes y los resta. Todas las variaciones, porcentajes y percentiles de la página van **sin esos saltos**. El nivel es siempre el publicado.
- Si en la ventana hay un aviso, la cifra lleva **EST**: la Fed da el importe redondeado y sin ajuste estacional.
- Signos: los importes con signo van como están escritos. En un aviso de venta («divested») sin ningún signo, son bajadas. En un cambio de casilla, lo que está antes de «to» baja y lo que está después sube. Las dos partes deben cuadrar con un margen de 5 mil millones.
- Un aviso que el motor no sabe leer se enseña con **NOT DISCOUNTED** y no se resta nada.
- Los avisos no dicen si afectan a bancos grandes o pequeños. Los medidores por grupo no se corrigen: si hay un aviso con depósitos o deuda en la ventana, se dice al lado.
- Si la página de avisos no responde, se conservan los ya leídos con la fecha de la última lectura.

## 5. Crédito
Variación de 13 semanas del crédito bancario, en % del nivel de partida y sin saltos.

| Estado | Condición |
|---|---|
| SHRINKING | variación negativa |
| SLOW | positiva, percentil menor que 20 de los 3 años anteriores |
| NORMAL | positiva, percentil de 20 a 80 |
| FAST | positiva, percentil mayor que 80 |

El percentil compara con las 156 semanas anteriores, sin incluir la actual; los empates cuentan la mitad. «Percentil 60» significa «más alto que el 60 % de esas semanas».

**A quién se presta:** reparto de la variación de 13 semanas de los préstamos entre empresas, inmobiliario, consumo, financieras no bancarias y resto. «Hogares y empresas» son los tres primeros. Es a quién va el préstamo, no en qué se gasta.

**Impulso de crédito (EST):** (variación de 13 semanas − la de las 13 anteriores) dividida por el PIB de un trimestre. Positivo: el crédito acelera.

## 6. Financiación de los bancos
Dos medidores por grupo, solo grandes y pequeños nacionales, a 4 semanas:

| Medidor | Qué mide | Ancla |
|---|---|---|
| Caída de depósitos | bajada en % de sus depósitos | al menos 0.5 % |
| Más deuda | subida de la deuda en % de sus depósitos | al menos 0.5 % |

**UNUSUAL:** cumple el ancla y está en el percentil 95 o más de sus 3 años anteriores. **EXTREME:** 99 o más.

| Estado | Condición |
|---|---|
| NORMAL | ninguno |
| WATCH | uno |
| PRESSURE | dos o más, sin juntarse los dos medidores en el mismo grupo |
| FUNDING STRESS | caída de depósitos y más deuda en el mismo grupo |
| SEVERE STRESS | los dos medidores EXTREME en el mismo grupo |
| INCOMPLETE | falta algún medidor |

Mide si es raro frente a su historia. No dice si un banco va a quebrar. El régimen de riesgo es de RISK-G8.

## 7. Puente exterior
«Net due to related foreign offices»: lo que las oficinas en Estados Unidos deben a sus propias oficinas de fuera, neto. Variación de 4 semanas del total:
- **DOLLARS IN:** sube y está en el percentil 80 o más. **DOLLARS OUT:** baja y está en el percentil 20 o menos. **LITTLE CHANGED:** el resto.

Es dinero dentro del mismo grupo bancario. No mide todo el mercado de dólares fuera de Estados Unidos, y no dice por qué se mueve. El precio de esos dólares se lee en XCCY.

## 8. Escenarios
Cuatro. Cada uno tiene **una** condición que lo define; sin ella está NOT ACTIVE. Con todas, OBSERVED HERE; con parte, PARTIAL MATCH. Siempre piden confirmación en la suite.

| | Define | Acompaña | Confirmar en |
|---|---|---|---|
| A · El crédito llega a hogares y empresas | hogares y empresas reciben al menos la mitad del aumento de préstamos en 13 semanas | crédito NORMAL o FAST; suben los préstamos a empresas | POL, IYDT-2Y |
| B · Los bancos dejan de prestar | los préstamos bajan en 13 semanas | bajan los préstamos a empresas; suben valores o efectivo | RISK-G8, CRD, Curve |
| C · Sale dinero de los bancos pequeños | su caída de depósitos es UNUSUAL o EXTREME | suben los depósitos de los grandes; sube la deuda de los pequeños | BANKS, RISK-G8 |
| D · Los bancos traen dólares de fuera | DOLLARS IN | sube el efectivo de los extranjeros; suben sus préstamos a financieras o sus valores | XCCY |

En A, si los préstamos no suben, la condición no se cumple.

## 9. Vigencia
El H.8 sale el viernes de la semana siguiente a las 16:15 de Nueva York. Si el viernes es festivo, el jueves. Si el calendario oficial de FRED da otra fecha, vale esa. FRESH: es el último que debería existir. DUE: ya pasó la hora. LATE: pasó un día hábil más. Con LATE no hay estados: la página pone INCOMPLETE. La página lo recalcula cada minuto.

## 10. Protecciones
Fecha imposible, miércoles perdido, control que no cuadra, dato publicado que desaparece o fuente más vieja que lo publicado: no se escribe y se conserva el archivo anterior. Las revisiones se anotan. El H.8 revisa semanas anteriores en casi cada entrega: es normal.

## 11. Límites
- Las cifras históricas son las revisadas. El repaso histórico no es lo que se veía ese día.
- Los bancos cambian de grupo por fusiones, y eso mueve depósitos entre grandes y pequeños sin que nadie haya sacado dinero.
- Umbrales descriptivos. No se ha probado que anticipen nada, ni se afirma.

## 12. Repaso histórico y lo que cambió después
Hecho el 26-dic-2026, después de fijar los puntos 1 a 11. **Ningún estado, umbral ni ventana se cambió al ver el resultado.**

558 semanas, del 6-abr-2016 al 9-dic-2026, con datos revisados:

| | Resultado |
|---|---|
| Crédito | NORMAL 276 · FAST 144 · SLOW 105 · SHRINKING 33 |
| Financiación | NORMAL 511 · WATCH 32 · PRESSURE 10 · FUNDING STRESS 2 · SEVERE STRESS 3 |
| Puente exterior | LITTLE CHANGED 332 · DOLLARS IN 117 · DOLLARS OUT 109 |

- **Marzo de 2023:** PRESSURE el día 8, SEVERE STRESS los días 15, 22 y 29. FUNDING STRESS el 5 de abril. El H.8 sale nueve días después del miércoles, así que nada de esto se sabía ese mismo día.
- **Marzo de 2020:** PRESSURE, por más deuda en los dos grupos y sin caída de depósitos.
- **22-jun-2022:** FUNDING STRESS en los grandes. No hubo crisis bancaria. Es un ejemplo de que «raro» no es «crisis».
- **2008,** solo los medidores de financiación, sin avisos descontados: FUNDING STRESS el 3-oct-2007 y el 29-oct-2008; el resto del otoño de 2008, WATCH por más deuda en los grandes. Se queda corto en 2008: la tensión de entonces estaba fuera de los depósitos.

Correcciones posteriores, sin efecto en ningún estado de ninguna semana (repaso idéntico):
1. Los inmuebles comerciales y los bonos del Tesoro y agencias también llevan descontados los avisos. Al principio no.
2. Los percentiles de todas las tablas se calculan sobre la variación en %. Antes las de 4 semanas usaban dólares y dos tablas daban cifras distintas. El neto con oficinas extranjeras sigue en dólares: es un saldo que puede ser negativo.
3. Las partidas «memoranda» de los avisos no se suman: repiten importes. Corregido antes del repaso.
4. Los activos totales se enseñan tal como se publican, con los saltos dentro, y así lo dice la página.

## 13. Contraste con la Fed
- 180 niveles de las cuatro últimas semanas, total y por grupo, contra las tablas oficiales del 18-dic-2026: ninguna diferencia.
- La Fed publica su propio crecimiento trimestral corregido de saltos. Nueve líneas, seis trimestres: esta página se aparta 0.28 puntos de media, y 0.99 si no descontara los avisos. Peor caso 2.1 (deuda, 2025-T3). Ejemplo, préstamos a empresas en 2025-T3: Fed 8.7 %, esta página 9.0 %, sin descontar 1.3 %.
