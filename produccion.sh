#!/usr/bin/env bash
# Panel de producción de videos. Solo en este equipo: http://127.0.0.1:8793
cd "$(dirname "$0")" && PYTHONPATH=src exec entornos/app/bin/python -m llmav.web.app
