# Uso de IA

Este documento registra onde a inteligência artificial ajudou no projeto. O
time revisou, entendeu e é responsável por tudo o que está no repositório.

## Ferramentas

- Claude, da Anthropic.

## Onde a IA contribuiu

| Etapa | Contribuição da IA | O que o time fez |
| --- | --- | --- |
| Planejamento (antes de 28/11) | Rascunho do plano, do PRD, da divisão de tarefas e do cronograma | Escolheu o desafio, a stack e as prioridades |
| Contrato entre núcleo e motor | Proposta do formato JSON do caso e do parecer | Discutiu e aprovou cada decisão |
| Estados e transições | Rascunho da tabela de 14 transições | Revisou e aprovou |
| Regras fictícias | Redação das regras de Alvor e Brisa e da regra de conflito | Revisou os números e aprovou |
| Famílias e casos de teste | Criação das duas famílias e dos pareceres esperados | Revisou e aprovou |
| Documentação inicial | Rascunho do README, de `docs/limites.md` e deste arquivo | Revisou e ajustou |
| Motor de regras (28/11) | Código inicial de `motor/` e de `tests/`, incluindo a regra de conflito entre países, a partir do contrato e das regras já definidos. Comentários em português e inglês | Revisou o código, rodou os testes e segue evoluindo o motor |

| Base do projeto Django (28/11) | Orientação da configuração (`config/settings.py`), modelo de usuário com papéis e primeiros testes | Rodou os comandos, aplicou as alterações, revisou e testou |
| Perfis de demonstração (28/11) | Código dos perfis fictícios, do comando `criar_demo`, da página inicial com "Entrar como" e dos testes | Rodou, revisou e testou no navegador |
| README em inglês (28/11) | Tradução do README | Revisou |

## Onde a IA não decide

- No produto, quem decide o parecer é o motor de regras, de forma
  determinística. Nenhum modelo de linguagem aprova, nega ou executa nada.

## Durante o hackathon

A completar ao longo da semana: código gerado ou revisado com IA, testes e
textos, sempre indicando o que foi conferido pelo time.
