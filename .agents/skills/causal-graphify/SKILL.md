---
name: causal-graphify
description: >-
  Convierte los hallazgos tácticos y estadísticos del partido en un Grafo Causal dentro de
  pony_hypergraph.sqlite (inspirado en Graphify, Causal-Memory y Recall).
---

# Causal-Graphify (God Nodes + Aristas Causales + Detección de Contradicciones)

Cada hecho táctico o estadístico debe registrarse en el `input_bundle.json` como **Nodos** y **Aristas Causales**:

## 1. Etiquetas Epistémicas Obligatorias (`Graphify`)
- `EXTRACTED`: Dato observado directamente en fuente verificada (ej. media de 14.8 tiros en 12 partidos con el DT actual).
- `INFERRED`: Inferencia táctica respaldada por datos (ej. lateral profundo contra extremo que no repliega genera superioridad 2v1 en carril externo).
- `AMBIGUOUS`: Duda explícita (ej. titularidad en duda de un mediocentro clave).

## 2. Tipos de Relación Causal (`Causal-Memory`)
- `caused`: Mecanismo directo que produce la estadística.
- `enabled`: Condición táctica o de contexto que facilita el desenlace.
- `prevented`: Mecanismo defensivo o de control que **inhibe** la estadística (fundamental para mercados `Under` o para descartar `Over` engañosos).
- `contradicts`: Evidencia contraria directa (activa el detector `Sheaf Contradictions` en `hypergraph_db.py`).
