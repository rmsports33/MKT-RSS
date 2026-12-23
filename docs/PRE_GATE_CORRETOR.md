# Corretor pré-Gate e regra de parada (22/12/2026)

> **Fonte:** `mkt_flow_p0/intake_corrector.py` · **Teste:** `tests/test_intake_corrector.py`
> Este documento é a intenção; o código é a autoridade. Se divergirem, vale o código.

Causa do ciclo de correções do evergreen: auditor era a mesma IA do
redator, apontava sem corrigir, e cada achado virava PR + regeneração.

1. Auditor de provedor diferente do redator é regra; mesmo provedor
   só com dispensa registrada do proprietário.
2. Loop de correção automático com teto de 2 ciclos, diff registrado,
   validação fail-closed a cada correção. Nunca muda número, preço,
   nota, fonte ou conclusão sem claim.
3. Regra de parada: defeito de estilo/WARN não regenera nem vira PR;
   vai para o Gate humano, que aceita, edita como edição declarada
   ou rejeita. Correção de motor só para defeito de regra.
