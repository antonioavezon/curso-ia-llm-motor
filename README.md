# Motor de cursos en video — Ingeniería de IA y LLM

Convierte guiones escritos en texto en **videos narrados de 30 minutos**, y los publica en una **plataforma web** con tests, material de estudio y seguimiento de alumnos. Todo funciona en un computador propio, sin servicios de pago ni enviar datos a terceros.

![Vista del alumno: temario y video](docs/img/alumno.png)

## Por qué existe

Hacer un curso en video suele exigir grabar, editar y volver a grabar cada vez que cambia una frase. Este proyecto busca que un curso se mantenga como se mantiene el software:

- **Corregir es barato.** Se cambia una frase en el guion y solo se rehace lo que depende de ella.
- **La calidad se comprueba.** Cada frase generada se transcribe y se compara con el texto pedido. Si no coincide, se graba otra vez.
- **El contenido tiene respaldo.** Las escenas técnicas citan la página de su fuente, y un control verifica que la cita exista.
- **Los datos son propios.** Videos, cuentas y resultados quedan en el equipo.

Se construyó para un curso real: 12 cápsulas para desarrolladores, desde los fundamentos de los modelos de lenguaje hasta su operación en producción.

## Qué incluye este repositorio

| Incluido | No incluido |
|---|---|
| Motor de producción: guion → láminas → voz → video | Las otras 11 cápsulas del curso |
| Plataforma web para alumnos y docente | Los videos producidos |
| La cápsula 1.1 completa, como ejemplo | Los libros citados, que tienen derechos de autor |
| Controles de contenido y pruebas automáticas | Los modelos de voz y las voces del curso |

La plataforma muestra el temario completo, pero cada cápsula se abre solo cuando su video existe en el equipo. **Recién descargado, el curso no tiene videos.**

## La aplicación

**Alumnos:** ven el video con capítulos, subtítulos y velocidad variable; eligen entre dos voces; responden un test por cápsula con explicación de cada respuesta, y al terminar rinden un test final de 40 preguntas.

**Docente:** crea alumnos, fija las fechas de acceso, revisa el avance y los resultados, y descarga las estadísticas en Excel.

![Vista del docente: gestión del curso](docs/img/docente.png)

## Requisitos

