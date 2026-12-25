#!/usr/bin/env bash
# Produce videos en segundo plano, sin suspender el equipo. Continúa donde quedó si se interrumpe.
# ./producir.sh guiones/m1c1.yaml [...] [--voz ofrecidas]     ./producir.sh cola  (todo lo que falta)     ./producir.sh estado     ./producir.sh parar
cd "$(dirname "$0")"; U=llm-produccion
case "${1:-estado}" in
  estado) systemctl --user is-active $U; grep RESULTADO logs/produccion.log 2>/dev/null; tail -1 logs/produccion.log; exit;;
  parar) systemctl --user stop $U; exit;;
esac
if [ "$1" = cola ]; then orden=(-u autoria/cola.py); else orden=(-m llmav.tuberia "$@"); fi
mkdir -p logs
systemctl --user reset-failed $U 2>/dev/null
exec systemd-run --user -q --unit=$U --description="Producción de videos del curso de IA" -p WorkingDirectory="$PWD" -E PYTHONPATH=src \
  -p StandardOutput=append:"$PWD/logs/produccion.log" -p StandardError=append:"$PWD/logs/produccion.log" \
  systemd-inhibit --what=sleep:idle --who="Curso IA" --why="Producción de videos" "$PWD/entornos/app/bin/python" "${orden[@]}"
