from dsl import *

portada("Del modelo de lenguaje a la aplicación", "Módulo 1. Fundamentos de los modelos", [
 ("Un viernes por la tarde, Valeria conectó un modelo de lenguaje al centro de ayuda de su empresa. El lunes tenía una demostración que dejó a todos con la boca abierta.", .8),
 ("Cuatro meses después, el producto todavía no salía a producción. Y nadie entendía por qué.", 1.0),
 "En los próximos treinta minutos vamos a recorrer ese camino. Desde qué es, exactamente, un modelo de lenguaje, hasta cómo se planifica una aplicación que sobreviva a su primera demostración."])
lista(I, "Lo que verá en esta cápsula", [("El modelo", "Qué predice y por qué escala"), ("El cambio", "De tareas específicas a modelos generales"), ("La decisión", "Cuándo conviene construir con IA"), ("El plan", "Metas, hitos y mantenimiento"), ("La pila", "Las tres capas del oficio")], [
 "Este es el mapa. Son cinco paradas, y cada una responde una pregunta de ingeniería.",
 "> Primero, el modelo: qué está calculando realmente cuando responde.",
 "> Segundo, el cambio que hizo posible todo esto: pasar de modelos para una tarea a modelos de uso general.",
 "> Tercero, la decisión más ignorada del oficio: si conviene construir la aplicación o no.",
 "> Cuarto, el plan, con metas que se puedan medir y un mantenimiento que nadie presupuesta.",
 "> Y quinto, la pila tecnológica, para saber en qué capa va a trabajar usted."])

contraste(F, "Lumbre y su asistente", ("El equipo", "Seis personas, sin experiencia en IA"), ("El encargo", "Un asistente llamado Faro"), [
 "Nuestra historia ocurre en Lumbre, una empresa ficticia que vende software de facturación a comercios pequeños.",
 "> Valeria dirige un equipo de seis personas. Saben de servicios web, de bases de datos y de colas, pero nunca habían trabajado con modelos de lenguaje.",
 "> El encargo es construir Faro, un asistente que responda las consultas de los clientes. A lo largo del curso veremos cómo aprenden, y también cómo se equivocan."], capitulo="Qué hace un modelo de lenguaje")
codigo(I, "Predecir lo que sigue", ['contexto = "Mi color favorito es el"', '\n# El modelo asigna una probabilidad\n# a cada token de su vocabulario\nprobabilidades = {\n    "azul": 0.31,\n    "verde": 0.22,\n    "rojo": 0.18,\n    "martes": 0.0001,\n}'], [
 "Partamos por lo esencial. Un modelo de lenguaje codifica información estadística sobre uno o más idiomas. Dicho de otro modo, sabe qué tan probable es que algo aparezca en un contexto.",
 "> Si le entregamos el comienzo de una frase sobre un color favorito, el modelo no busca una respuesta en una base de datos.",
 "> Lo que hace es repartir probabilidades entre todas las continuaciones posibles. Azul recibe bastante. Verde, un poco menos. Martes, casi nada.",
 "Estas cifras son inventadas para el ejemplo, pero la forma del resultado es real: una distribución de probabilidad sobre un vocabulario completo.",
 "Guarde esta imagen, porque explica casi todo lo que viene. La creatividad, los errores y la inconsistencia nacen del mismo lugar."])
flujo(T, "La unidad de trabajo es el token", [("Texto", "Lo que escribe la persona"), ("Tokens", "Trozos: palabras o partes de palabra"), ("Números", "Posiciones en el vocabulario")], [
 "Ahora bien, el modelo no trabaja con palabras. Trabaja con tokens.",
 "> Recibe un texto, y antes de cualquier cálculo lo divide.",
 "> Cada trozo resultante es un token. Puede ser una palabra completa, una parte de una palabra o un solo carácter. Eso depende del modelo.",
 "> Después, cada token se convierte en un número, que es su posición dentro del vocabulario. El conjunto de todos los tokens que el modelo conoce es justamente eso: su vocabulario.",
 "Como referencia, en GPT-4 un token equivale, en promedio, a tres cuartos de una palabra en inglés. Cien tokens son unas setenta y cinco palabras."],
 [("aie", 40, "tokenization"), ("aie", 40, "vocabulary size")], secuencia=True)
tabla(T, "¿Por qué no usar palabras o letras?", ["Unidad", "Ventaja", "Problema"], [("Carácter", "Vocabulario mínimo", "Cada pieza dice muy poco"), ("Palabra", "Mucho significado", "Vocabulario enorme y palabras desconocidas"), ("Token", "Equilibrio entre ambos", "El conteo varía según el modelo y el idioma")], [
 "Es razonable preguntarse por qué complicarse con tokens, si ya existen las letras y las palabras.",
 "> Con caracteres, el vocabulario es pequeño, pero cada pieza aporta poco significado.",
 "> Con palabras ocurre lo contrario. Cada pieza significa mucho, pero hay demasiadas, y siempre aparece una que el modelo no conoce.",
 "> El token es el punto medio. Permite dividir una palabra nueva en partes conocidas, y así deducir su estructura.",
 "Para usted esto tiene una consecuencia muy concreta: los proveedores cobran por token, y los límites de contexto se miden en tokens. El mismo mensaje puede costar distinto según el idioma."],
 [("aie", 41, "meaningful components"), ("aie", 41, "unknown words")])
contraste(T, "Dos familias de modelos", ("Enmascarado", "Completa un espacio usando lo que hay a ambos lados"), ("Autorregresivo", "Predice el siguiente token usando solo lo anterior"), [
 "Existen dos grandes tipos de modelo de lenguaje, y se distinguen por la información que pueden mirar.",
 "> El modelo enmascarado rellena espacios en blanco. Ve lo que está antes y lo que está después. Se usa sobre todo en tareas que no generan texto, como clasificar o analizar sentimientos.",
 "> El modelo autorregresivo solo mira hacia atrás. Predice el siguiente token, lo agrega al texto, y vuelve a predecir. Así, paso a paso, produce párrafos completos.",
 "Cuando en este curso digamos modelo de lenguaje, sin más detalles, hablaremos del segundo tipo. Es el que está detrás de los asistentes que usted conoce."],
 [("aie", 41, "Masked language model"), ("aie", 42, "Autoregressive language model")])
