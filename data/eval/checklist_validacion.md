# Checklist para validar preguntas

Todo lo necesario está en local: `data/eval/questions.json`, los PDFs en `data/raw/pdf/<id>.pdf`, los TEI en `data/raw/tei/<id>.tei.xml` y las reglas en `CLAUDE.md` (sección "Paso 1").

Pendientes:

```bash
python3 -c "import json; print([q['id'] for q in json.load(open('data/eval/questions.json')) if q['estado']=='por_verificar'])"
```

## Por cada pregunta

1. **Pregunta**
   1. `pregunta_es` y `pregunta_en` piden lo mismo.
   2. Se entiende sin contexto y se puede responder con el corpus (salvo `sin_respuesta`).
2. **Tipo**
   1. `un_fragmento`: basta un paper.
   2. `varios_or`: basta cualquiera de los papers.
   3. `varios_and`: se necesitan todos.
   4. `sin_respuesta`: ningún paper la responde.
3. **Respuesta**
   1. Cifras y nombres correctos contra el PDF.
   2. `respuesta_es` y `respuesta_en` dicen lo mismo. Pueden traer contexto extra.
4. **Puntos clave**
   1. Solo lo que la pregunta pide.
   2. `puntos_clave_es` y `puntos_clave_en` tienen el mismo número de puntos, en el mismo orden, y son traducción uno del otro.
   3. En `varios_*`, cada punto dice de qué paper es.
   4. En `sin_respuesta`, dicen que no hay información.
5. **Evidencia**
   1. Cada frase está copiada exacta del PDF (Ctrl+F). Cuidado con ’, –, ligaduras (ﬁ, ﬂ), guiones de corte de línea y espacios de ancho cero.
   2. Cada frase también aparece en el TEI. Si no aparece, anótalo en `notas`: es un problema de parseo.
   3. **Fragmento completo**: el párrafo que marca cada frase responde lo que la pregunta pide (en `varios_*`, la parte de ese paper). Si ningún párrafo responde completo, se marca el que tenga lo esencial y en `notas` se dice dónde está el resto.
   4. Nada de frases genéricas: si la frase aparece en varios párrafos, cada uno tiene que responder. Si no, cambia la frase.
   5. Una sola frase en un párrafo parcial no se detecta automáticamente: revísalo a mano.
   6. Tablas: una sola celda o el pie de tabla. Nunca frases que crucen celdas.
   7. Las claves son `paper_id` del manifiesto.
6. **Evidencia parcial**: pasajes que responden en parte o que se parecen a la respuesta. No cuentan para recall. Casi siempre `{}`.
7. **Sección**
   1. Solo los lugares que marca `evidencia`.
   2. Título como aparece en el PDF, con número si lo tiene: `2.1 "EMG Data"`. Sin número, con la sección padre: `Methods, "Signal acquisition"`. También `Abstract`, `Tabla 8`.
   3. Varios lugares, separados con `;`.
   4. En `varios_*`: `paper_id: sección; paper_id: sección`.
   5. En `sin_respuesta`: `null`.
   6. Si GROBID estructura distinto la sección, eso va en `notas`.
8. **Notas**
   1. Llevan: dónde está el resto de la respuesta o por qué se quitó una frase; problemas de parseo o normalización; trampas y preguntas relacionadas; en `sin_respuesta`, menciones cercanas y criterio de aceptación; en `descartada`, la razón.
   2. No llevan la respuesta ni historial.
   3. Borra lo que ya no sea cierto, incluidas las notas "Revisar al validar: …" cuando las resuelvas. El prefijo "Revisión con la regla de fragmento completo:" se puede quitar y dejar solo la explicación.
9. **Estado**: `verificada` o `descartada` (con la razón en `notas`). Solo existen esos dos y `por_verificar`. Ids en minúscula.

## Buscar sin internet

1. En el PDF: Ctrl+F. Si una frase cruza un salto de línea con guion, busca un pedazo más corto.
2. En el TEI: `grep -c "frase" data/raw/tei/<id>.tei.xml`. Si da 0, prueba un pedazo sin citas: GROBID mete etiquetas `<ref>` a mitad de la oración (por ejemplo en "[12]").
3. Para ver en qué párrafo y sección cae una frase, abre el TEI en VS Code y búscala. Cada `<p>` es un párrafo y el `<head>` del `<div>` que lo contiene es la sección. El abstract está en `<teiHeader>`, y las tablas en `<figure type="table">` al final del `<body>`.

## Pendientes específicos

1. **q07, q08, q09 y q10**: estaban verificadas y volvieron a `por_verificar`. `seccion` menciona lugares que la evidencia no marca; el detalle está en `notas`. En q09, además, ningún párrafo tiene las tres bases (DB1 en un párrafo de Results, DB2 y DB3 en el siguiente).
2. **q13**: en jiang2021, '256-channel HD-sEMG' marca tres párrafos: Abstract, Introduction y II.B. En q04 esa misma frase se quitó por eso. Revisa si los tres responden la parte de jiang2021 (canales y sujetos).
3. **q02**: la frase de chen2020 aparece tres veces en 3.1 porque GROBID duplica texto cerca de las figuras. No cambia la evidencia; solo tenlo en cuenta.
4. **q20**:
   1. Decide si aceptas el criterio de aceptación que está en `notas`.
   2. Por la regla, `seccion` debería ser `null` en `sin_respuesta`, pero q20 la usa para ubicar su `evidencia_parcial`. q17, q47 y q48 también tienen `evidencia_parcial` y su `seccion` es `null`. Decide una forma para las cuatro.
5. **q33**: la evidencia sale de una celda de la Tabla 4 de Parajuli, que GROBID convierte en secciones. Ya está en la lista de preguntas con tablas.
6. **q53**: decide si la reformulas para que siga siendo solo de cuerpo, o si aceptas que ahora marca el abstract.
7. **Revisión rápida de verificadas**:
   1. Puntos clave: q01, q15, q16 y q24.
   2. Vistazo general: q12, q18, q27 y q28.
8. **Decisión de diseño** (paso 1 de "Siguientes pasos"): cómo cuentan recall@k y MRR en `varios_or` y `varios_and`.

## Para después: la división desarrollo/prueba

Las preguntas casi duplicadas tienen que quedar del mismo lado: q02/q67, q21/q46, q09/q29/q45, q11/q63/q64, q12/q37, q20/q33 y q15/q43/q44/q62. (q09/q45 y q29/q45 se juntan en un solo grupo porque comparten q45.)
