# Stress test del CAG

Turnos correctos: 195. Con error: 0. Costo calculado con tarifa pico.

## Resumen

| Escenario | Adjunto KB | Turnos | P50 ms | P95 ms | Costo USD | Caché exacta | Caché semántica | Recall memoria | Recall adjunto |
|---|---|---|---|---|---|---|---|---|---|
| contradiction | 0 | 29 | 5957 | 10190 | 0.02493 | no implementada | no implementada | 0.91 | - |
| contradiction | 5 | 9 | 5579 | 7787 | 0.00589 | no implementada | no implementada | 1.00 | 1.00 |
| contradiction | 20 | 9 | 5963 | 7284 | 0.01015 | no implementada | no implementada | 0.92 | 1.00 |
| contradiction | 50 | 9 | 6484 | 9145 | 0.01688 | no implementada | no implementada | 1.00 | 1.00 |
| contradiction | 100 | 9 | 6122 | 7289 | 0.01904 | no implementada | no implementada | 1.00 | 0.67 |
| growing | 0 | 29 | 6222 | 9607 | 0.02853 | no implementada | no implementada | 1.00 | - |
| growing | 5 | 9 | 6293 | 8946 | 0.00599 | no implementada | no implementada | 1.00 | 1.00 |
| growing | 20 | 9 | 6356 | 8887 | 0.00975 | no implementada | no implementada | 1.00 | 1.00 |
| growing | 50 | 9 | 6537 | 7517 | 0.01669 | no implementada | no implementada | 1.00 | 1.00 |
| growing | 100 | 9 | 5803 | 6705 | 0.01862 | no implementada | no implementada | 1.00 | 0.67 |
| pivot | 0 | 29 | 6231 | 9282 | 0.02602 | no implementada | no implementada | 0.98 | - |
| pivot | 5 | 9 | 6434 | 6959 | 0.00634 | no implementada | no implementada | 0.92 | 1.00 |
| pivot | 20 | 9 | 6322 | 8396 | 0.01011 | no implementada | no implementada | 1.00 | 1.00 |
| pivot | 50 | 9 | 6633 | 7948 | 0.01716 | no implementada | no implementada | 1.00 | 1.00 |
| pivot | 100 | 9 | 6370 | 7876 | 0.01916 | no implementada | no implementada | 1.00 | 0.67 |

## Latencia frente a tokens de entrada

| tokens_in | Turnos | Latencia media ms |
|---|---|---|
| 871-2761 | 39 | 5386 |
| 2775-4804 | 39 | 6267 |
| 5088-6812 | 39 | 7460 |
| 6859-12010 | 39 | 7535 |
| 12056-23130 | 39 | 6484 |

## Costo acumulado por turno (sin adjunto)

| Escenario | Turno | USD acumulado |
|---|---|---|
| contradiction | 1 | 0.00037 |
| contradiction | 2 | 0.00084 |
| contradiction | 3 | 0.00137 |
| contradiction | 4 | 0.00182 |
| contradiction | 5 | 0.00257 |
| contradiction | 6 | 0.00344 |
| contradiction | 7 | 0.00436 |
| contradiction | 8 | 0.00530 |
| contradiction | 9 | 0.00631 |
| contradiction | 10 | 0.00740 |
| contradiction | 11 | 0.00852 |
| contradiction | 12 | 0.00972 |
| contradiction | 13 | 0.01093 |
| contradiction | 14 | 0.01221 |
| contradiction | 15 | 0.01353 |
| contradiction | 16 | 0.01487 |
| contradiction | 17 | 0.01629 |
| contradiction | 18 | 0.01774 |
| contradiction | 19 | 0.01924 |
| contradiction | 20 | 0.02084 |
| growing | 1 | 0.00038 |
| growing | 2 | 0.00087 |
| growing | 3 | 0.00147 |
| growing | 4 | 0.00218 |
| growing | 5 | 0.00301 |
| growing | 6 | 0.00395 |
| growing | 7 | 0.00496 |
| growing | 8 | 0.00606 |
| growing | 9 | 0.00722 |
| growing | 10 | 0.00845 |
| growing | 11 | 0.00975 |
| growing | 12 | 0.01112 |
| growing | 13 | 0.01257 |
| growing | 14 | 0.01409 |
| growing | 15 | 0.01563 |
| growing | 16 | 0.01721 |
| growing | 17 | 0.01888 |
| growing | 18 | 0.02058 |
| growing | 19 | 0.02233 |
| growing | 20 | 0.02411 |
| pivot | 1 | 0.00030 |
| pivot | 2 | 0.00075 |
| pivot | 3 | 0.00131 |
| pivot | 4 | 0.00200 |
| pivot | 5 | 0.00276 |
| pivot | 6 | 0.00363 |
| pivot | 7 | 0.00459 |
| pivot | 8 | 0.00559 |
| pivot | 9 | 0.00668 |
| pivot | 10 | 0.00779 |
| pivot | 11 | 0.00898 |
| pivot | 12 | 0.01024 |
| pivot | 13 | 0.01153 |
| pivot | 14 | 0.01289 |
| pivot | 15 | 0.01429 |
| pivot | 16 | 0.01576 |
| pivot | 17 | 0.01724 |
| pivot | 18 | 0.01881 |
| pivot | 19 | 0.02043 |
| pivot | 20 | 0.02209 |

