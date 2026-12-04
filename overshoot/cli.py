"""Entrada do jogo e opções de diagnóstico sem abrir uma janela."""

import argparse
import os
import sys


def main():
    parser = argparse.ArgumentParser(description="Overshoot — FPS pixelado em Python")
    parser.add_argument("--mute", action="store_true", help="iniciar sem som")
    parser.add_argument("--headless", action="store_true", help="executar sem janela")
    parser.add_argument("--frames", type=int, default=0, help="encerrar depois de N quadros")
    parser.add_argument("--scene", choices=("menu", "play", "reactor", "cargo", "yard", "sorting", "return", "cooling", "command", "arena", "warehouse", "switching", "bench", "training"),
                        default="menu")
    parser.add_argument("--screenshot", help="salvar um quadro em PNG e encerrar")
    args = parser.parse_args()
    if args.frames < 0:
        parser.error("--frames deve ser maior ou igual a zero")
    headless = args.headless or bool(args.screenshot)
    if headless:
        os.environ["SDL_VIDEODRIVER"] = "dummy"
        os.environ["SDL_AUDIODRIVER"] = "dummy"
    elif sys.platform == "darwin":
        os.environ.setdefault("SDL_MOUSE_FOCUS_CLICKTHROUGH", "1")
    os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
    try:
        from .game import Game
    except ModuleNotFoundError as exc:
        if exc.name == "pygame":
            print("Instale a dependencia: python3 -m pip install -r requirements.txt", file=sys.stderr)
            return 1
        raise
    game = Game(headless=headless, mute=args.mute, persist_campaign=args.scene == "menu")
    if args.scene == "play":
        game.start()
    elif args.scene == "reactor":
        game.start(stage=1)
    elif args.scene == "cargo":
        game.start(stage=2)
    elif args.scene == "yard":
        game.start(stage=3)
    elif args.scene == "sorting":
        game.start("stage", 4)
    elif args.scene == "return":
        game.start("stage", 5)
    elif args.scene == "cooling":
        game.start("stage", 6)
    elif args.scene == "command":
        game.start("stage", 7)
    elif args.scene == "arena":
        game.start("arena")
    elif args.scene == "warehouse":
        game.start("arena", arena=1)
    elif args.scene == "switching":
        game.start("arena", arena=2)
    elif args.scene in ("bench", "training"):
        game.start("bench")
    if args.screenshot or args.frames or headless:
        try:
            for _ in range(args.frames or 1):
                game.events()
                if not game.running:
                    break
                game.update(1 / 60)
                game.render()
                game.present()
            if args.screenshot:
                game.screenshot(args.screenshot)
            print(f"Overshoot OK | estado={game.state} | vida={game.health} | criaturas={len(game.level.enemies)}")
        finally:
            game.close()
    else:
        game.run()
    return 0
