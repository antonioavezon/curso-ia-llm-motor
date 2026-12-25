# Guía de autoría

Cada cápsula es un archivo `autoria/<id>.py` que usa `autoria/dsl.py`. Ejemplo completo: `autoria/m1c1.py`.

- **Público:** desarrollador con experiencia que quiere dominar LLM. Se parte del concepto y se llega a lo técnico. Trato de «usted». Español latinoamericano neutro.
- **Duración:** 30 minutos = 3450 a 4000 palabras de narración, 100 a 135 segmentos, 32 a 45 escenas, 6 a 8 capítulos (`capitulo="…"`).
- **Segmentos:** frases habladas de 12 a 38 palabras. Evite las de menos de 6: la voz las dice mal. Sin símbolos, paréntesis ni código leído. Números simples en cifras; nada de «21».
- **Términos en inglés:** solo los que usa el oficio (token, prompt, embedding, fine-tuning, RAG, LoRA). Preséntelos con su sentido en español. Evite nombres propios difíciles de pronunciar.
- **Fuentes:** enseñe con palabras y ejemplos propios. No traduzca párrafos ni reproduzca tablas, figuras o código de los libros. Cada escena técnica lleva 1 a 3 referencias, con un ancla de 1 a 6 palabras que esté en esa página.
- **Exactitud:** afirme solo lo que dicen los libros o lo que es conocimiento estable. Si un dato envejece (precios, versiones, API), dígalo así: «cuando se escribió el libro».
- **Código:** corto (hasta 14 líneas y 70 caracteres), original, correcto, sin depender de versiones de bibliotecas. La narración explica la idea, no lee el código.
- **Caso:** Lumbre, Valeria y Faro son ficticios y van solo en escenas `F`. Las cifras inventadas también.
- **Ritmo:** cada capítulo abre con un problema, enseña, muestra un ejemplo y deja una decisión. Al menos dos preguntas reflexivas por cápsula.

## Frases sin ambigüedad

El alumno oye la frase una sola vez y sin verla escrita. Cada frase debe tener una sola interpretación. `revisar.py` detecta los casos marcados con (*); los demás dependen de quien escribe.

| Evite | Prefiera | Por qué |
|---|---|---|
| «treinta y uno con dos gigabytes» (*) | «treinta y uno coma dos gigabytes» | El decimal se dice con «coma» y lleva su unidad |
| «un dólar con cuarenta y cuatro» (*) | «uno coma cuarenta y cuatro dólares» | Igual para los montos |
| «entre uno y unos cincuenta» (*) | «desde uno hasta cincuenta ejemplos» | Se oye «uno coma cincuenta» |
| «lote de treinta y dos y dos mil tokens» (*) | Dos frases, cada número con su unidad | Los números se pegan |
| «E 417», «siglo diecinueve» (*) | «el código 417», «hace dos siglos» | Letras y números sueltos se confunden |
| «RAG construye…» al empezar (*) | «El sistema RAG construye…» | Una sigla inicial se oye mal |
| «si no conoce el tercero» | «si no conoce esa tasa de cambios fallidos» | Nombre la cosa; el alumno no puede volver atrás |
| «pasó de una llamada a un modelo a un sistema» | «dejó de ser una llamada y se convirtió en un sistema» | Preposiciones encadenadas |
| «botar» | «descartar» | Suena igual que «votar» |

- Una idea por frase, con sujeto y verbo. Primero el concepto y después el ejemplo.
- Toda cifra lleva su unidad, también en una enumeración.
- Lea la frase en voz alta. Si admite dos lecturas, reescríbala; no confíe en la pantalla para aclararla.