contraste(T, "Una máquina de completar", ("Completar", "Continuar un texto de manera probable"), ("Conversar", "Entender una pregunta y responderla"), [
 "Un modelo autorregresivo es, en el fondo, una máquina de completar texto. Suena modesto, pero es una idea muy poderosa.",
 "> Traducir, resumir, programar o clasificar un correo pueden plantearse como tareas de completar. Basta con escribir un comienzo cuya continuación natural sea la respuesta.",
 "> Pero completar no es lo mismo que conversar. Si usted le hace una pregunta a un modelo sin más preparación, podría continuar con otra pregunta, porque en internet las preguntas suelen aparecer juntas.",
 "Para que responda como un asistente hace falta un entrenamiento adicional, que veremos en la próxima cápsula.",
 "Y una advertencia que conviene repetir desde el primer día: una continuación es una predicción basada en probabilidades. Nadie garantiza que sea correcta."],
 [("aie", 43, "completion machine"), ("aie", 44, "not guaranteed to be correct"), ("aie", 45, "completion isn’t the same")])

pregunta("¿Por qué los modelos de lenguaje crecieron tanto, y otros no?", "La respuesta está en los datos.", [
 ("Aquí hay un misterio interesante. Existen modelos para detectar objetos, para recomendar películas y para pronosticar el clima. ¿Por qué fueron los de lenguaje los que crecieron hasta cambiar la industria?", 2.5)], capitulo="Por qué escalaron")
contraste(T, "El cuello de botella eran las etiquetas", ("Supervisión", "Personas etiquetan cada ejemplo"), ("Autosupervisión", "El propio texto contiene la respuesta"), [
 "La respuesta está en cómo aprenden.",
 "> En el aprendizaje supervisado, alguien debe etiquetar cada ejemplo. Esta transacción es fraude, esta no. Es un proceso lento y caro, y se vuelve carísimo cuando la etiqueta requiere a un especialista.",
 "> Los modelos de lenguaje evitan ese problema con la autosupervisión. La etiqueta ya viene dentro del dato, porque el token siguiente es la respuesta correcta.",
 "Cada libro, cada artículo y cada conversación se transforma en material de entrenamiento, sin que nadie tenga que marcar nada."],
 [("aie", 45, "self-"), ("aie", 47, "infer labels from the input")])
codigo(I, "Una frase, muchos ejemplos", ['frase = ["El", "pedido", "llegó", "tarde"]', '\nejemplos = []\nfor i in range(1, len(frase)):\n    entrada = frase[:i]\n    objetivo = frase[i]\n    ejemplos.append((entrada, objetivo))', '\n# (["El"], "pedido")\n# (["El", "pedido"], "llegó")\n# (["El", "pedido", "llegó"], "tarde")'], [
 "Veámoslo en código, con una frase de cuatro palabras. Para simplificar, trataremos cada palabra como si fuera un token.",
 "> Empezamos con la secuencia completa.",
 "> Luego la recorremos. En cada paso, lo que va hasta ese punto es la entrada, y lo que sigue es el objetivo.",
 "> De una sola frase obtenemos tres ejemplos de entrenamiento, y sin intervención humana.",
 "Multiplique esa idea por buena parte del texto disponible en la web, y entenderá de dónde salió la escala. En la práctica también se agregan marcas de inicio y de término, para que el modelo aprenda cuándo detenerse."],
 nota="El token siguiente es la etiqueta: por eso no hace falta marcar los datos a mano.")
lista(T, "¿Qué significa «grande»?", [("Parámetros", "Variables que el modelo ajusta al entrenar"), ("Más parámetros", "Más capacidad de aprender"), ("Más datos", "Necesarios para aprovechar esa capacidad")], [
 "De ahí viene la palabra grande, en modelo grande de lenguaje. Suele medirse por la cantidad de parámetros.",
 "> Un parámetro es una variable interna que se actualiza durante el entrenamiento. Piense en millones o miles de millones de perillas que se van ajustando.",
 "> En general, mientras más parámetros tiene un modelo, mayor es su capacidad de aprender comportamientos.",
 "> Pero esa capacidad necesita alimento. Un modelo grande entrenado con pocos datos desperdicia cómputo, y uno pequeño podría rendir igual o mejor.",
 "Además, grande es una palabra que envejece rápido. Lo que impresionaba hace pocos años, hoy se considera pequeño."],
 [("aie", 49, "parameters")])

flujo(T, "Más allá del texto", [("Modelo de lenguaje", "Texto que predice texto"), ("Modelo multimodal", "Combina texto, imagen, audio o video"), ("Modelo fundacional", "Base general para construir encima")], [
 "Hasta aquí hablamos de texto. Pero las aplicaciones reales también reciben fotografías, audios y documentos escaneados.",
 "> El modelo de lenguaje trabaja con texto y genera texto.",
 "> El modelo multimodal acepta más de un tipo de dato. Puede predecir el siguiente token considerando, por ejemplo, una imagen junto a una instrucción escrita.",
 "> Para englobar a ambos se usa el término modelo fundacional. Fundacional, porque es importante, y porque sirve de cimiento para construir otras cosas."],
 [("aie", 51, "multimodal model"), ("aie", 53, "foundation models")], capitulo="Modelos fundacionales")
