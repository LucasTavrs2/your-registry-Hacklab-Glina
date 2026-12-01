# Casos de teste do motor

> FICTÍCIO. Ver `docs/familias.md`.

Cada arquivo tem três chaves:

- `descricao`: o que o caso prova.
- `caso`: o JSON que o núcleo envia ao motor (o contrato).
- `parecer_esperado`: o que o motor deve devolver.

O teste compara só as chaves presentes em `parecer_esperado`. O texto da
justificativa é livre e não é comparado.

## Valores aceitos

- `decisao`: `aprova`, `nega` ou `pede_documentos`.
- `revisao_analista`: `pendente`, `aprovada` ou `reprovada`.
- `pendencias[].tipo`: `documento` (com `item`), `confirmacoes`, `revisao_analista` ou `representante`.
- `exigencias.recebimento`: `direto`, `indireto` (por representante local) ou
  `representante_legal` (beneficiário menor).
