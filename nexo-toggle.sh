#!/bin/sh
# gapplication repassa o XDG_ACTIVATION_TOKEN, e o GNOME libera o foco da janela.
gapplication action io.github.shovelcheco2.Nexo toggle 2>/dev/null || exec nexo --toggle
