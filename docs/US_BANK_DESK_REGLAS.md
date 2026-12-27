# US Bank Credit & Funding Desk (H.8) · Reglas v1.3

Página de contexto: **VOTE 0**. Reglas escritas el 26-dic-2026, **antes** de pasar el histórico por ellas.

**Lo que ya se había visto al escribirlas** (auditoría del mismo día): las cifras del 9-dic-2026, las variaciones semanales de marzo de 2023 y los fallos del semáforo antiguo. No se había calculado ningún estado de esta página en ninguna fecha. Cualquier cambio posterior se anota al final con su efecto.

## 1. Qué responde
1. ¿Crece el crédito bancario?
2. ¿A quién se presta?
3. ¿Hay presión en la financiación de algún grupo de bancos?
4. ¿Sube o baja lo que deben, en neto, a sus oficinas de fuera?

Nunca da dirección del dólar. Si la página y la suite G8 no coinciden, manda la suite.

## 2. Lente
- Un préstamo crea un depósito. El crédito bancario es dinero interno: suma un activo y una deuda a la vez, no activos financieros netos. Esos solo los añade el déficit público, que se mide en DTS Tracker.
- Los depósitos no son materia prima que los bancos presten. Que bajen no prueba tensión: también bajan cuando se pagan impuestos, se compra deuda pública o se devuelven préstamos.
- Las reservas son otra cosa y se leen en USD Liquidity Desk.

## 3. Datos
H.8 de la Reserva Federal vía FRED. Semanal, nivel del miércoles, ajustado de estacionalidad. PIB nominal de la BEA solo para el impulso de crédito.
- Tres grupos: bancos grandes (los 25 mayores del país), bancos pequeños (el resto de los nacionales) y extranjeros (sucursales y agencias en Estados Unidos).
- Todas las series deben compartir el último miércoles. Si no, no se publica y se espera.
- Ningún miércoles puede faltar desde el 7-ene-2015. El primer archivo tiene que empezar ese día.
- Una semana no se acepta antes de su fecha y hora oficial de salida.

### Controles
Cada línea contra otra línea publicada, todas las semanas, tolerancia 2 millones: crédito = préstamos + valores; préstamos = empresas + inmobiliario + consumo + resto; depósitos = a plazo grandes + otros; pasivos = depósitos + deuda + neto con oficinas extranjeras + otros; activos = pasivos + residual; y grandes + pequeños + extranjeros = total en depósitos, préstamos, valores, efectivo, deuda, neto con oficinas y depósitos a plazo grandes. Si uno falla, no se publica.

## 4. Avisos de la Fed
La Fed avisa cuando un banco compra o vende carteras a entidades que no son bancos, o cuando cambia préstamos de casilla. FRED **no** corrige esos saltos. El 1-ene-2025 los préstamos a financieras no bancarias subieron 236 mil millones en una semana solo por un cambio de casilla.
- El motor lee la página oficial de avisos, saca los importes y los resta. Todas las variaciones, porcentajes y percentiles de la página van **sin esos saltos**. El nivel es siempre el publicado.
- Si en la ventana hay un aviso, la cifra lleva **EST**: la Fed da el importe redondeado y sin ajuste estacional.
- Signos: los importes con signo van como están escritos. En un aviso de venta («divested») sin ningún signo, son bajadas. En un cambio de casilla, lo que está antes de «to» baja y lo que está después sube. 
- El signo se lee igual se escriba como se escriba: guion, signo menos, raya, entidad HTML, espacio en medio, detrás del dólar o la palabra «minus». Los importes en «million» se pasan a miles de millones.
- La lista se lee entera o no se lee: si queda algo sin entender, el aviso no se usa.
- **Cada aviso tiene que cuadrar consigo mismo:** activos menos pasivos = el residual que da la propia Fed, con margen de 0.35 mil millones por redondeo. También cuenta la dirección del residual, salvo que sea tan pequeño como el redondeo. Hay una sola excepción, leída a mano y marcada por su texto exacto: el 30-sep-2026 la Fed escribió la dirección al revés. Si no da residual y hay activos y pasivos, la diferencia debe ser cero, con el mismo margen de 0.35. Si solo hay un lado, debe parecerse al tamaño de la operación (15 %) y tener su dirección. Límite: un error igual en los dos lados a la vez no se puede ver. De los 64 avisos leídos desde 2015, 63 cumplen; el otro, de 2016, solo da un importe y no hay con qué cuadrarlo.
- Dos avisos de la misma fecha, los mismos bancos, las mismas líneas y los mismos signos pueden ser dos operaciones o uno escrito dos veces. La página no permite saberlo: no se usa ninguno nuevo y queda en revisión hasta que alguien lo confirme. No ha pasado nunca desde 2015.
- Un aviso que el motor no sabe leer se enseña con **NOT DISCOUNTED** y no se resta nada.
- Los avisos no dicen si afectan a bancos grandes o pequeños. Los medidores por grupo no se corrigen: si hay un aviso con depósitos o deuda en la ventana, se dice al lado.
- Si la página de avisos no responde, se conservan los ya leídos con la fecha de la última lectura.
- Cada aviso ya usado se vigila uno a uno: fecha, grupo, líneas, importes y huella del texto. Un aviso nuevo entra solo. Una corrección de la Fed entra sola y queda anotada si cambian los importes escritos, con las mismas líneas y los mismos signos. Si un aviso desaparece, deja de poder leerse, cambia de líneas o de signo, o se lee distinto con los mismos importes escritos, esa fecha conserva la copia anterior y la página pone **UNDER REVIEW** hasta que alguien acepte el cambio con un motivo.
- Un aviso de las últimas 52 semanas sin leer o en revisión se dice arriba del todo, en la sección 01.

