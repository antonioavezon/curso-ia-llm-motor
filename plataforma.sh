#!/usr/bin/env bash
# ./plataforma.sh          inicia la plataforma en la red local
# ./plataforma.sh docente  crea un enlace para definir o recuperar la contraseña de administración
# ./plataforma.sh prueba   crea o reinicia el alumno «test»
# ./plataforma.sh docente-prueba         crea o reinicia la cuenta temporal «docentetest»
# ./plataforma.sh quitar-docente-prueba  la deja inactiva
cd "$(dirname "$0")" && PYTHONPATH=src exec entornos/app/bin/python -m llmweb.app "$@"
