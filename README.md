# Overshoot

**Versão 1.0.23** · FPS retrô pixelado feito em Python com Pygame.

## Como jogar

Instale o Python 3.9 ou superior. Se baixou o jogo em ZIP, extraia a pasta antes de abrir o iniciador.

| Sistema | Arquivo para abrir |
|---|---|
| Windows | `Jogar_Overshoot.bat` |
| macOS | `Jogar_Overshoot.command` |

Na primeira execução, o iniciador usa a internet para instalar o Pygame. No Windows, o comando `py` precisa estar disponível.

## Modos de jogo

| Menu | O que jogar |
|---|---|
| **Campanha** | Oito fases com checkpoints. **Continuar** retoma o último ponto salvo. |
| **Fases (F)** | Abra uma fase avulsa com **1–8**. O seletor guarda seu melhor tempo por fase. Ative o cronômetro em **Configurações → Interface** para acompanhar seu tempo. Segure **Tab** para ver o caminho do seu melhor tempo. A espessura da linha roxa mostra se você passou por um trecho uma, duas ou três vezes ou mais. Recordes de versões anteriores ganham um rastro quando você os supera. |
| **Treino (T)** | Teste armas e mods com alvos fixos, uma criatura ou encontros em grupo. |
| **Incursão (I)** | Escolha Arena 07, Armazém ou Câmara de Comutação e enfrente ondas com recompensas entre elas. |
| **Contratos (C)** | Consulte os objetivos da campanha. Os contratos da Incursão ficam no seletor de arenas. |

No **Treino**, use **F** para escolher outro encontro, **V** para alternar
o mod e **R** para repetir com o mesmo equipamento. No seletor, **G** abre
a seleção de grupo. Marque de duas a quatro criaturas com o clique ou
**Espaço**. Cada grupo comporta no máximo um chefe ou Sabotador. Use **R**
no seletor para sortear um grupo, ajuste a seleção e confirme com **Enter**.
Ao vencer ou perder, compare seu tempo e precisão com a tentativa anterior
contra as mesmas criaturas nesta sessão. Reiniciar no meio preserva a comparação.

Na **Incursão**, use **R** na tela de recompensas para sortear as opções comuns de novo, uma vez por partida. A Caixa da Sentinela mantém seu lugar. Recompensas laranja têm um benefício e um custo.
A extração aparece a cada cinco ondas. A **Rota de Risco** aumenta em 25%
a vida dos inimigos no bloco seguinte. Complete as cinco ondas para receber
900 pontos, 12 cartuchos e até 24 de vida. Nessa tela, **S** suspende a partida. O seletor de arenas mostra a arena salva, a última onda concluída, a vida e as duas armas equipadas. Pressione **R** para retomar.
Após extrair ou perder, **V** inicia a **Revanche** na onda 1 da mesma arena,
com os mesmos grupos de monstros, eventos e objetivos. Você começa com o equipamento
inicial e um novo uso do sorteio de recompensas. **Enter** inicia uma Incursão
com novas ondas e **B** abre a ficha. Após uma revanche, a aba **3** compara pontos, ondas concluídas e vida ao entrar na última onda comum. A partir da onda 11,
as escoltas pedem que você acompanhe a célula e limpe seu caminho. Use
**R** no painel de contratos da Incursão para renovar a lista após
concluir os seis ativos. No mesmo painel, clique em um contrato ou use **1–6** para fixar ou soltar. A pausa mostra seu progresso e a tela de extração avisa quando você já pode concluir o contrato.

No **Pátio de Manobras**, a alavanca a nordeste da segunda parada desvia o vagão para a oficina. O **Sucateiro** protege a frente com uma chapa. Flanqueie-o ou ataque enquanto ele a levanta. Você também pode enfrentá-lo no **Treino**. Limpe a doca, abra o armário com **E** para liberar o mod **Pulso Marcador** da Carabina e retome o trilho principal.