| Para | Necesita |
|---|---|
| Usar la plataforma | Linux, Python 3.12 y [`uv`](https://docs.astral.sh/uv/) |
| Producir videos | Además: GPU NVIDIA de 8 GB, FFmpeg con libx264, Podman, systemd, Google Chrome y `pdftotext` |

Se desarrolló y probó en Fedora.

## Instalar

```bash
git clone https://github.com/antonioavezon/curso-ia-llm-motor.git ~/projects/curso-ia-llm
cd ~/projects/curso-ia-llm
uv venv --python 3.12 entornos/app
uv pip install --python entornos/app/bin/python -r requisitos/app.txt
```

Use esa misma carpeta de destino: el inicio automático la supone.

## Iniciar

1. Encienda la plataforma. Deje abierta esta terminal:

   ```bash
   cd ~/projects/curso-ia-llm
   ./plataforma.sh
   ```

2. En **otra terminal**, cree el acceso del docente:

   ```bash
   cd ~/projects/curso-ia-llm
   ./plataforma.sh docente
   ```

3. Abra el enlace que aparece y elija una contraseña. El enlace vence en 24 horas y sirve una sola vez.
4. Entre en <http://localhost:8795> con el usuario `docente`.
5. Pulse **Crear alumno**, complete sus datos y entréguele el enlace que se genera.

Otros equipos de la misma red pueden entrar con la dirección que muestra `./plataforma.sh` al partir.

**Para probar rápido como alumno:** `./plataforma.sh prueba` crea la cuenta `test` y muestra su contraseña.

## Detener

Pulse `Ctrl + C` en la terminal donde corre la plataforma. Las cuentas y los resultados se conservan en `datos/`.

## Iniciar automáticamente (opcional)

Para que la plataforma parta sola al entrar a su sesión:

```bash
mkdir -p ~/.config/systemd/user
cp infra/servicio/llm-plataforma.service ~/.config/systemd/user/
systemctl --user daemon-reload
systemctl --user enable --now llm-plataforma
```

| Acción | Comando |
|---|---|
| Ver si funciona | `systemctl --user status llm-plataforma` |
| Detener | `systemctl --user stop llm-plataforma` |
| Iniciar | `systemctl --user start llm-plataforma` |
| Reiniciar, tras cambiar un ajuste | `systemctl --user restart llm-plataforma` |
| Ver errores | `journalctl --user -u llm-plataforma -n 50` |
| Que deje de partir sola | `systemctl --user disable --now llm-plataforma` |

## Compartir por Internet (opcional)

Requiere [`cloudflared`](https://developers.cloudflare.com/cloudflare-one/connections/connect-networks/downloads/).

```bash
./compartir.sh        # abre un túnel temporal con HTTPS y muestra la dirección
./compartir.sh fin    # lo cierra
```

La dirección cambia cada vez. Cualquiera que la tenga verá la pantalla de ingreso.

## Producir videos

La descarga de los modelos **no está automatizada**. Antes de producir:

1. Instale los entornos de voz y la imagen que dibuja las láminas:

   ```bash
   uv venv --python 3.12 entornos/qwen && uv pip install --python entornos/qwen/bin/python -r requisitos/qwen.txt
   uv venv --python 3.11 entornos/chatterbox && uv pip install --python entornos/chatterbox/bin/python -r requisitos/chatterbox.txt
   podman build -t localhost/curso-render:2 infra/render
   ```

2. Copie los modelos en `modelos/`:

   | Carpeta | Contenido |
   |---|---|
   | `modelos/chatterbox/` | Chatterbox Multilingual: `ve.safetensors`, `t3_es_mx_latam.safetensors`, `s3gen_v3.safetensors`, `conds.pt` y `grapheme_mtl_merged_expanded_v1.json` |
   | `modelos/whisper/` | Whisper large-v3-turbo, en formato Transformers |
   | `modelos/voces_sinteticas/` | Opcional. Un `.wav` de referencia por voz: `ejecutiva_latam.wav` y `ejecutivo_latam.wav` |

   Use solo voces propias, sintéticas o con autorización de la persona.

3. Produzca la cápsula de ejemplo. Con `--voz incluida` no hacen falta voces de referencia:

   ```bash
   ./producir.sh guiones/m1c1.yaml --voz incluida   # comienza, en segundo plano
   ./producir.sh estado                             # muestra el avance
   ./producir.sh parar                              # detiene; lo hecho se conserva
   ```

Un video de 28 minutos toma algo más de una hora en un portátil con RTX 4060. Si se detiene, continúa donde quedó.

Para que los alumnos vean un video, su voz debe estar en `ofrecidas`, en `config/voces_curso.yaml`.

## Crear sus propias cápsulas

1. Lea la [guía de autoría](autoria/GUIA.md) y use [`autoria/m1c1.py`](autoria/m1c1.py) como modelo.
2. Ejecute su archivo desde `autoria/`: genera el guion, las preguntas y el material.
3. Revíselo con `entornos/app/bin/python autoria/revisar.py <id>`.
4. Prodúzcalo con `./producir.sh guiones/<id>.yaml`.

El temario está en `config/programa.yaml`, y las fuentes citables, en `config/fuentes.yaml`.

## Cómo está organizado

| Carpeta | Contenido |
|---|---|
| `src/llmav` | Motor: guion, láminas, voz, video y validación |
| `src/llmweb` | Plataforma: cuentas, curso, tests y gestión |
| `autoria` | Escritura y control de cápsulas |
| `config` | Programa, identidad visual, voces y ajustes |
| `guiones`, `preguntas`, `materiales` | Contenido generado desde `autoria` |
| `pruebas` | Pruebas automáticas |

Más detalle en [Arquitectura](docs/ARQUITECTURA.md).

## Pruebas

```bash
entornos/app/bin/python -m pytest -q pruebas --ignore=pruebas/test_integracion.py
```

Las que necesitan los libros o los modelos se omiten solas. `test_integracion.py` produce un video corto y requiere las herramientas de producción y las voces de Piper.

## Seguridad

- La red local usa HTTP sin cifrar: úsela solo en redes de confianza. Para Internet, use `./compartir.sh` y no abra el puerto en el router.
- Las contraseñas no se guardan: solo su huella scrypt. Los enlaces de acceso vencen y sirven una vez.
- `datos/` contiene las cuentas de los alumnos: no la publique y haga respaldos.

## Límites conocidos

- La interfaz, los guiones y los controles están en español.
- Comprobar que una cita existe no prueba que la explicación sea correcta: eso requiere revisión humana.
- La transcripción automática detecta palabras cambiadas, no evalúa si la voz suena natural.
- Las respuestas de la cápsula de ejemplo son públicas. No la use para evaluar.

## Derechos

© 2026 [antonioavezon](https://github.com/antonioavezon). Todos los derechos reservados. El código se publica para consulta; para usarlo, copiarlo o modificarlo, pida autorización.

Las tipografías, los modelos y las bibliotecas conservan sus propias licencias. Lumbre, Faro y sus personajes son ficticios.
