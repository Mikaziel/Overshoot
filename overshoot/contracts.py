"""Desafios opcionais da campanha e seus bônus de pontuação."""

from typing import NamedTuple


class Contract(NamedTuple):
    name: str
    goal: str
    points: int


CONTRACTS = {
    "triple": Contract("DISPARO TRIPLO", "Acerte 3 criaturas com uma unica Sobrecarga.", 300),
    "no_medkits": Contract("SEM SOCORRO", "Termine o Setor 07 sem usar kit medico.", 400),
    "escape": Contract("FORA A TEMPO", "Escape do Subnivel 03 com 18 s de sobra.", 500),
}

ESCAPE_CONTRACT_TIME = 18
