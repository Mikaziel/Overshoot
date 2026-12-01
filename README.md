# OVERSHOOT

**Versão 0.3 — Sentinela do Subnível 03**

Um FPS retrô pixelado em Python e Pygame.

- **Campanha** — comece no Setor 07. Encontre o cartão, elimine as criaturas e
  alcance a saída. A passagem secreta guarda suprimentos e uma estação de mods.
  Depois, siga para o Subnível 03. No terminal perto do início, escolha entre
  iluminar a rota externa ou ligar o elevador para abrir o atalho central
  sob luz de emergência. Dá para voltar ao terminal e mudar o circuito.
  Use o cartão depois de limpar o subnível, entre na arena e derrote a
  Sentinela para liberar a extração.
- **Incursão** — encare cinco ondas na Arena 07. Entre elas, escolha vida,
  cartuchos ou uma melhoria. O seu melhor resultado fica disponível no menu,
  ordenado por ondas completas e, em caso de empate, por pontuação.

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
| Enter ou botão do menu | Iniciar campanha / continuar |
| I ou botão Incursão | Iniciar o modo de ondas |
| W, A, S, D | Mover |
| Mouse | Mirar na horizontal |
| Setas esquerda / direita | Mirar sem mouse |
| Clique esquerdo, mantido ou individual | Atirar |
| 1 / 2 ou roda do mouse | Pistola / escopeta |
| Shift | Correr |
| Espaço | Dash na direção do movimento; recarga de 1,6 s |
| Q | Ativar a Sobrecarga quando a barra estiver cheia |
| E | Interagir com portas, estações, terminais e saída |
| 1 / 2 / 3 ou clique nas telas de escolha | Selecionar mod, circuito ou recompensa |
| Tab, mantido | Consultar mapa; o combate continua |
| Esc | Pausar ou continuar. Na tela de resultado, voltar ao menu |
| Backspace durante a pausa | Voltar ao menu |
| R, na tela de resultado | Reiniciar |
| M | Ativar / silenciar som |
| F11 | Alternar tela cheia |

A mira é horizontal, seguindo a proposta dos FPS clássicos deste piloto.
Trocar de aplicativo pausa a partida e libera o cursor.

## Armas e criaturas

- **Pistola:** munição infinita e tiro preciso. São necessários dois acertos
  para eliminar um corredor.
- **Escopeta:** sete fragmentos por disparo, recuo mais forte e pequeno impacto
  nas criaturas próximas. Caixas dão seis cartuchos.
- **Sobrecarga:** cada disparo que acerta uma criatura enche parte da barra.
  Com a barra cheia, **Q** dispara um pulso que atravessa inimigos e para nas
  paredes. Por 1,15 s, suas armas esfriam e o dash continua disponível.
- **Mod Ricochete:** a pistola pode ricochetear uma vez em painéis de metal.
- **Mod Impacto:** a escopeta empurra criaturas próximas e pode interromper a
  preparação de um ataque. Escolha um mod por campanha ou incursão.
- **Corredor:** persegue e ataca de perto.
- **Cuspidor:** mantém distância e lança projéteis que podem ser desviados.
- **Brutamonte:** resiste a mais tiros, prepara uma investida visível e avança
  na direção em que você estava. Use cobertura ou desvie para os lados.
- **Tecelão:** sinaliza uma posição e cria uma barreira temporária. Dois disparos
  comuns ou a derrota do Tecelão removem a barreira.
- **Sentinela:** use as colunas contra as rajadas. Quando ela preparar a
  investida, fique entre o chefe e um pilar marcado e desvie para o lado.
  O impacto expõe o núcleo por alguns segundos. Aproveite para usar a escopeta
  ou a Sobrecarga. A Sentinela chama reforços uma vez durante a luta.
- **Kit médico:** recupera até 30 pontos. Permanece no chão se a vida está cheia.

Nas últimas três criaturas, as posições restantes aparecem no mapa para
facilitar a limpeza do setor. O resultado mostra tempo, precisão e pontuação.

## Desenvolvimento

```text
main.py                Entrada simples
overshoot/cli.py       Opções de execução
overshoot/config.py    Resolução, armas, cores e balanceamento
overshoot/world.py     Mapa, raios, navegação e colisões
overshoot/stages.py    Subnível 03 e Arena 07
overshoot/sentinel.py  Ataques e comportamento da Sentinela
overshoot/records.py   Recorde local da incursão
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

O recorde da Incursão fica em `~/Library/Application Support/Overshoot/incursion.json`
no macOS. A campanha mantém o inventário ao avançar de fase durante a partida.
