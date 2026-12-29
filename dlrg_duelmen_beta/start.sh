#!/bin/sh
set -eu
# Only the startup step runs as root. The server receives no access to HA's config.
if [ -f /data/options.json ]; then
    chown dlrg:dlrg /data /data/options.json
    chmod 600 /data/options.json
fi
exec su -s /bin/sh dlrg -c 'exec dlrg-duelmen-service'