contraste(T, "De una tarea a muchas", ("Antes", "Un modelo de sentimiento no sabía traducir"), ("Ahora", "El mismo modelo hace ambas cosas"), [
 "Este cambio es más profundo de lo que parece.",
 "> Antes, los modelos se desarrollaban para una tarea específica. Uno entrenado para detectar sentimientos no podía traducir, y viceversa.",
 "> Un modelo fundacional puede hacer ambas tareas razonablemente bien, sin entrenamiento adicional. Después, usted decide cuánto adaptarlo a su caso.",
 "Para un equipo de desarrollo, esto invierte el orden del trabajo. Ya no se parte recolectando datos para entrenar. Se parte probando un modelo que ya existe."],
 [("aie", 53, "general-purpose models")])
lista(T, "Tres formas de adaptar un modelo", [("Prompt engineering", "Instrucciones y ejemplos detallados"), ("RAG", "Conectar el modelo a una fuente de datos"), ("Fine-tuning", "Seguir entrenando con datos propios")], [
 "¿Y cómo se adapta un modelo general a un problema particular? Hay tres técnicas que usted va a dominar en este curso.",
 "> La primera es el prompt engineering: escribir instrucciones claras, con ejemplos del resultado que se espera.",
 "> La segunda es RAG, o generación aumentada por recuperación. Consiste en entregarle al modelo información de una base de datos, junto con la pregunta.",
 "> La tercera es el fine-tuning, o ajuste fino. Aquí sí se modifica el modelo, porque se continúa su entrenamiento con un conjunto de datos propio.",
 "Ninguna es mejor en abstracto. Se combinan, y la gracia está en saber cuál probar primero. Una pista: casi siempre, la más barata."],
 [("aie", 55, "prompt engineering"), ("aie", 56, "connect the model to a database")])
contraste(T, "Dos grupos, una diferencia clave", ("Sin tocar los pesos", "Prompts y contexto"), ("Cambiando los pesos", "Ajuste fino"), [
 "Conviene agrupar esas técnicas según una pregunta muy simple: ¿se modifican los pesos del modelo?",
 "> Las técnicas basadas en prompts no los tocan. Son más fáciles de empezar, requieren menos datos, y permiten probar varios modelos en una tarde.",
 "> El ajuste fino sí los cambia. Es más complejo y necesita más datos, pero puede mejorar de forma importante la calidad, la latencia y el costo.",
 "Muchas aplicaciones exitosas se construyeron solo con el primer grupo. El segundo aparece cuando el primero ya mostró su techo."],
 [("aie", 109, "without updating the model weights"), ("aie", 110, "without changing model weights")])

tabla(T, "Dónde se está usando", ["Patrón", "Ejemplo", "Qué vigilar"], [("Programación", "Completar y explicar código", "Errores que parecen correctos"), ("Asistentes", "Soporte y guía de productos", "Respuestas inventadas"), ("Resumen", "Condensar documentos y reuniones", "Omisiones importantes"), ("Automatización", "Completar pasos de un proceso", "Acciones difíciles de deshacer")], [
 "Con esas técnicas se han construido miles de aplicaciones. Muchas caen en unos pocos patrones que conviene reconocer, porque cada uno falla de una manera propia.",
 "> La programación es uno de los usos más populares. El riesgo está en el código que parece correcto, pasa una revisión rápida, y falla en un caso extremo.",
 "> Los asistentes conversacionales son muy comunes en las empresas, sobre todo en atención de clientes. Aquí el peligro es una respuesta inventada, dicha con mucha seguridad.",
 "> La agregación de información resume documentos, correos y reuniones. El error más dañino no es lo que dice, sino lo que deja fuera.",
 "> Y la automatización de procesos va un paso más allá, porque el sistema actúa. Si se equivoca, puede que no exista un botón para deshacer.",
 "Cuando evalúe una idea, ubíquela primero en uno de estos patrones. Le dirá qué medir, y también qué podría salir mal."],
 [("aie", 72, "most popular use case"), ("aie", 82, "customer support bots"), ("aie", 84, "information aggregation")])
contraste(F, "Lunes de demostración", ("El entusiasmo", "Faro respondía casi todo"), ("La pregunta incómoda", "¿Y para qué lo queremos?"), [
 "Volvamos a Lumbre. La demostración del lunes fue un éxito.",
 "> Faro respondía casi cualquier cosa, con buen tono y en segundos. La gerencia quería publicarlo esa misma semana.",
 ("> Entonces la encargada de soporte hizo una pregunta incómoda. ¿Qué problema estamos resolviendo, exactamente?", .8),
 "Nadie tenía una respuesta precisa. Y esa ausencia iba a costarles varios meses."], capitulo="¿Conviene construirlo?")
lista(T, "¿Por qué construir una aplicación de IA?", [("Supervivencia", "Un competidor con IA podría reemplazarlo"), ("Oportunidad", "Mejorar ingresos o productividad"), ("Exploración", "No quedar atrás, si puede costearlo")], [
 "Antes de escribir código, conviene saber por qué se construye. Hay tres motivos habituales, ordenados del riesgo más alto al más bajo.",
 "> El primero es la supervivencia. Si alguien con inteligencia artificial puede volver obsoleto su negocio, el proyecto es prioritario.",
 "> El segundo es la oportunidad: vender más, atender mejor o trabajar más rápido. Es el motivo de la mayoría de las empresas.",
 "> El tercero es la exploración. Todavía no sabe dónde encaja, pero no quiere quedarse atrás. Es legítimo, siempre que el presupuesto lo permita.",
 "El motivo también orienta otra decisión: construir o comprar. Si está en juego la supervivencia, quizás no convenga depender de un tercero. Si busca productividad, comprar puede ahorrarle tiempo y dinero."],
 [("aie", 88, "ordered from"), ("aie", 89, "buy options")])
