"""Desafios opcionais da campanha e seus bônus de pontuação."""

from typing import NamedTuple


class Contract(NamedTuple):
    name: str
    goal: str
    points: int


PRECISION_MIN_SHOTS = 10
PRECISION_PERCENT = 65
CARGO_TARGET_SECONDS = 75
ESCAPE_TARGET_HEALTH = 80

CONTRACT_BOARDS = (
    ("triple", "no_medkits", "escape"),
    ("secret", "precision", "cargo_speed"),
    ("exposed_core", "escape_health", "sentinel_arsenal"),
)

CONTRACTS = {
    "triple": Contract("DISPARO TRIPLO", "Acerte 3 criaturas com uma unica Sobrecarga.", 300),
    "no_medkits": Contract("SEM SOCORRO", "Termine o Setor 07 sem usar kit medico.", 400),
    "escape": Contract("FORA A TEMPO", "Escape do Subnivel 03 com 18 s de sobra.", 500),
    "secret": Contract("ROTA SECRETA", "Abra a passagem secreta do Setor 07.", 300),
    "precision": Contract(
        "MIRA FIRME",
        f"Conclua o Setor 07 com {PRECISION_MIN_SHOTS}+ tiros e ao menos {PRECISION_PERCENT}% de precisão.",
        450,
    ),
    "cargo_speed": Contract("CARGA EXPRESSA", f"Conclua a Estação de Carga em até {CARGO_TARGET_SECONDS} s.", 500),
    "exposed_core": Contract("NUCLEO EXPOSTO", "Derrote a Sentinela com o núcleo exposto.", 500),
    "escape_health": Contract("FUGA INTACTA", f"Escape do Subnível 03 com {ESCAPE_TARGET_HEALTH} ou mais de vida.", 450),
    "sentinel_arsenal": Contract("ARSENAL DA SENTINELA", "Conclua o Pátio com uma arma da Sentinela equipada.", 550),
}

ESCAPE_CONTRACT_TIME = 18
