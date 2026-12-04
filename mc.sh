#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

usage() {
    cat <<EOF
Usage: $(basename "$0") [command] [args]

Commands:
  gui                         Open the Tkinter GUI launcher (default if no args)
  list                        List installed versions
  install <version>           Download and install a vanilla version (e.g., 1.20.4)
  play <version> [user] [ram] Launch an installed version directly
  cli                         Interactive terminal prompt (old behavior)
EOF
}

case "${1:-gui}" in
    gui)
        exec python3 "$SCRIPT_DIR/mc_gui.py"
        ;;
    list)
        exec python3 "$SCRIPT_DIR/mc_core.py" list
        ;;
    install)
        [ -z "${2:-}" ] && { echo "Error: Specify version to install."; usage; exit 1; }
        exec python3 "$SCRIPT_DIR/mc_core.py" install "$2"
        ;;
    play)
        [ -z "${2:-}" ] && { echo "Error: Specify version to play."; usage; exit 1; }
        exec python3 "$SCRIPT_DIR/mc_core.py" play "$2" "${3:-Anikthedev}" "${4:-4}"
        ;;
    optifine)
        [ -z "${2:-}" ] && { echo "Error: Specify path to OptiFine .jar"; exit 1; }
        exec python3 "$SCRIPT_DIR/mc_core.py" optifine "$2"
        ;;
    cli)
        echo "=== Installed Versions ==="
        python3 "$SCRIPT_DIR/mc_core.py" list
        echo "=========================="
        read -rp "Username [Anikthedev]: " USER_IN
        read -rp "Version [1.19.2-OptiFine_HD_U_I2]: " VER_IN
        read -rp "RAM GB [4]: " RAM_IN
        exec python3 "$SCRIPT_DIR/mc_core.py" play \
            "${VER_IN:-1.19.2-OptiFine_HD_U_I2}" \
            "${USER_IN:-Anikthedev}" \
            "${RAM_IN:-4}"
        ;;
    -h|--help|help)
        usage
        ;;
    *)
        echo "Unknown command: $1"
        usage
        exit 1
        ;;
esac