tabla(T, "Qué papel cumple la IA en el producto", ["Pregunta", "Si es así…", "Exige…"], [("¿Es crítica?", "Sin IA, el producto no funciona", "Mucha más precisión"), ("¿Es reactiva?", "Responde a una petición", "Baja latencia"), ("¿Es proactiva?", "Aparece sin que la pidan", "Más calidad, o molesta"), ("¿Es dinámica?", "Se adapta con el uso", "Actualización continua")], [
 "Con el motivo claro, defina qué papel cumplirá la inteligencia artificial. Estas preguntas cambian los requisitos.",
 "> ¿Es crítica o complementaria? Si el producto no funciona sin ella, la tolerancia al error baja. Si es un complemento, las personas perdonan más.",
 "> ¿Es reactiva? Entonces responde a algo que el usuario hizo, y normalmente tiene que ser rápida.",
 "> ¿Es proactiva? Aparece sin que nadie la llame. Puede calcularse con anticipación, pero si su calidad es baja, se percibe como una intrusión.",
 "> ¿Es dinámica o estática? Una función dinámica se adapta de manera continua con la retroalimentación. Una estática se actualiza cada cierto tiempo.",
 "Faro era reactivo y complementario. Si fallaba, el cliente todavía podía hablar con una persona. Eso les daba un margen que no habían notado."],
 [("aie", 90, "Critical or complementary"), ("aie", 91, "higher quality bar")])
flujo(T, "Gatear, caminar, correr", [("Gatear", "Una persona interviene siempre"), ("Caminar", "La IA trata con empleados"), ("Correr", "Más autonomía, incluso con clientes")], [
 "Falta definir el papel de las personas. Una forma prudente de avanzar es aumentar la automatización por etapas.",
 "> En la primera, la participación humana es obligatoria. El modelo sugiere, y una persona decide.",
 "> En la segunda, el sistema interactúa directamente, pero solo con empleados de la empresa.",
 "> En la tercera, aumenta la autonomía, y eso puede incluir conversar con usuarios externos.",
 "Lo interesante es cómo se decide el paso siguiente: con evidencia. Si los agentes de soporte aceptan casi todas las sugerencias sin cambiarlas, hay una buena razón para automatizar los casos simples."],
 [("aie", 92, "human-in-the-loop"), ("aie", 92, "Crawl means human involvement")], secuencia=True)
pregunta("¿En qué etapa debería estar hoy su próxima función con IA?", "¿Y qué evidencia le permitiría avanzar?", [
 ("Piense en una idea que tenga en mente. ¿Debería gatear, caminar o correr? ¿Y qué dato concreto le permitiría pasar a la etapa siguiente?", 2.5)])
lista(T, "¿Qué lo hace difícil de copiar?", [("Tecnología", "Muy parecida entre competidores"), ("Datos", "El uso genera una ventaja propia"), ("Distribución", "Suele favorecer a las grandes")], [
 "Hay una pregunta más, y es estratégica. Si construir es fácil para usted, también lo es para los demás. ¿Qué protege a su producto?",
 "> La tecnología base suele ser similar, porque muchos parten de los mismos modelos fundacionales.",
 "> Los datos son otra historia. Si usted llega primero y aprende del uso real, puede mejorar de un modo que otros no pueden copiar.",
 "> La distribución, es decir, la capacidad de llegar a los clientes, suele estar en manos de las empresas grandes.",
 "Por eso, un equipo pequeño gana cuando convierte cada conversación en aprendizaje. Volveremos sobre esta idea al final del curso."],
 [("aie", 94, "distribution")])

contraste(F, "La meta que faltaba", ("Meta original", "Que Faro responda bien"), ("Meta corregida", "Resolver el 40 % de las consultas simples"), [
 "En Lumbre, Valeria reunió al equipo y borró la pizarra.",
 "> La meta original decía que Faro debía responder bien. Era imposible saber si la habían cumplido.",
 "> La nueva meta decía: resolver el 40 % de las consultas simples, sin aumentar los reclamos. Ahora había algo que medir."], capitulo="Metas e hitos")
lista(T, "El umbral de utilidad", [("Negocio", "Qué parte del trabajo resuelve"), ("Calidad", "Qué tan buenas son las respuestas"), ("Latencia", "Cuánto espera la persona"), ("Costo", "Cuánto vale cada petición")], [
 "Definir el éxito es responder una pregunta: ¿qué tan bueno debe ser el sistema para que resulte útil? Ese es el umbral de utilidad.",
 "> Parta por el negocio. Qué porcentaje de mensajes se automatiza, cuántos más se atienden, y cuánto trabajo se ahorra.",
 "> Siga con la calidad de las respuestas. Es la más difícil de medir, y le dedicaremos dos cápsulas completas.",
 "> Luego, la latencia. Aquí conviene separar el tiempo hasta el primer token, del tiempo que toma cada token siguiente.",
 "> Y por último, el costo de cada petición. Una función puede ser excelente y, aun así, no pagarse sola.",
 "Lo aceptable depende del contexto. Si hoy una persona demora una hora en contestar, una respuesta en diez segundos ya es una mejora enorme."],
 [("aie", 95, "how will you measure success"), ("aie", 96, "usefulness threshold"), ("aie", 96, "time to first token")])
codigo(I, "La meta, escrita como código", ['umbral = {\n    "resueltas_sin_humano": 0.40,\n    "respuestas_correctas": 0.90,\n    "primer_token_ms": 1500,\n    "costo_por_consulta": 0.02,\n}', '\ndef listo_para_publicar(medido):\n    calidad = (\n        medido["resueltas"] >= umbral["resueltas_sin_humano"]\n        and medido["correctas"] >= umbral["respuestas_correctas"]\n    )\n    return calidad and medido["costo"] <= umbral["costo_por_consulta"]'], [
 "Una buena práctica es escribir el umbral en un lugar donde no se pueda ignorar: el repositorio.",
 "> Aquí tenemos cuatro valores acordados con el negocio. Son inventados, pero cada uno tiene una unidad y un número.",
 "> Y una función que responde si estamos listos para publicar. No pregunta si la demostración gustó. Pregunta si los datos alcanzan.",
 "Cuando alguien proponga publicar porque se ve bien, usted ya tiene la conversación preparada."],
 nota="Los valores son un ejemplo. Lo importante es acordarlos antes de medir.")