## 5. Crédito
Variación de 13 semanas del crédito bancario, en % del nivel de partida y sin saltos.

| Estado | Condición |
|---|---|
| SHRINKING | variación negativa |
| SLOW | positiva, percentil menor que 20 de los 3 años anteriores |
| NORMAL | positiva, percentil de 20 a 80 |
| FAST | positiva, percentil mayor que 80 |

El percentil compara con las 156 semanas anteriores, sin incluir la actual; los empates cuentan la mitad. «Percentil 60» significa «más alto que el 60 % de esas semanas».

**A quién se presta:** reparto de la variación de 13 semanas de los préstamos entre empresas, inmobiliario, consumo, financieras no bancarias y resto. «Hogares y empresas» son los tres primeros. Son saldos: préstamos nuevos menos devoluciones, ventas y fallidos. No dicen en qué se gasta el dinero. Si el total baja, la página pone **NET LOAN CONTRACTION** y enseña qué sectores suben y cuáles bajan. El reparto en % solo se da si todos los sectores van en la misma dirección; la contribución en puntos se da siempre.

**Impulso de crédito (EST):** (variación de 13 semanas − la de las 13 anteriores) dividida por el PIB de un trimestre. Positivo: el crédito acelera. Si el PIB llega tarde según su calendario, el impulso no se calcula; el resto de la página sigue.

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

DOLLARS IN y DOLLARS OUT son nombres cortos. Es un saldo neto, no un flujo medido: puede subir porque las oficinas de fuera financian más o porque las de Estados Unidos les prestan menos. Es dinero dentro del mismo grupo bancario. No mide todo el mercado de dólares fuera de Estados Unidos, y no dice por qué se mueve. El precio de esos dólares se lee en XCCY.

## 8. Escenarios
Cuatro. Cada uno tiene **una** condición que lo define; sin ella está NOT ACTIVE. Con todas, OBSERVED HERE; con parte, PARTIAL MATCH. Siempre piden confirmación en la suite.

| | Define | Acompaña | Confirmar en |
|---|---|---|---|
| A · El crédito llega a hogares y empresas | hogares y empresas reciben al menos la mitad del aumento de préstamos en 13 semanas | crédito NORMAL o FAST; suben los préstamos a empresas | POL, IYDT-2Y |
| B · Contracción neta de préstamos | los préstamos bajan en 13 semanas | bajan los préstamos a empresas; suben valores o efectivo | RISK-G8, CRD, Curve |
| C · Los bancos pequeños pierden depósitos | su caída de depósitos es UNUSUAL o EXTREME | suben los depósitos de los grandes; sube la deuda de los pequeños | BANKS, RISK-G8 |
| D · Más financiación de las oficinas de fuera | DOLLARS IN | sube el efectivo de los extranjeros; suben sus préstamos a financieras no bancarias o sus valores | XCCY |

En A, si los préstamos no suben, la condición no se cumple.

## 9. Vigencia
El H.8 sale el viernes de la semana siguiente a las 16:15 de Nueva York. Si el viernes es festivo, el jueves. Si el calendario oficial de FRED da otra fecha, vale esa. El calendario se guarda semana a semana: si no responde, o responde a medias, las semanas que falten conservan la fecha oficial ya conocida. Una fecha oficial nueva sustituye a la anterior. La regla del viernes solo se usa si no hay ninguna fecha oficial. FRESH: es el último que debería existir. DUE: ya pasó la hora, con 15 minutos de margen para que FRED cargue el dato. LATE: pasó un día hábil más. Con LATE no hay estados: la página pone INCOMPLETE. La página lo recalcula cada minuto.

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

## 14. Cambios de la v1.1 (26-dic-2026, tras la auditoría de Astra)
Crédito, financiación y puente exterior: **idénticos en las 558 semanas**. Ningún umbral ni ventana ha cambiado.

