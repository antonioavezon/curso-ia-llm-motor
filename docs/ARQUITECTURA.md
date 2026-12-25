# Arquitectura

```mermaid
flowchart LR
  A[autoria/*.py] --> B[Controles<br/>revisar.py]
  B --> C[guiones, preguntas<br/>y materiales]
  C --> D[Láminas]
  C --> E[Voz]
  E --> F{¿Dice lo escrito?}
  F -- No --> E
  F -- Sí --> G[Video y subtítulos]
  D --> G
  G --> H[Validación]
  H --> I[Plataforma web]
```

## Piezas

- `autoria/`: escritura de cápsulas (`dsl.py`), controles (`revisar.py`), guía y cola de producción (`cola.py`).
- `src/llmav`: guion → láminas → voz → video. `src/llmweb`: plataforma, con SQLite.
- Puertos: 8795 plataforma, 8793 panel de producción (solo local, con `./produccion.sh`).

## Decisiones

| Tema | Decisión | Motivo |
|---|---|---|
| Caché | Cada resultado se guarda por la huella de sus entradas | Al corregir una frase se rehace solo lo que cambió |
| Voz | Se transcribe cada frase y se repite ante cualquier diferencia; tras 10 tomas admite hasta 4 % y lo informa | Los modelos de voz a veces cambian palabras |
| Láminas | LibreOffice dentro de un contenedor sin privilegios | No depender de lo instalado en el equipo |
| Un solo proceso pesado | Un bloqueo impide generar dos cosas a la vez, con pausa térmica desde 87 °C | Cuidar equipos portátiles |
| Publicación | Una cápsula aparece cuando su video pasó la validación | No ofrecer videos con fallos |
| Cuentas | Los usuarios no se borran: quedan activos o inactivos | Conservar el historial |

## Controles automáticos por cápsula

Extensión, variedad visual, texto que cabe en pantalla, frases ambiguas al oído, citas presentes en la página indicada, cantidad de preguntas, largo de la alternativa correcta y material de estudio.

`autoria/cola.py` (`./producir.sh cola`) produce las 12 cápsulas del programa y espera las que aún no están escritas. En este repositorio solo está la 1.1: produzca cápsulas sueltas o ajuste `config/programa.yaml`.
