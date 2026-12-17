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
ESCAPE_CONTRACT_TIME = 18
ESCAPE_TARGET_KILLS = 2
SECTOR_TARGET_SECONDS = 120
SECTOR_TARGET_HEALTH = 85
YARD_TARGET_SECONDS = 150

LEGACY_CONTRACT_BOARDS = (
    ("triple", "no_medkits", "escape"),
    ("secret", "precision", "cargo_speed"),
    ("exposed_core", "escape_health", "sentinel_arsenal"),
)


class ContractProgress(NamedTuple):
    board: int = 0
    active: tuple[str, ...] = LEGACY_CONTRACT_BOARDS[0]
    completed: frozenset[str] = frozenset()
    badges: frozenset[str] = frozenset()


CONTRACTS = {
    "brute_feud": Contract("FOGO CRUZADO", "Faça um Bruto revidar e acertar um Cuspidor.", 450),
    "disc_loop": Contract("IDA E VOLTA", "Acerte a mesma criatura nas duas passagens de um disco.", 400),
    "scatter_pair": Contract("DOIS COM UM", "Acerte duas criaturas com o mesmo cartucho.", 350),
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
    "sector_speed": Contract("SETOR RELÂMPAGO", f"Conclua o Setor 07 em até {SECTOR_TARGET_SECONDS} s.", 400),
    "sector_health": Contract("INTEGRIDADE ALTA", f"Conclua o Setor 07 com {SECTOR_TARGET_HEALTH} ou mais de vida.", 350),
    "sector_mod": Contract("AJUSTE DE CAMPO", "Instale um mod de arma no Setor 07.", 350),
    "sentinel_lift": Contract("À LUZ DE EMERGÊNCIA", "Derrote a Sentinela com o circuito do elevador ativo.", 500),
    "sentinel_chest": Contract("COLETA DA SENTINELA", "Abra o baú da Sentinela e conclua o Subnível 03.", 300),
    "escape_hunt": Contract(
        "FUGA SOB PRESSÃO",
        f"Elimine {ESCAPE_TARGET_KILLS} criaturas durante a evacuação e saia.",
        550,
    ),
    "cargo_no_medkits": Contract("CARGA SEM SOCORRO", "Conclua a Estação de Carga sem usar kits médicos.", 400),
    "yard_speed": Contract("ÚLTIMO TREM", f"Conclua o Pátio de Manobras em até {YARD_TARGET_SECONDS} s.", 500),
    "yard_precision": Contract(
        "MIRA NO PÁTIO",
        f"Conclua o Pátio com {PRECISION_MIN_SHOTS}+ tiros e ao menos {PRECISION_PERCENT}% de precisão.",
        450,
    ),
}
