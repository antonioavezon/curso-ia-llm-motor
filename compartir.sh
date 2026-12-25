#!/usr/bin/env bash
# Comparte la plataforma por Internet con un túnel temporal de Cloudflare (HTTPS, sin cuenta).
# ./compartir.sh         abre el túnel y muestra la dirección
# ./compartir.sh fin     lo cierra
# La dirección cambia cada vez. No se abre sola al encender el equipo.
set -euo pipefail
U=llm-tunel
if [ "${1:-}" = fin ]; then systemctl --user stop $U 2>/dev/null || true; echo "Túnel cerrado."; exit; fi
curl -sf -o /dev/null http://127.0.0.1:8795/ || { echo "La plataforma no responde: systemctl --user start llm-plataforma"; exit 1; }
ver() { journalctl --user -u $U --since "${1}" -o cat --no-pager | grep -oE 'https://[a-z0-9-]+\.trycloudflare\.com' | grep -v '//api\.' | tail -1 || true; }
if systemctl --user is-active -q $U; then ver "$(systemctl --user show $U -p ActiveEnterTimestamp --value | cut -d' ' -f2,3)"; exit; fi
systemctl --user reset-failed $U 2>/dev/null || true
desde=$(date '+%F %T')
systemd-run --user -q --unit=$U --description="Túnel temporal del curso de IA" "$(command -v cloudflared)" tunnel --no-autoupdate --url http://127.0.0.1:8795
for _ in $(seq 40); do u=$(ver "$desde"); [ -n "$u" ] && { echo "$u"; exit; }; sleep 1; done
echo "No se obtuvo dirección. Revise: journalctl --user -u $U"; exit 1
