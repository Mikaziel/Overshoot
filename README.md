# OVERSHOOT

**Piloto 0.1 — Setor 07**

Um FPS retrô pixelado em Python e Pygame. A instalação perdeu a contenção:
encontre o cartão vermelho, elimine as 12 criaturas, abra o portão ao norte e
alcance a saída. Existe uma passagem secreta com suprimentos.

O cenário nasce de um mapa 2D e é desenhado por raycasting. A resolução interna
é 480 × 270, ampliada sem suavização. A arte e os sons são originais, gerados
pelo próprio código; não é necessário baixar imagens, modelos ou músicas.

## Jogar no Mac

Abra **Jogar_Overshoot.command**. O iniciador prepara um ambiente virtual e
instala o Pygame na primeira abertura, caso necessário. Python 3.9 ou superior
precisa estar instalado.

Também é possível iniciar pelo Terminal, dentro desta pasta:

```sh
.venv/bin/python main.py
```

Se estiver usando uma cópia recém-extraída do projeto:

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python main.py
```

No Windows, com Python instalado, abra **Jogar_Overshoot.bat**. Em Linux,
use os comandos acima, substituindo `python3` se necessário pelo Python da
instalação. A janela pode ser redimensionada; as bordas preservam o formato 16:9.

## Controles

| Tecla | Ação |
|---|---|
| Enter ou botão do menu | Iniciar / continuar |
| W, A, S, D | Mover |
| Mouse | Mirar na horizontal |
| Setas esquerda / direita | Mirar sem mouse |
| Clique esquerdo, mantido ou individual | Atirar |
| 1 / 2 ou roda do mouse | Pistola / escopeta |
| Shift | Correr |
| Espaço | Dash na direção do movimento; recarga de 1,6 s |
| E | Usar cartão, examinar parede ou extrair |
| Tab, mantido | Consultar mapa; o combate continua |
| Esc | Pausar / continuar; após o resultado, voltar ao menu |
| R, na tela de resultado | Reiniciar |
| M | Ativar / silenciar som |
| F11 | Alternar tela cheia |

A mira é horizontal, seguindo a proposta dos FPS clássicos deste piloto.
Trocar de aplicativo pausa a partida e libera o cursor.

## Armas e criaturas

- **Pistola:** munição infinita e tiro preciso. São necessários dois acertos
  para eliminar um corredor.
- **Escopeta:** sete fragmentos por disparo, maior força de perto e cartuchos
  limitados. Caixas fornecem seis cartuchos.
- **Corredor:** persegue e ataca de perto.
- **Cuspidor:** mantém distância e lança projéteis que podem ser desviados.
- **Brutamonte:** resiste a mais tiros, prepara uma investida visível e avança
  na direção em que você estava. Use cobertura ou desvie para os lados.
- **Kit médico:** recupera até 30 pontos. Permanece no chão se a vida está cheia.

Nas últimas três criaturas, as posições restantes aparecem no mapa para
facilitar a limpeza do setor. O resultado mostra tempo, precisão e pontuação.

## Desenvolvimento

```text
main.py                Entrada simples
overshoot/cli.py       Opções de execução
overshoot/config.py    Resolução, armas, cores e balanceamento
overshoot/world.py     Mapa, raios, navegação e colisões
overshoot/art.py       Texturas, sprites, armas e fontes
overshoot/audio.py     Efeitos sonoros sintetizados
overshoot/game.py      Combate, renderização, menus e HUD
tests/                 Verificação da fase e das regras principais
```

Execute as verificações sem abrir uma janela:

```sh
.venv/bin/python -m unittest discover -s tests -v
.venv/bin/python main.py --headless --scene play --frames 180
```

Para iniciar sem som ou gerar um quadro de diagnóstico:

```sh
.venv/bin/python main.py --mute
.venv/bin/python main.py --scene play --screenshot /tmp/overshoot.png
```

O escopo desta versão é uma fase feita à mão, uma partida local e duas armas.
Não há salvamento de progresso entre partidas, campanha, rede ou modelos 3D.