cifras(F, "Lo que mostró la primera medición", [("22 %", "de consultas resueltas"), ("9 de 100", "respuestas inventadas"), ("3 s", "hasta el primer token")], [
 "El equipo tomó cien consultas reales, les quitó los datos personales, y midió.",
 "> Faro resolvía el 22 % sin ayuda. Era poco más de la mitad de lo que necesitaban.",
 "> Nueve de cada cien respuestas contenían información inventada, dicha con total seguridad.",
 "> Y tardaba tres segundos en empezar a responder. La demostración había escondido los tres problemas."])
barras(T, "La última milla", "Meses de trabajo", [("Llegar al 80 %", 1), ("Superar el 95 %", 4)], "El primer tramo es rápido; el último, no", [
 "Esto no le pasa solo a una empresa ficticia. Construir una demostración puede tomar un fin de semana. Un producto puede tomar meses, o años.",
 "> El libro cita el caso de una red profesional muy conocida. En un mes alcanzó el 80 % de la experiencia que buscaba. Superar el 95 % le tomó cuatro meses más.",
 "> El avance inicial engaña, porque las capacidades del modelo ya vienen incluidas. Lo que falta son los casos extraños, las alucinaciones y los detalles del producto. Es decir, casi todo el trabajo.",
 "Si va a comprometer una fecha, no proyecte la velocidad de la primera semana. Es el error de estimación más común en este oficio."],
 [("aie", 97, "last mile"), ("aie", 97, "It took them one month"), ("aie", 98, "surpass 95%")], destaca=1)
flujo(T, "Primero mida lo que ya existe", [("Evaluar", "Probar modelos disponibles"), ("Comparar", "Distancia hasta la meta"), ("Decidir", "Seguir, ajustar o abandonar")], [
 "Entonces, ¿por dónde se empieza a planificar? Por evaluar lo que ya está disponible.",
 "> Mida los modelos existentes con sus propios casos. Mientras más capaces sean de fábrica, menos trabajo tendrá por delante.",
 "> Compare el resultado con su meta. Si un modelo ya resuelve la mitad de lo que necesita, el esfuerzo es muy distinto a partir de cero.",
 "> Y decida con honestidad. A veces, después de medir, la conclusión es que el costo de llegar al umbral supera el beneficio. Abandonar a tiempo también es una buena decisión de ingeniería."],
 [("aie", 96, "Evaluate existing models"), ("aie", 97, "goals will change after evaluation")], secuencia=True)

tabla(T, "El suelo se mueve", ["Cambio", "Lo bueno", "Lo que exige"], [("Mejores modelos", "Más capacidad", "Volver a evaluar"), ("Precios que bajan", "Menor costo", "Revisar construir o comprar"), ("API similares", "Cambiar es más fácil", "Ajustar prompts y datos"), ("Regulación", "Reglas más claras", "Adaptarse, a veces de golpe")], [
 "Y cuando el producto por fin funciona, empieza otra etapa: el mantenimiento. En este campo tiene una dificultad adicional, porque la base sobre la que usted construye cambia muy rápido.",
 "> Aparecen modelos mejores. Es una buena noticia, pero obliga a evaluar otra vez.",
 "> Los precios cambian. Algo que decidió construir internamente porque era más barato, puede dejar de serlo en pocos meses.",
 "> Las interfaces de los proveedores se parecen cada vez más, y eso facilita cambiar de modelo. Pero cada uno tiene sus mañas. Habrá que ajustar los prompts y los flujos.",
 "> Y está la regulación, sobre todo en datos personales y propiedad intelectual. Es el cambio más difícil de anticipar."],
 [("aie", 98, "Maintenance"), ("aie", 99, "cost-benefit analysis"), ("aie", 100, "versioning and evaluation")], capitulo="Mantener y trabajar en capas")
contraste(I, "Diseñe para reemplazar", ("Acoplado", "El proveedor aparece en todo el código"), ("Desacoplado", "Una sola interfaz propia"), [
 "¿Qué puede hacer hoy para sufrir menos mañana? Diseñe pensando en reemplazar.",
 "> Si las llamadas al proveedor están repartidas por todo el código, cada cambio será una pequeña cirugía.",
 "> Si existe una sola interfaz propia, cambiar de modelo es una tarea acotada. Y si además tiene pruebas de evaluación automáticas, sabrá en minutos si el reemplazo sirve."])
codigo(I, "Una interfaz propia y pequeña", ['class Modelo:\n    """Contrato mínimo. El resto del sistema\n    no sabe qué proveedor hay detrás."""\n    def generar(self, mensajes, **opciones):\n        raise NotImplementedError', '\nclass ModeloDePrueba(Modelo):\n    def generar(self, mensajes, **opciones):\n        return "respuesta fija para las pruebas"', '\ndef responder(modelo, pregunta):\n    return modelo.generar([{"rol": "usuario", "texto": pregunta}])'], [
 "El patrón es sencillo, y seguramente ya lo ha usado con bases de datos.",
 "> Definimos un contrato mínimo: recibir mensajes y generar una respuesta.",
 "> Creamos una versión falsa para las pruebas. Es rápida, gratuita y siempre responde igual.",
 "> Y la aplicación solo conoce el contrato. Cambiar de proveedor significa escribir otra clase, no reescribir el producto.",
 "No hace falta una biblioteca enorme para lograr esto. Muchas veces, veinte líneas propias son más fáciles de entender y de mantener."],
 nota="Separar el proveedor desde el primer día cuesta poco y evita rehacer trabajo.")