| | Qué estaba mal en la v1.0 | Efecto en la historia |
|---|---|---|
| B1 | El escenario D miraba todos los préstamos de los extranjeros y no solo los que hacen a financieras no bancarias, como decía la regla | 14 semanas: 9 dejan de estar en OBSERVED HERE y 5 pasan a estarlo. De 85 a 81, sobre 117 semanas con DOLLARS IN |
| B2 | Con los préstamos a la baja en total, la tarjeta decía que nadie recibía préstamos | 44 semanas de bajada; en 41 había algún sector que subía |
| B3 | Podía desaparecer uno de dos avisos de la misma fecha sin que el motor lo notara | Ninguno |
| M2 | El primer archivo podía empezar tarde | Ninguno |
| M3 | Aceptaba una semana antes de su salida oficial | Ninguno |
| M4 | El impulso de crédito podía usar un PIB muy viejo | 11 semanas sin impulso, las de los cierres del Gobierno de 2019 y de 2025-26, en que el PIB salió tarde |
| M5 | Un crecimiento de cero se describía como crecimiento normal | Ninguno. Solo cambia la frase; el estado se calcula igual |

- Textos: fuera las causas que el H.8 no puede probar (depósitos que «van» a otro banco, bancos que «dejan de prestar», dólares que «entran»).
- Nuevo: tabla de quién aumenta la deuda, por grupo, que cuadra con el total; préstamos a financieras por grupo; contribución de cada sector en puntos.
- Pruebas: 58 del motor y 17 de la página. Las 55 de la v1.0 siguen iguales.

## 15. Cambios de la v1.2 (26-dic-2026, segunda vuelta de Astra)
Los tres estados, el escenario D (81) y las 11 semanas sin impulso quedan **igual que en la v1.1**. Los 65 avisos dan los mismos importes. Ningún umbral de estado ha cambiado.

- **R11-01:** un signo menos escrito con otro carácter cambiaba el importe y podía apagar el escenario A. Al buscar la misma familia aparecieron más casos: signo detrás del dólar, entre paréntesis o perdido; importe en «million», que se leía mil veces mayor; miles con coma. Todos se leen bien o quedan en revisión.
- **R11-02:** se guarda el último calendario oficial que respondió.
- **R11-03:** el motor acepta como archivo anterior uno de la v1.0 o de la v1.1. Probado con los dos, sin archivo y con el propio.
- **R11-04:** XCCY ayuda a juzgar; no prueba el motivo.
- Los escenarios dicen a qué distancia está su condición principal.
- Pruebas: 69 del motor y 20 de la página. Las 75 anteriores siguen iguales.

## 16. Cambios de la v1.3 (27-dic-2026, tercera vuelta de Astra)
Los tres estados de las 558 semanas y los importes de los 65 avisos son **idénticos a la v1.2**. Ningún umbral ha cambiado.

- **R12-01:** un aviso con activos y pasivos ya no tiene el margen del 15 %. Al revisar ese control apareció otro hueco: el residual se comparaba solo por tamaño, y un aviso podía cuadrar por el lado contrario. Ahora cuenta la dirección.
- **R12-02:** el calendario se conserva semana a semana. Un archivo anterior a la v1.2 aporta su próxima fecha si era oficial.
- **R12-03:** B, C y D dicen los puntos que faltan hasta su límite. Si algún sector baja, A enseña los importes.
- **R12-04:** un aviso escrito dos veces ya no se resta dos veces.
- Pruebas: 81 del motor y 22 de la página. Las 89 anteriores siguen iguales.

## 17. Corrección de la tabla histórica (27-dic-2026)
- La columna «Net due abroad» de la sección 10 perdía el signo menos en 96 de las 623 semanas (entre abril de 2019 y agosto de 2021). El dato y el CSV siempre fueron correctos: el fallo era solo de pantalla. Lo encontró Astra al escribir su manual.
- No cambia ningún estado, importe, umbral ni archivo de datos.

## 18. Protección de la reconstrucción y del primer arranque (27-dic-2026)

- **R13-01.** La reconstrucción con `--replay` comprueba los avisos con el filtro de la actualización ordinaria. Usa el JSON de `--out` como referencia si existe. Ante dos avisos ambiguos, una revisión pendiente, un cambio que exige revisión o una página de avisos ausente, se detiene y conserva el CSV anterior. Dos operaciones ya aceptadas con las mismas fechas y huellas se admiten. Una repetición literal cuenta una vez. La reconstrucción no aprueba avisos.
- **R13-02.** Sin JSON previo se requieren fechas oficiales para el corte recibido y el siguiente. Si faltan, se espera al siguiente intento. Con una copia previa se mantiene la recuperación por semana del calendario guardado y la indicación EST cuando corresponda.
- El fichero histórico se sustituye de forma atómica tras completar el cálculo. Su ruta debe ser distinta de la del JSON. No cambian los umbrales, los estados económicos ni VOTE 0.
