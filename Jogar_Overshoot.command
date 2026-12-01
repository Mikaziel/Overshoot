#!/bin/zsh
# Abra este arquivo no macOS para iniciar o jogo.
set -u
cd -- "$(dirname -- "$0")"

if [[ ! -x .venv/bin/python ]]; then
    if ! python3 -m venv .venv; then
        print '\nNao foi possivel preparar o Python. Veja o README.md.'
        read '?Pressione ENTER para fechar...'
        exit 1
    fi
fi

if ! .venv/bin/python -c 'import pygame' >/dev/null 2>&1; then
    print 'Preparando Overshoot. A primeira abertura precisa de internet.'
    if ! PIP_CACHE_DIR="$PWD/.venv/pip-cache" .venv/bin/python -m pip install --disable-pip-version-check -r requirements.txt; then
        print '\nNao foi possivel instalar o Pygame. Veja o README.md.'
        read '?Pressione ENTER para fechar...'
        exit 1
    fi
fi

if ! .venv/bin/python main.py; then
    print '\nO jogo encontrou um erro. Copie a mensagem acima para investigar.'
    read '?Pressione ENTER para fechar...'
    exit 1
fi