lista(T, "Las tres capas de la pila", [("Aplicación", "Prompts, contexto, evaluación e interfaz"), ("Modelo", "Entrenamiento, ajuste, datos e inferencia"), ("Infraestructura", "Servir modelos, cómputo y monitoreo")], [
 "Ahora ubiquemos todo esto en un mapa del oficio. Cualquier aplicación de inteligencia artificial se apoya en tres capas.",
 "> Arriba, el desarrollo de la aplicación. Buenos prompts, el contexto necesario, una evaluación rigurosa y una buena interfaz.",
 "> Al centro, el desarrollo del modelo. Aquí viven el entrenamiento, el ajuste fino, la ingeniería de datos y la optimización de la inferencia.",
 "> Abajo, la infraestructura: servir los modelos, administrar datos y cómputo, y monitorear.",
 "Lo habitual es partir por la capa superior, y bajar solo cuando hace falta. La mayoría de los equipos baja demasiado pronto."],
 [("aie", 103, "three layers"), ("aie", 104, "Application development"), ("aie", 104, "Infrastructure")])
tabla(T, "Qué cambia frente al aprendizaje automático clásico", ["Tema", "Antes", "Con modelos fundacionales"], [("Punto de partida", "Entrenar un modelo", "Adaptar uno existente"), ("Tamaño", "Modelos moderados", "Más cómputo y latencia"), ("Salidas", "Acotadas", "Abiertas y difíciles de evaluar")], [
 "Si usted viene del aprendizaje automático clásico, buena parte de lo que sabe sigue vigente. Pero hay tres diferencias importantes.",
 "> Ya no se parte entrenando un modelo propio. Se parte de uno que entrenó alguien más, y el trabajo se concentra en adaptarlo.",
 "> Los modelos son más grandes. Consumen más recursos y demoran más, así que optimizar importa mucho.",
 "> Y sus salidas son abiertas. Eso los hace flexibles, pero convierte la evaluación en un problema mucho mayor.",
 "Fíjese en el patrón: menos desarrollo de modelos, y más adaptación y evaluación. Ese es el centro del oficio, y de este curso."],
 [("aie", 108, "model adaptation"), ("aie", 109, "bigger problem")])
contraste(T, "¿Hay que saber aprendizaje automático?", ("No es requisito", "Puede construir aplicaciones sin entrenar"), ("Sigue siendo valioso", "Amplía sus herramientas y ayuda a diagnosticar"), [
 "Una duda frecuente entre desarrolladores: ¿necesito aprender aprendizaje automático para trabajar en esto?",
 "> Para empezar, no. Hay aplicaciones muy exitosas creadas por personas que nunca han entrenado una red neuronal.",
 "> Pero ese conocimiento sigue siendo útil. Le da más herramientas, y le ayuda a entender qué ocurre cuando el modelo no se comporta como espera.",
 "Por eso la próxima cápsula abre el capó. No para entrenar un modelo desde cero, sino para que sus decisiones tengan fundamento."],
 [("aie", 111, "no longer a must-have")])

contraste(F, "El plan de Valeria", ("Semana 1", "Medir con cien consultas reales"), ("Mes 1", "Faro sugiere y una persona responde"), [
 "¿Cómo terminó esta parte de la historia? Lumbre no publicó el asistente esa semana.",
 "> El equipo dedicó los primeros días a armar un conjunto de consultas reales, para medir siempre con la misma vara.",
 "> Durante el primer mes, Faro solo sugirió respuestas a los agentes de soporte. Ellos decidían si las usaban, y cada corrección quedaba registrada.",
 "No fue tan vistoso como la demostración. Pero por primera vez sabían dónde estaban, y cuánto les faltaba."], capitulo="Llévelo a la práctica")
codigo(I, "¿Cuánto cuesta una consulta?", ['tokens_entrada = 1800\ntokens_salida = 250', '\n# Precio por millón de tokens (inventado)\nprecio_entrada = 2.0\nprecio_salida = 8.0', '\ncosto = (tokens_entrada * precio_entrada\n         + tokens_salida * precio_salida) / 1e6\nprint(costo)            # 0.0056\nprint(costo * 60_000)   # 336.0 al mes'], [
 "Antes de cerrar, hagamos una cuenta que todo equipo debería hacer la primera semana: cuánto cuesta responder una consulta.",
 "> Necesita dos cantidades. Los tokens que entran, que incluyen las instrucciones, el contexto y la pregunta. Y los tokens que salen, que son la respuesta.",
 "> También necesita dos precios, porque muchos proveedores cobran distinto la entrada y la salida. Aquí usamos valores inventados. Los reales cambian seguido, así que búsquelos el día que haga el cálculo.",
 "> Multiplique, sume, y divida por un millón. En este ejemplo, cada consulta cuesta poco más de medio centavo. Con sesenta mil consultas al mes, son 336 dólares.",
 "Fíjese en algo curioso. La salida es una fracción pequeña de los tokens, y aun así explica más de un tercio del costo, porque cada uno es más caro. Por eso conviene medir las dos por separado.",
 "Con esta función en su repositorio, cada cambio de prompt tiene un precio visible. Agregar un ejemplo a las instrucciones ya no parece gratis, y a veces igual vale la pena."],
 nota="Los precios son inventados: reemplácelos por los de su proveedor.")
tabla(I, "Cómo armar una buena muestra", ["Tipo de caso", "Cuántos de cien", "Para qué sirve"], [("Frecuentes", "60", "Medir lo que ocurre todos los días"), ("Difíciles", "20", "Descubrir los límites"), ("Fuera de tema", "10", "Comprobar que sabe negarse"), ("Delicados", "10", "Evitar daños reales")], [
 "La otra tarea de la primera semana es reunir casos para medir. Y no da lo mismo cuáles elija. Esta es una mezcla razonable para comenzar, no una regla fija.",
 "> Seis de cada diez deberían ser casos frecuentes. Si falla en lo cotidiano, nada más importa.",
 "> Dos de cada diez, casos difíciles: preguntas ambiguas, mal escritas, o que combinan dos problemas a la vez.",
 "> Agregue algunos fuera de tema. Un buen asistente también reconoce lo que no le corresponde responder.",
 "> Y reserve un espacio para los delicados, donde un error le costaría dinero o confianza a una persona.",
 "Anote junto a cada caso qué respuesta consideraría aceptable. Escribir ese criterio es incómodo, porque obliga al equipo a ponerse de acuerdo. Pero es justamente ahí donde aparecen las diferencias que, de otro modo, se descubrirían en producción."])
