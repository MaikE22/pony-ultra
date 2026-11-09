---
name: frontier-grill-me
description: >-
  Interrogatorio adversarial por Rondas de Frontera (inspirado en mattpocock/grilling)
  aplicado por RED-JUDGE para someter a prueba de estrés a los candidatos del Top 3.
---

# Frontier Grill-Me (Auditoría Adversarial en 3 Rondas de Frontera)

Antes de aprobar **Pick 1, Pick 2 y Pick 3**, somete a cada candidato a las **3 Rondas de Frontera** en orden:

## Ronda 1: Frontera de Validez de Datos y Régimen
- ¿El tamaño de muestra (`sample_n`) pertenece al entrenador actual y a la competición pertinente?
- ¿Hay bajas o rotaciones por calendario multicompetición (21 días) que alteren el rol de quien genera la estadística?

## Ronda 2: Frontera de Neutralización Táctica (`prevented` edges)
- ¿Qué ajuste del técnico rival neutraliza este mecanismo? (Ej. si el pick depende de centros por derecha, ¿el rival cierra con línea de 5 o doble cobertura?).
- ¿El duelo individual favorece realmente al atacante frente a este defensor específico, o solo frente a defensas débiles?

## Ronda 3: Frontera de Estado del Marcador y Dependencias (Stress Test H5)
- ¿Sigue siendo válido el pick si hay un gol en los primeros 15 minutos?
- ¿Cuál es la dependencia `P(A ∧ B)` con los otros picks seleccionados según `selector_k.py`?
