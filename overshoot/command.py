"""Fase final da campanha e seus dois caminhos de extração."""

import math

from .world import Enemy, GridLevel, Pickup


COMMAND_OPTIONS = (
    ("RECUPERAR DADOS", "Abra o arquivo oeste. Copie os registros e saia pela doca."),
    ("CORTAR ENERGIA", "Ative a luz de emergência e escape pela manutenção a leste."),
)
COMMAND_ENDING_TITLES = {"data": "Última transmissão", "power": "Silêncio no Setor 07"}
COMMAND_ENDINGS = {
    "data": "Os registros do Setor 07 saíram com você pela doca.",
    "power": "O complexo foi desligado. Você escapou pela manutenção.",
}


class CommandLevel(GridLevel):
    name = "CENTRO DE COMANDO"
    spawn = (14.5, 21.5, -math.pi / 2)
    console = (14.5, 8.5)
    archive = (4.5, 4.5)
    routes = ("data", "power")
    exits = {"data": (8.5, 3.5), "power": (24.5, 3.5)}
    doors = {"data": ((10, 8), (10, 9)), "power": ((18, 8), (18, 9))}
    reinforcements = {
        "data": (("spitter", 6.5, 6.5), ("shield", 5.5, 8.5),
                 ("weaver", 8.5, 4.5)),
        "power": (("brute", 21.5, 6.5), ("digger", 24.5, 7.5),
                  ("drainer", 21.5, 4.5)),
    }

    def __init__(self):
        super().__init__()
        self.route = None
        self.data_recovered = False
        self.carve(7, 13, 22, 23)
        self.carve(11, 7, 18, 14)
        self.carve(3, 3, 10, 10)
        self.carve(19, 3, 26, 10)
        self.carve(9, 8, 12, 10)
        self.carve(17, 8, 20, 10)
        for cells in self.doors.values():
            for x, y in cells:
                self.grid[y][x] = "X"
        for x, y in ((10, 17), (17, 18), (18, 15), (11, 20), (13, 12),
                     (6, 5), (7, 7), (22, 5), (23, 7)):
            self.grid[y][x] = "H"
        self.populate((
            ("runner", 14.5, 16.5),
            ("shield", 10.5, 14.5),
            ("amplifier", 12.5, 14.5),
            ("flanker", 19.5, 16.5),
            ("spitter", 16.5, 11.5),
        ))
        self.pickups = [
            Pickup("shells", 16.5, 21.5), Pickup("health", 8.5, 18.5),
            Pickup("shells", 12.5, 8.5),
        ]

    @property
    def exit(self):
        return self.exits.get(self.route)

    @property
    def objective_terminal(self):
        if self.route is None:
            return self.console
        if self.route == "data" and not self.data_recovered:
            return self.archive
        return None

    @property
    def can_extract(self):
        return self.route is not None and not self.enemies and (
            self.route == "power" or self.data_recovered)

    def choose_route(self, route):
        self.route = route
        for x, y in self.doors[route]:
            self.grid[y][x] = "0"
        self.enemies.extend(Enemy(kind, x, y) for kind, x, y in self.reinforcements[route])
        self.total_enemies += len(self.reinforcements[route])

    def protected_cells(self):
        terminals = (self.console, self.archive, *self.exits.values())
        return (super().protected_cells() | {tuple(map(int, point)) for point in terminals}
                | {cell for passage in self.doors.values() for cell in passage})