contraste(F, "El desacuerdo que valió la pena", ("Soporte decía", "Una respuesta correcta basta"), ("Legal decía", "Falta citar la política"), [
 "En Lumbre, ese ejercicio provocó una discusión inesperada.",
 "> Para el equipo de soporte, bastaba con que la respuesta fuera correcta.",
 "> Para el área legal, una respuesta sobre reembolsos sin la política a la vista era un riesgo.",
 "Tardaron una tarde en acordar el criterio. Fue la tarde mejor invertida del proyecto, porque cambió el diseño: desde entonces, Faro tendría que mostrar sus fuentes."])
lista(I, "Su lista para esta semana", [("Motivo", "Una frase sobre por qué construirlo"), ("Papel", "Crítico o complementario, reactivo o proactivo"), ("Umbral", "Cuatro números acordados"), ("Muestra", "Cincuenta a cien casos reales"), ("Etapa", "Gatear, caminar o correr")], [
 "Es su turno. Tome una idea que le interese, y complete cinco puntos antes de escribir la primera línea de código.",
 "> Escriba el motivo en una sola frase. Si no le sale, todavía no hay proyecto.",
 "> Defina el papel que cumplirá la inteligencia artificial dentro del producto.",
 "> Acuerde un umbral con cuatro números: negocio, calidad, latencia y costo.",
 "> Reúna entre cincuenta y cien casos reales, y proteja los datos personales.",
 "> Y elija la etapa inicial. En caso de duda, empiece gateando."])
cierre("Lo que se lleva de esta cápsula", ["Un modelo predice: no consulta ni garantiza", "Adaptar viene antes que entrenar", "Una demostración no es un producto", "Mida antes de prometer"], [
 "Cerremos con cuatro ideas.",
 "> Un modelo de lenguaje predice el siguiente token. No consulta una verdad, y no garantiza que lo que dice sea correcto.",
 "> Hoy el trabajo comienza adaptando un modelo que ya existe, y no entrenando uno nuevo.",
 "> Una demostración se construye en días. Un producto se gana en la última milla.",
 ("> Y antes de prometer una fecha, mida. Su umbral de utilidad es su mejor argumento.", 1.0),
 ("En la próxima cápsula veremos qué ocurre dentro del modelo entre su pregunta y la respuesta. Nos vemos ahí.", 1.5)],
 [("aie", 126, "whether you should build it"), ("aie", 97, "last mile")])
guardar("m1c1")

preguntas("m1c1", [
 (5, "Un proveedor cobra por token. ¿Qué debe considerar al estimar el costo de un mismo texto?", "Que el número de tokens depende del modelo y del idioma", "Que un token equivale siempre a una palabra", "Que solo se cuentan los tokens de la respuesta", "La división en tokens la decide cada modelo. Conviene medirla con el tokenizador real y no suponer una equivalencia fija."),
 (7, "Necesita clasificar textos mirando lo que está antes y después de cada palabra. ¿Qué tipo de modelo se diseñó para eso?", "Enmascarado", "Autorregresivo", "Generativo multimodal", "El modelo enmascarado usa el contexto de ambos lados; el autorregresivo solo mira lo anterior."),
 (10, "¿Qué permitió entrenar modelos de lenguaje con enormes cantidades de texto?", "Que la etiqueta sale del propio texto", "Que miles de personas etiquetaron cada frase", "Que los modelos dejaron de necesitar datos", "En la autosupervisión, el token siguiente es la respuesta correcta. Así desaparece el cuello de botella del etiquetado."),
 (20, "Una función sugiere textos sin que el usuario la llame. ¿Qué exigencia aumenta?", "La calidad, porque un error se percibe como intrusión", "La velocidad de respuesta en milisegundos", "El tamaño del modelo", "Lo proactivo puede calcularse antes, pero como nadie lo pidió, la tolerancia a la mala calidad es menor."),
 (28, "Su equipo logró el 80 % de la calidad en un mes y promete el 95 % en una semana más. ¿Qué le diría?", "Que el último tramo suele tomar mucho más tiempo", "Que es una estimación razonable", "Que basta con usar un modelo más grande", "Es el problema de la última milla: el progreso inicial no predice el esfuerzo restante."),
 (33, "¿Por dónde conviene empezar en la pila de una aplicación de IA?", "Por la capa de aplicación, y bajar si hace falta", "Por la infraestructura de GPU", "Por entrenar un modelo propio", "Con modelos disponibles, se parte por prompts, contexto y evaluación. Las capas inferiores se abordan cuando son necesarias.")],
[(8, "¿Por qué un modelo sin ajuste posterior podría contestar una pregunta con otra pregunta?", "Porque completa el texto de la forma más probable", "Porque no entiende signos de interrogación", "Porque tiene bloqueadas las respuestas", "Completar no es conversar. Sin entrenamiento adicional, el modelo continúa el texto según patrones aprendidos."),
 (12, "Entrena un modelo muy grande con pocos datos. ¿Qué resultado es más probable?", "Desperdicio de cómputo frente a uno más pequeño", "Mejor calidad garantizada, sin importar los datos", "Menor latencia", "Más parámetros aumentan la capacidad, pero hacen falta datos suficientes para aprovecharla."),
 (16, "¿Qué distingue al ajuste fino de las técnicas basadas en prompts?", "Modifica los pesos del modelo", "Siempre es más barato y rápido de aplicar", "No necesita datos", "Los prompts y el contexto adaptan el comportamiento sin tocar los pesos."),
 (19, "Su negocio podría quedar obsoleto por competidores con IA. ¿Qué implica para construir o comprar?", "Podría convenir desarrollarlo internamente", "Siempre conviene comprar la solución más conocida", "Conviene esperar a que baje el precio", "Si está en juego la continuidad, depender de un tercero puede ser un riesgo estratégico."),
 (21, "Los agentes de soporte aceptan casi todas las sugerencias sin editarlas. ¿Qué paso es coherente?", "Automatizar los casos simples", "Eliminar toda medición, porque ya es confiable", "Volver a la etapa inicial", "La aceptación alta es evidencia para aumentar la autonomía de forma gradual."),
 (25, "¿Cuál de estos es un umbral de utilidad bien definido?", "Resolver el 40 % de las consultas simples sin más reclamos", "Que las respuestas se vean profesionales y tengan un tono siempre amable", "Usar el modelo más nuevo", "Un umbral necesita un número y una condición que se puedan comprobar."),
 (30, "Un proveedor baja sus precios a la mitad. ¿Qué corresponde hacer?", "Revisar otra vez el análisis de construir o comprar", "Ignorarlo, porque la decisión ya se tomó", "Migrar de inmediato sin pruebas", "La mejor opción de hoy puede dejar de serlo. Se reevalúa con costos y con pruebas.")])

