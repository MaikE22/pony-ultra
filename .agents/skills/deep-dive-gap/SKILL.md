---
name: deep-dive-gap
description: >-
  Matriz de cobertura e iteración focalizada de brechas (basada en kimsb2429/deep-dive-skill).
  Detecta incógnitas críticas tras la primera ronda de subagentes y lanza máximo 1 consulta quirúrgica antes de simular.
---

# Deep-Dive Gap Analysis (`kimsb2429/deep-dive-skill`)

## Protocolo de Detección y Cierre de Brechas (Entre Fase 3 y Fase 4)
1. **Construcción de Matriz de Cobertura (Sistemas A–J):**
   Al recibir los handoffs de `scout-context`, `tac-22-graph` y `mkt-scanner-40`, verifica si alguno de los siguientes **5 pilares críticos** quedó en estado `AMBIGUOUS` o `UNKNOWN`:
   - (1) **Entrenador actual y muestra `sample_n`** bajo su mando.
   - (2) **Titularidad proyectada (`starter_confirmed`)** del jugador objetivo en mercados `17`, `24` o `25`.
   - (3) **Calendario multicompetición de 21 días** (incluyendo Champions/Europa/Conference/Copa).
   - (4) **Árbitro designado** (si afecta mercados `09`, `10`, `26`–`28`).
   - (5) **Tasa de bloqueo defensivo (`opponent_block_rate`) y xG (`expected_xg`)**.
2. **Iteración Focalizada (Máximo 1 Ronda Adicional):**
   - Si existe una brecha verificable en los 5 pilares, lanza **1 única búsqueda quirúrgica** con `keenable_keenable` o `parallel_parallel-search` apuntando exclusivamente al dato faltante.
   - Si tras esa consulta el dato sigue sin publicarse oficialmente antes de `as_of_utc`, regístralo honestamente como `NO_DISPONIBLE(causa)` y refleja la mayor incertidumbre en `xi_uncertainty`.