Acerte os três pulsos da rajada no mesmo monstro. Um losango roxo marca o alvo por quatro segundos. O primeiro acerto com a arma do outro slot consome a marca e ganha **+25 de dano** antes da proteção do alvo. Na Incursão, o mod entra no sorteio quando você obtém a Carabina. No Treino, equipe a Carabina e use **V** para experimentá-lo.

Na **Volta ao Setor 07**, o registro do reator abre a oficina do
Lançador Magnético. Na **Central de Refrigeração**, drene os corredores e
use a válvula sinalizada para expor o Guardião enquanto a pressão sobe.
Derrotá-lo libera **Ímã Reforçado** e **Carga Dupla**. Use **V** com o
Lançador equipado para alternar. Com Carga Dupla, o terceiro clique
detona as duas cargas. O clique direito detona as cargas já fixadas.

O **Centro de Comando** encerra a campanha. No terminal, escolha entre
recuperar os registros e extrair pela doca ou cortar a energia e escapar
pela manutenção sob luz de emergência. Cada extração revela um final no
seletor de fases. Você pode completar as duas rotas na campanha ou na fase avulsa.

Se um Cuspidor acertar um Bruto, o Bruto persegue o agressor por cinco segundos. Use o dash para sair da linha de tiro.

O armário da oficina também libera o **Disco de Retorno** para o inventário da campanha, das fases e da Incursão. No Treino ele já está disponível. Lance o disco e mude de posição enquanto ele volta para atingir criaturas na ida e na volta.

O mod **Salto de Recuo** impulsiona você para trás ao acertar a Escopeta a até 2,5 blocos. Experimente com **V** no Treino ou escolha o mod no sorteio da Incursão.

Com o **Freio de Impacto** na Manopla, clique de novo durante a investida para parar e atingir os inimigos próximos com uma onda. O mod aparece no Treino e nas ofertas da Incursão para quem possui a Manopla.

No **Treino**, pressione **L** para abrir o **Laboratório de Duplas**. Na cabine, **1/2** troca cada criatura, **G** alterna entre aliadas e rivais, **R** reinicia o encontro e **E** coloca você na arena.

Três **contratos de manobra** entram na renovação do painel da campanha. **Fogo Cruzado** pede uma retaliação do Bruto, **Ida e Volta** exige duas passagens do mesmo disco no alvo e **Dois com Um** pede dois alvos atingidos pelo mesmo cartucho.

Ao morrer, a faixa no topo mostra o dano e os dashes dos **últimos cinco segundos**. Clique nela ou pressione **H** para ver o atacante, a direção no momento do impacto e a vida perdida. Use as setas para paginar e **Esc** para voltar.

## Controles

| Tecla | Ação |
|---|---|
| **W A S D** / **Shift** | Mover / correr |
| **Mouse** / **clique esquerdo** | Mirar / atirar |
| **1 / 2**, **I** | Trocar de arma / abrir inventário. No inventário, **1 / 2** equipa a arma escolhida. |
| **Espaço** / **Q** | Dash / Sobrecarga |
| **E** / **Tab** | Interagir / segurar para ver o mapa |
| **Esc** / **O** | Pausar ou retomar / abrir configurações |
| **M** / **F11** | Silenciar ou reativar o áudio / alternar tela cheia |

Ao tentar sair durante uma partida, **Esc** ou **Enter** cancela a saída
e **S** confirma. Em **Configurações**, ajuste áudio, minimapa, indicadores de
combate, FPS, balanço e clarões. Em **Controles**, use **← / →** ou
os botões **− / +** para ajustar a sensibilidade do mouse de 50% a 200%.

## Desenvolvimento

Com o ambiente criado pelo iniciador, rode os testes pelo Terminal.

```sh
.venv/bin/python -m unittest discover -s tests
.venv/bin/python main.py --headless --scene command --frames 90
```

Os checkpoints, recordes e preferências ficam em
`~/Library/Application Support/Overshoot/`.