material("m1c1", "Un modelo predice el siguiente token. Convertir esa capacidad en un producto útil es un trabajo de adaptación, medición y mantenimiento.",
 ["Los modelos de lenguaje actuales son de uso general: el mismo modelo puede resumir, traducir o clasificar sin entrenamiento adicional. Eso invierte el orden habitual del desarrollo. Antes se partía reuniendo datos para entrenar; hoy se parte probando un modelo existente y midiendo cuánto falta para que resulte útil.",
  "Esa facilidad inicial tiene una trampa. Una demostración convincente puede tomar un fin de semana, pero los casos extraños, las respuestas inventadas y los detalles de la experiencia concentran la mayor parte del esfuerzo. Quien planifica con la velocidad de la primera semana casi siempre se equivoca."],
 [("Token", "Unidad de trabajo del modelo: una palabra, una parte de ella o un carácter."), ("Autosupervisión", "El propio texto entrega la etiqueta: el token que sigue."), ("Modelo fundacional", "Modelo general, de texto o multimodal, sobre el que se construye."), ("Adaptación", "Prompts, recuperación de contexto o ajuste fino."), ("Umbral de utilidad", "Qué tan bueno debe ser para que valga la pena."), ("Última milla", "El tramo lento entre una demostración y un producto.")],
 [("De la probabilidad a la respuesta", ["Un modelo autorregresivo calcula, en cada paso, una distribución de probabilidad sobre todo su vocabulario. Elige un token, lo agrega al texto y repite. No consulta una base de conocimientos ni verifica lo que afirma, y por eso puede equivocarse con total fluidez.", "Esta mecánica explica tres comportamientos que verá a diario: la misma pregunta puede producir respuestas distintas, un pequeño cambio en la instrucción puede alterar el resultado, y una frase muy segura puede ser falsa."],
   'frase = ["El", "pedido", "llegó", "tarde"]\nejemplos = [(frase[:i], frase[i]) for i in range(1, len(frase))]\n# [(["El"], "pedido"), (["El", "pedido"], "llegó"), ...]'),
  ("Tres formas de adaptar, en orden de esfuerzo", ["Las instrucciones claras y los ejemplos son el primer recurso: cuestan poco y permiten comparar varios modelos en una tarde. Cuando al modelo le falta información, se agrega recuperación de contexto. El ajuste fino queda para cuando las anteriores ya mostraron su límite, porque requiere datos, cómputo y mantenimiento propio.", "Las tres se combinan. Lo que cambia es la pregunta que responde cada una: cómo pedirlo, qué información entregar y qué comportamiento enseñar."], None),
  ("Un plan que resiste cambios", ["Los modelos, los precios y las reglas cambian con rapidez. Dos decisiones tempranas reducen el impacto: aislar al proveedor detrás de una interfaz propia y conservar un conjunto de casos para evaluar. Con ambas, reemplazar un modelo es una tarea acotada y comprobable."],
   'class Modelo:\n    def generar(self, mensajes, **opciones):\n        raise NotImplementedError\n\ndef responder(modelo, pregunta):\n    return modelo.generar([{"rol": "usuario", "texto": pregunta}])')],
 ("Preguntas que cambian los requisitos", ["Pregunta", "Si la respuesta es sí", "Consecuencia de diseño"], ("¿El producto falla sin la IA?", "Es crítica", "Más precisión y un plan de respaldo"), ("¿Aparece sin que la pidan?", "Es proactiva", "Más calidad y opción de silenciarla"), ("¿Trata con clientes externos?", "Mayor exposición", "Avanzar por etapas, con supervisión"), ("¿Se adapta a cada persona?", "Es dinámica", "Datos, privacidad y actualización continua")),
 [("Escriba el motivo", "Una frase que explique por qué construirlo."), ("Fije el umbral", "Negocio, calidad, latencia y costo, con números."), ("Reúna casos reales", "Entre cincuenta y cien, sin datos personales."), ("Mida modelos existentes", "Antes de estimar el trabajo."), ("Elija la etapa", "Sugerir, asistir a empleados o atender clientes."), ("Aísle al proveedor", "Una interfaz propia y pruebas automáticas.")],
 ["Comprometer fechas a partir de una demostración.", "Medir la satisfacción interna en lugar de casos reales.", "Ajustar un modelo antes de mejorar las instrucciones.", "Repartir llamadas al proveedor por todo el código."],
 ["¿Qué número le permitiría decir que su función con IA está lista?", "Si su proveedor desapareciera mañana, ¿cuánto demoraría en reemplazarlo?", "¿Qué aprende hoy su producto de cada conversación?"])
