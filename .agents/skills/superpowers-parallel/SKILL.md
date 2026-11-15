---
name: superpowers-parallel
description: >-
  Despacho paralelo de subagentes aislados y puerta de verificación antes de completar (basada en obra/superpowers).
  Garantiza que Fases 1-3 corran en un solo turno paralelo y que ninguna entrega salga sin Certificado K2 verificado.
---

# Superpowers Parallel Dispatch & Verification Gate (`obra/superpowers`)

## 1. Despacho Paralelo en 1 Solo Turno (`dispatching-parallel-agents`)
- En Fases 1–3, lanza **en el mismo turno** (`invoke_subagent`) las 3 investigaciones independientes:
  1. `scout-context` (Sistemas A y B: contexto, calendario 21d, árbitro, bajas, tasas y xG).
  2. `tac-22-graph` (Sistemas C–H: entrenadores, 22 jugadores, duelos en 5 carriles, bloqueos y aristas causales).
  3. `mkt-scanner-40` (Sistema J: inventario de las 40 categorías canónicas `FT_90` y definiciones `Nutmeg`).
- Si los nombres de subagentes personalizados no están registrados aún en la sesión activa, invócalos con `TypeName: "self"` asignando el `Role` y las instrucciones compactas de cada agente en un único mensaje paralelo.
- **Guardia Plan-Mode (`run_workflow`):** Nunca anides `agent(type_name="self")` dentro de `run_workflow` cuando el coordinador esté en Plan/Execute mode (dispara bucle `[plan review due]`). Usa `invoke_subagent` directo o `swarm` para subagentes, y `call_tool` paralelo dentro de `run_workflow`.

## 2. Puerta de Verificación Antes de Entregar (`verification-before-completion`)
Prohibido emitir el reporte final de Fase 7 sin haber verificado en la salida de `cli.py run-pipeline` (o `pony_run_pipeline` MCP):
- `INVARIANTS_OK=True`
- `VERIFIED=True` (`total_elegibles == evaluadas_universalmente`, `unresolved == 0`, `BT_CR < 0.10`)
- `RECEIPT_SHA256` generado y persistido en `7_master_receipt.json` y `pony_hypergraph.sqlite`.