## Recall frente a N (sin adjunto)

| Escenario | N | Recall | Datos obsoletos presentes |
|---|---|---|---|
| contradiction | 3 | 1.00 | 0.00 |
| contradiction | 6 | 0.80 | 0.00 |
| contradiction | 10 | 0.88 | 0.00 |
| contradiction | 20 | 0.94 | 0.00 |
| growing | 3 | 1.00 | 0.00 |
| growing | 6 | 1.00 | 0.00 |
| growing | 10 | 1.00 | 0.00 |
| growing | 20 | 1.00 | 0.00 |
| pivot | 3 | 0.88 | 0.00 |
| pivot | 6 | 1.00 | 1.00 |
| pivot | 10 | 1.00 | 1.00 |
| pivot | 20 | 1.00 | 1.00 |

## Dónde empieza a romperse mi CAG y por qué

**Qué se rompe primero.** Con adjuntos grandes se pierde información por el recorte, no por el modelo: el recall del adjunto es 1,00 hasta 50 KB y baja a 0,67 con 100 KB en los tres escenarios, porque el extractor corta cada adjunto en 60.000 caracteres y el documento de prueba tiene unos 102.000. La latencia no es lo que más crece con el contexto: la media pasa de 5.386 ms (871-2.761 tokens) a 7.535 ms (6.859-12.010 tokens) y baja a 6.484 ms en el tramo más grande (12.056-23.130), así que el contexto no explica por sí solo los tiempos. La mediana se mantiene entre 5.579 y 6.633 ms en todas las celdas, pero el P95 supera el presupuesto de 8.000 ms en 7 de 15 celdas (hasta 10.190 ms); las celdas con adjunto tienen solo 9 turnos, así que su P95 es casi el máximo observado. La memoria aguanta (recall 0,91-1,00 por celda), con una caída a 0,80 en `contradiction` con N=6, y en `pivot` el dato antiguo sigue presente junto al nuevo desde N=6 (datos obsoletos 1,00): la memoria no retira lo que queda superado. El costo por turno crece 4-5 veces entre el primer turno (0,0003-0,0004 USD) y el vigésimo (0,0016-0,0018 USD); con estos datos no he aislado la causa.

**Qué implica para decidir RAG.** El costo es lo que más mueve el adjunto: a igualdad de 9 turnos, el costo por turno pasa de unos 0,00067 USD con 5 KB a unos 0,0021 USD con 100 KB (aproximadamente el triple), y ese tramo ya está recortado a 60.000 caracteres. Recuperar solo los fragmentos relevantes del adjunto reduciría ese costo y permitiría cubrir documentos que hoy se truncan, que es el fallo más claro de la tabla. En cambio no cabe esperar que arregle la latencia, que ya parte de unos 5,4 s con el contexto más pequeño. Tampoco resuelve por sí mismo el dato obsoleto de `pivot`: eso pide una política de memoria que retire lo superado. Las cifras salen de una sola ejecución de 195 turnos, sin repeticiones suficientes para medir la variación entre corridas, con `gpt-6-luna` y el costo calculado con la tarifa pico.
