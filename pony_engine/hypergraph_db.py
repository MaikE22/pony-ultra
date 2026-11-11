"""
PonyHypergraph DB v3.1 (SQLite-WAL + Flow Centrality + Temporal-Core + Sheaf Contradiction Detector).
Integra los avances de:
- colbymchenry/codegraph & marcosotomac/agent-mem (SQLite WAL, sub-ms local queries, zero daemon)
- Graphify-Labs/graphify (EXTRACTED / INFERRED / AMBIGUOUS epistemic tags + God Nodes)
- ousghao/xt-scouting-engine (Betweenness / Flow Bridge Centrality across 2-hop tactical chains)
- JingxuanC/causal-memory (caused / enabled / prevented / contradicts edges)
- yash194/recall (Sheaf H^1 frustrated cycle / contradiction detection)
- Evanyuan-builder/temporal-core (Explicit time-to-kickoff awareness and regime gating)
- affaan-m/ECC & VictorGjn/agent-skills (Instincts with confidence + Knowledge-Dream consolidation)
"""
import hashlib
import json
import math
import re
import sqlite3
import unicodedata
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterator, List, Optional, Tuple


def _slugify_ascii(text: str) -> str:
    norm = unicodedata.normalize("NFKD", str(text).strip().lower()).encode("ascii", "ignore").decode("ascii")
    return re.sub(r"[^a-z0-9]+", "_", norm).strip("_")

DEFAULT_DB_PATH = Path(r"D:\GOAL\memory\pony_hypergraph.sqlite")

VALID_EPISTEMIC_STATUS = ("EXTRACTED", "INFERRED", "AMBIGUOUS", "NO_DISPONIBLE", "CALCULATED")
EPISTEMIC_FACTOR: Dict[str, float] = {
    "EXTRACTED": 1.00,
    "CALCULATED": 0.95,
    "INFERRED": 0.75,
    "AMBIGUOUS": 0.45,
    "NO_DISPONIBLE": 0.25,
}
VALID_EDGE_RELATIONS = (
    "caused",
    "enabled",
    "prevented",
    "supports",
    "contradicts",
    "supersedes",
    "duel_matchup",
    "replaces",
    "correlates_with",
)


def compute_temporal_context(as_of_utc: str, kickoff_utc: Optional[str] = None) -> Dict[str, Any]:
    """
    Inspired by Evanyuan-builder/temporal-core (Aher et al. 2026):
    Explicitly computes the temporal delta between as_of_utc and kickoff_utc,
    determining the mandatory lineup uncertainty regime (EARLY_LOOKAHEAD, PRE_MATCH_24H, OFFICIAL_XI_WINDOW).
    """
    try:
        t_asof = datetime.fromisoformat(as_of_utc.replace("Z", "+00:00"))
    except Exception:
        t_asof = datetime.now(timezone.utc)

    if not kickoff_utc or kickoff_utc == as_of_utc:
        return {
            "as_of_utc": as_of_utc,
            "kickoff_utc": kickoff_utc or "UNSPECIFIED",
            "hours_to_kickoff": None,
            "temporal_regime": "STANDARD_PRE_MATCH",
            "recommended_xi_uncertainty_floor": 0.065,
            "lineup_expectation": "PROJECTED_STARTER",
        }

    try:
        t_ko = datetime.fromisoformat(kickoff_utc.replace("Z", "+00:00"))
        delta_hours = (t_ko - t_asof).total_seconds() / 3600.0
    except Exception:
        delta_hours = 24.0

    if delta_hours <= 1.25:
        regime = "OFFICIAL_XI_WINDOW"
        xi_floor = 0.015
        lineup_exp = "CONFIRMED_STARTER_REQUIRED"
    elif delta_hours <= 24.0:
        regime = "MATCHDAY_24H"
        xi_floor = 0.050
        lineup_exp = "PROJECTED_STARTER_PRESS_CONFIRMED"
    else:
        regime = "EARLY_LOOKAHEAD_48H_PLUS"
        xi_floor = 0.085
        lineup_exp = "PROJECTED_STARTER_WITH_ROTATION_RISK"

    return {
        "as_of_utc": as_of_utc,
        "kickoff_utc": kickoff_utc,
        "hours_to_kickoff": round(delta_hours, 2),
        "temporal_regime": regime,
        "recommended_xi_uncertainty_floor": xi_floor,
        "lineup_expectation": lineup_exp,
    }


class PonyHypergraphDB:
    def __init__(self, db_path: Path = DEFAULT_DB_PATH) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(str(self.db_path), timeout=5.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA synchronous=NORMAL;")
        conn.execute("PRAGMA foreign_keys=ON;")
        conn.execute("PRAGMA temp_store=MEMORY;")
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS fixtures (
                    fixture_id TEXT PRIMARY KEY,
                    competition TEXT NOT NULL,
                    season TEXT NOT NULL,
                    home_team TEXT NOT NULL,
                    away_team TEXT NOT NULL,
                    kickoff_utc TEXT,
                    venue TEXT,
                    referee TEXT DEFAULT 'REFEREE_UNCONFIRMED',
                    status TEXT DEFAULT 'SCHEDULED',
                    created_at_utc TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS runs (
                    run_id TEXT PRIMARY KEY,
                    fixture_id TEXT NOT NULL,
                    as_of_utc TEXT NOT NULL,
                    dataset_kind TEXT NOT NULL DEFAULT 'real',
                    model_version TEXT NOT NULL DEFAULT 'pony-ultra-3.4',
                    schema_version TEXT NOT NULL DEFAULT 'pony-3.4',
                    seed INTEGER NOT NULL DEFAULT 42,
                    status TEXT NOT NULL DEFAULT 'INITIALIZED',
                    receipt_sha256 TEXT,
                    FOREIGN KEY (fixture_id) REFERENCES fixtures(fixture_id)
                );

                CREATE TABLE IF NOT EXISTS source_registry (
                    source_id TEXT PRIMARY KEY,
                    run_id TEXT NOT NULL,
                    url TEXT NOT NULL,
                    provider TEXT NOT NULL,
                    published_at_utc TEXT,
                    captured_at_utc TEXT NOT NULL,
                    as_of_valid INTEGER NOT NULL DEFAULT 1,
                    content_sha256 TEXT NOT NULL,
                    epistemic_tag TEXT NOT NULL DEFAULT 'EXTRACTED'
                );

                CREATE TABLE IF NOT EXISTS nodes (
                    node_id TEXT PRIMARY KEY,
                    fixture_id TEXT NOT NULL,
                    node_type TEXT NOT NULL,
                    label TEXT NOT NULL,
                    epistemic_tag TEXT NOT NULL DEFAULT 'EXTRACTED',
                    payload_json TEXT NOT NULL DEFAULT '{}',
                    source_id TEXT,
                    updated_at_utc TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS causal_edges (
                    edge_id TEXT PRIMARY KEY,
                    fixture_id TEXT NOT NULL,
                    run_id TEXT NOT NULL,
                    source_node_id TEXT NOT NULL,
                    target_node_id TEXT NOT NULL,
                    relation TEXT NOT NULL,
                    weight REAL NOT NULL DEFAULT 1.0,
                    polarity INTEGER NOT NULL DEFAULT 1,
                    epistemic_tag TEXT NOT NULL DEFAULT 'EXTRACTED',
                    mechanism_why TEXT NOT NULL,
                    counter_hypothesis TEXT DEFAULT '',
                    sample_n INTEGER DEFAULT 0,
                    source_id TEXT,
                    created_at_utc TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS observations (
                    observation_id TEXT PRIMARY KEY,
                    fixture_id TEXT NOT NULL,
                    run_id TEXT NOT NULL,
                    subject_id TEXT NOT NULL,
                    metric TEXT NOT NULL,
                    value REAL,
                    period TEXT NOT NULL DEFAULT 'FT_90',
                    provider TEXT NOT NULL,
                    published_at_utc TEXT,
                    captured_at_utc TEXT NOT NULL,
                    epistemic_tag TEXT NOT NULL DEFAULT 'EXTRACTED'
                );

                CREATE TABLE IF NOT EXISTS predictions (
                    run_id TEXT NOT NULL,
                    market_key TEXT NOT NULL,
                    category_id TEXT NOT NULL,
                    selection_key TEXT NOT NULL,
                    line REAL,
                    direction TEXT,
                    probability_mass REAL NOT NULL,
                    push_mass REAL NOT NULL DEFAULT 0.0,
                    expected_stat REAL NOT NULL,
                    mc_std_error REAL NOT NULL DEFAULT 0.0,
                    ci_low REAL NOT NULL,
                    ci_high REAL NOT NULL,
                    status TEXT NOT NULL DEFAULT 'MODEL_READY',
                    PRIMARY KEY (run_id, selection_key)
                );

                CREATE TABLE IF NOT EXISTS comparisons (
                    run_id TEXT NOT NULL,
                    id_a TEXT NOT NULL,
                    id_b TEXT NOT NULL,
                    preference TEXT NOT NULL,
                    supporting_evidence TEXT NOT NULL,
                    contrary_evidence TEXT NOT NULL,
                    unresolved INTEGER NOT NULL DEFAULT 0,
                    PRIMARY KEY (run_id, id_a, id_b)
                );

                CREATE TABLE IF NOT EXISTS pick_decisions (
                    run_id TEXT PRIMARY KEY,
                    selected_ids_json TEXT NOT NULL,
                    reasons_json TEXT NOT NULL,
                    coverage_certificate_json TEXT NOT NULL,
                    dependencies_json TEXT NOT NULL,
                    created_at_utc TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS actuals_evaluations (
                    fixture_id TEXT NOT NULL,
                    run_id TEXT NOT NULL,
                    verified_at_utc TEXT NOT NULL,
                    actual_metrics_json TEXT NOT NULL,
                    brier_score REAL,
                    log_loss REAL,
                    settlement_audit_json TEXT NOT NULL,
                    PRIMARY KEY (fixture_id, run_id)
                );

                CREATE TABLE IF NOT EXISTS instincts (
                    instinct_id TEXT PRIMARY KEY,
                    pattern_key TEXT UNIQUE NOT NULL,
                    rule_text TEXT NOT NULL,
                    confidence REAL NOT NULL DEFAULT 0.70,
                    evidence_count INTEGER NOT NULL DEFAULT 1,
                    active INTEGER NOT NULL DEFAULT 1,
                    updated_at_utc TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS prompt_cache (
                    prompt_name TEXT PRIMARY KEY,
                    item_type TEXT NOT NULL DEFAULT 'prompt',
                    source_path TEXT NOT NULL,
                    content_sha256 TEXT NOT NULL,
                    version_label TEXT NOT NULL DEFAULT 'v3.4',
                    langfuse_synced INTEGER NOT NULL DEFAULT 0,
                    updated_at_utc TEXT NOT NULL
                );

                CREATE INDEX IF NOT EXISTS idx_nodes_fixture ON nodes(fixture_id);
                CREATE INDEX IF NOT EXISTS idx_edges_fixture_run ON causal_edges(fixture_id, run_id);
                CREATE INDEX IF NOT EXISTS idx_predictions_run ON predictions(run_id);
                CREATE INDEX IF NOT EXISTS idx_comparisons_run ON comparisons(run_id);
                """
            )
            self._seed_foundational_instincts(conn)

    def _seed_foundational_instincts(self, conn: sqlite3.Connection) -> None:
        now = datetime.now(timezone.utc).isoformat()
        defaults = [
            (
                "inst_01_sot_thinning",
                "sot_bounded_by_shots",
                "Nunca estimar SOT con Poisson independiente de Remates; usar Binomial Thinning SOT | Shots ~ Bin(Shots, p_sot) para garantizar SOT <= Shots.",
                0.98,
            ),
            (
                "inst_02_corners_state_dep",
                "corners_depend_on_game_state",
                "Los córners de un favorito suben en estado 0-0 o perdiendo y caen tras ponerse +2; ponderar el kernel de transición de estados H3.",
                0.91,
            ),
            (
                "inst_03_coach_regime",
                "filter_by_current_coach_tenure",
                "Prohibido mezclar estadísticas de un entrenador anterior con el técnico actual sin penalización por cambio de régimen (Sistema B4/C1).",
                0.95,
            ),
            (
                "inst_04_multicomp_rest",
                "calendar_all_competitions_21d",
                "El descanso efectivo se mide en todas las competiciones (Liga + Copa + Continental) en ventana de 21 días, nunca solo en Liga (Sistema A3).",
                0.96,
            ),
            (
                "inst_05_saves_opponent_sot",
                "saves_conditioned_on_rival_sot",
                "Las atajadas del arquero A dependen directamente de los tiros al arco (SOT) generados por el equipo rival B y la tasa de bloqueo defensivo.",
                0.94,
            ),
            (
                "inst_06_blocked_shots_split",
                "blocked_shots_count_in_17_not_24",
                "Ante defensas centrales de alto bloqueo frontal, priorizar Remates Totales (11-17) y Córners (07-08) sobre Tiros al Arco (18-24) porque Opta/Betano contabiliza los tiros bloqueados en Remates pero no en SOT.",
                0.95,
            ),
        ]
        for iid, key, rule, conf in defaults:
            conn.execute(
                """
                INSERT OR IGNORE INTO instincts (instinct_id, pattern_key, rule_text, confidence, evidence_count, active, updated_at_utc)
                VALUES (?, ?, ?, ?, 5, 1, ?)
                """,
                (iid, key, rule, conf, now),
            )

    def init_fixture_and_run(
        self,
        home_team: str,
        away_team: str,
        competition: str = "PENDING_VERIFICATION",
        season: str = "2026/27",
        kickoff_utc: Optional[str] = None,
        as_of_utc: Optional[str] = None,
        seed: int = 42,
    ) -> Dict[str, Any]:
        now_utc = as_of_utc or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        slug = f"{_slugify_ascii(home_team)}_vs_{_slugify_ascii(away_team)}"
        date_anchor = (kickoff_utc or now_utc)[:10]
        fixture_id = f"fix_{slug}_{date_anchor}"
        run_hash = hashlib.sha256(f"{fixture_id}_{now_utc}_{seed}".encode("utf-8")).hexdigest()[:10]
        run_id = f"run_{now_utc[:10].replace('-', '')}_{run_hash}"

        with self._connect() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO fixtures (fixture_id, competition, season, home_team, away_team, kickoff_utc, created_at_utc)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (fixture_id, competition, season, home_team, away_team, kickoff_utc or now_utc, now_utc),
            )
            conn.execute(
                """
                INSERT OR REPLACE INTO runs (run_id, fixture_id, as_of_utc, seed, status)
                VALUES (?, ?, ?, ?, 'INITIALIZED')
                """,
                (run_id, fixture_id, now_utc, seed),
            )

        temporal_ctx = compute_temporal_context(now_utc, kickoff_utc)
        return {
            "fixture_id": fixture_id,
            "run_id": run_id,
            "home_team": home_team,
            "away_team": away_team,
            "competition": competition,
            "as_of_utc": now_utc,
            "seed": seed,
            "temporal_core": temporal_ctx,
            "active_instincts": self.get_active_instincts(),
        }

    def upsert_node(
        self,
        node_id: str,
        fixture_id: str,
        node_type: str,
        label: str,
        epistemic_tag: str = "EXTRACTED",
        payload: Optional[Dict[str, Any]] = None,
        source_id: Optional[str] = None,
    ) -> None:
        tag = epistemic_tag if epistemic_tag in VALID_EPISTEMIC_STATUS else "AMBIGUOUS"
        now_utc = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        with self._connect() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO nodes (node_id, fixture_id, node_type, label, epistemic_tag, payload_json, source_id, updated_at_utc)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (node_id, fixture_id, node_type, label, tag, json.dumps(payload or {}, ensure_ascii=False), source_id, now_utc),
            )

    def add_causal_edge(
        self,
        fixture_id: str,
        run_id: str,
        source_node_id: str,
        target_node_id: str,
        relation: str,
        mechanism_why: str,
        weight: float = 1.0,
        epistemic_tag: str = "EXTRACTED",
        counter_hypothesis: str = "",
        sample_n: int = 0,
        source_id: Optional[str] = None,
    ) -> str:
        rel = relation if relation in VALID_EDGE_RELATIONS else "supports"
        polarity = -1 if rel in ("prevented", "contradicts") else 1
        tag = epistemic_tag if epistemic_tag in VALID_EPISTEMIC_STATUS else "INFERRED"
        edge_id = hashlib.sha256(
            f"{run_id}:{source_node_id}:{rel}:{target_node_id}".encode("utf-8")
        ).hexdigest()[:14]
        now_utc = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

        with self._connect() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO causal_edges
                (edge_id, fixture_id, run_id, source_node_id, target_node_id, relation, weight, polarity, epistemic_tag, mechanism_why, counter_hypothesis, sample_n, source_id, created_at_utc)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    edge_id,
                    fixture_id,
                    run_id,
                    source_node_id,
                    target_node_id,
                    rel,
                    float(weight),
                    polarity,
                    tag,
                    mechanism_why,
                    counter_hypothesis,
                    int(sample_n),
                    source_id,
                    now_utc,
                ),
            )
        return edge_id

    def compute_god_nodes(self, fixture_id: str, top_k: int = 5, run_id: Optional[str] = None) -> List[Dict[str, Any]]:
        """
        Inspired by Graphify-Labs/graphify + ousghao/xt-scouting-engine:
        Computes degree, excitatory/inhibitory mass, and 2-hop Flow Bridge Centrality
        (how strongly a node acts as a tactical connector between context/absence/coach -> market outcome).
        When run_id is given, only that run's edges are used (prevents cross-run degree inflation).
        """
        with self._connect() as conn:
            nodes = conn.execute(
                "SELECT node_id, node_type, label, epistemic_tag FROM nodes WHERE fixture_id = ?",
                (fixture_id,),
            ).fetchall()
            if run_id:
                edges = conn.execute(
                    "SELECT source_node_id, target_node_id, weight, polarity FROM causal_edges WHERE fixture_id = ? AND run_id = ?",
                    (fixture_id, run_id),
                ).fetchall()
            else:
                edges = conn.execute(
                    "SELECT source_node_id, target_node_id, weight, polarity FROM causal_edges WHERE fixture_id = ?",
                    (fixture_id,),
                ).fetchall()

        in_pos: Dict[str, float] = {}
        out_pos: Dict[str, float] = {}
        in_neg: Dict[str, float] = {}
        out_neg: Dict[str, float] = {}
        degree_map: Dict[str, int] = {}

        for e in edges:
            u = e["source_node_id"]
            v = e["target_node_id"]
            w = float(e["weight"])
            pol = int(e["polarity"])
            degree_map[u] = degree_map.get(u, 0) + 1
            degree_map[v] = degree_map.get(v, 0) + 1
            if pol > 0:
                out_pos[u] = out_pos.get(u, 0.0) + w
                in_pos[v] = in_pos.get(v, 0.0) + w
            else:
                out_neg[u] = out_neg.get(u, 0.0) + w
                in_neg[v] = in_neg.get(v, 0.0) + w

        results: List[Dict[str, Any]] = []
        for n in nodes:
            nid = n["node_id"]
            deg = degree_map.get(nid, 0)
            exc = in_pos.get(nid, 0.0) + out_pos.get(nid, 0.0)
            inh = in_neg.get(nid, 0.0) + out_neg.get(nid, 0.0)
            # Bridge centrality: nodes that both receive upstream context and emit downstream causal impact
            flow_bridge = (in_pos.get(nid, 0.0) + 0.5) * (out_pos.get(nid, 0.0) + 0.5)
            composite = deg + 0.6 * (exc + inh) + 0.4 * flow_bridge
            results.append(
                {
                    "node_id": nid,
                    "node_type": n["node_type"],
                    "label": n["label"],
                    "epistemic_tag": n["epistemic_tag"],
                    "degree": deg,
                    "excitatory_mass": round(exc, 4),
                    "inhibitory_mass": round(inh, 4),
                    "flow_bridge_score": round(flow_bridge, 4),
                    "god_node_score": round(composite, 4),
                }
            )

        results.sort(key=lambda r: (r["degree"], r["god_node_score"], r["excitatory_mass"]), reverse=True)
        return results[:top_k]

    def detect_sheaf_contradictions(self, fixture_id: str, run_id: str) -> List[Dict[str, Any]]:
        """
        Inspired by yash194/recall (Sheaf H^1 frustrated cycles) & JingxuanC/causal-memory (inhibitory edges):
        Detects when a target node simultaneously receives positive ('caused'/'enabled'/'supports')
        and negative ('prevented'/'contradicts') causal edges.
        """
        with self._connect() as conn:
            edges = conn.execute(
                """
                SELECT edge_id, source_node_id, target_node_id, relation, weight, polarity, epistemic_tag, mechanism_why, counter_hypothesis
                FROM causal_edges
                WHERE fixture_id = ? AND run_id = ?
                """,
                (fixture_id, run_id),
            ).fetchall()

        by_target: Dict[str, List[Dict[str, Any]]] = {}
        for e in edges:
            d = dict(e)
            by_target.setdefault(d["target_node_id"], []).append(d)

        contradictions: List[Dict[str, Any]] = []
        for target_id, incoming in by_target.items():
            pos = [x for x in incoming if x["polarity"] > 0]
            neg = [x for x in incoming if x["polarity"] < 0]
            if pos and neg:
                pos_w = sum(x["weight"] for x in pos)
                neg_w = sum(x["weight"] for x in neg)
                frustration_score = min(pos_w, neg_w) / max(pos_w + neg_w, 1e-9)
                contradictions.append(
                    {
                        "target_node_id": target_id,
                        "frustration_score": round(frustration_score, 4),
                        "excitatory_weight": round(pos_w, 3),
                        "inhibitory_weight": round(neg_w, 3),
                        "supporting_mechanisms": [x["mechanism_why"] for x in pos],
                        "inhibiting_mechanisms": [x["mechanism_why"] for x in neg],
                        "status": "CRITICAL_CONFLICT" if neg_w >= pos_w * 0.6 else "MODERATE_TENSION",
                    }
                )
        return contradictions

    def get_active_instincts(self) -> List[Dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT instinct_id, pattern_key, rule_text, confidence, evidence_count FROM instincts WHERE active = 1 ORDER BY confidence DESC"
            ).fetchall()
        return [dict(r) for r in rows]

    # ------------------------------------------------------------------
    # v3.2 — Bulk graph loading, market graph support, Graphify export, persistence
    # ------------------------------------------------------------------
    def load_graph_bundle(
        self,
        fixture_id: str,
        run_id: str,
        nodes: List[Dict[str, Any]],
        edges: List[Dict[str, Any]],
    ) -> Dict[str, int]:
        """
        Single-transaction load of all nodes and causal edges of a run (1 connection instead of N).
        Both nodes (for this fixture_id) and edges (for this run_id) are replaced cleanly so edits
        to input_bundle.json never leave ghost nodes or stale edges in SQLite or Graphify.
        Disconnected `market_target` nodes (0 edges) are automatically pruned on load.
        """
        now_utc = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        edge_endpoints = set()
        for e in edges:
            if e.get("source"):
                edge_endpoints.add(str(e["source"]))
            if e.get("target"):
                edge_endpoints.add(str(e["target"]))

        loaded_nodes = 0
        with self._connect() as conn:
            conn.execute("DELETE FROM causal_edges WHERE run_id = ?", (run_id,))
            conn.execute("DELETE FROM nodes WHERE fixture_id = ?", (fixture_id,))
            declared_ids = set()
            for node in nodes:
                nid = str(node["node_id"])
                ntype = str(node.get("node_type", "tactical"))
                # Prune disconnected market_target nodes if edges are present
                if edges and ("market" in ntype.lower() or nid.startswith(("cat_", "mkt_"))) and nid not in edge_endpoints:
                    continue
                declared_ids.add(nid)
                loaded_nodes += 1
                tag = node.get("epistemic_tag", "EXTRACTED")
                tag = tag if tag in VALID_EPISTEMIC_STATUS else "AMBIGUOUS"
                conn.execute(
                    """
                    INSERT OR REPLACE INTO nodes (node_id, fixture_id, node_type, label, epistemic_tag, payload_json, source_id, updated_at_utc)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        nid,
                        fixture_id,
                        ntype,
                        node.get("label", nid),
                        tag,
                        json.dumps(node.get("payload", {}), ensure_ascii=False),
                        node.get("source_id"),
                        now_utc,
                    ),
                )
            for e in edges:
                for ep in (str(e["source"]), str(e["target"])):
                    if ep not in declared_ids:
                        declared_ids.add(ep)
                        loaded_nodes += 1
                        ep_type = "market_target" if ep.startswith(("cat_", "mkt_")) else "tactical"
                        conn.execute(
                            """
                            INSERT OR REPLACE INTO nodes (node_id, fixture_id, node_type, label, epistemic_tag, payload_json, source_id, updated_at_utc)
                            VALUES (?, ?, ?, ?, 'CALCULATED', '{}', NULL, ?)
                            """,
                            (ep, fixture_id, ep_type, ep, now_utc),
                        )
                rel = e.get("relation", "supports")
                rel = rel if rel in VALID_EDGE_RELATIONS else "supports"
                polarity = -1 if rel in ("prevented", "contradicts") else 1
                tag = e.get("epistemic_tag", "EXTRACTED")
                tag = tag if tag in VALID_EPISTEMIC_STATUS else "INFERRED"
                edge_id = hashlib.sha256(f"{run_id}:{e['source']}:{rel}:{e['target']}".encode("utf-8")).hexdigest()[:14]
                conn.execute(
                    """
                    INSERT OR REPLACE INTO causal_edges
                    (edge_id, fixture_id, run_id, source_node_id, target_node_id, relation, weight, polarity, epistemic_tag, mechanism_why, counter_hypothesis, sample_n, source_id, created_at_utc)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        edge_id,
                        fixture_id,
                        run_id,
                        e["source"],
                        e["target"],
                        rel,
                        float(e.get("weight", 1.0)),
                        polarity,
                        tag,
                        e.get("why", e.get("mechanism_why", "")),
                        e.get("counter_hypothesis", ""),
                        int(e.get("sample_n", 10)),
                        e.get("source_id"),
                        now_utc,
                    ),
                )
        return {"nodes_loaded": loaded_nodes, "edges_loaded": len(edges)}

    def compute_market_graph_support(self, fixture_id: str, run_id: str) -> Dict[str, Dict[str, Any]]:
        """
        Graph -> Selector bridge v3.3 (Graphify + Causal-Memory + xT 2-hop flow + Instinct 06):
        For every target node (markets included) computes:
          direct_pos  = sum(w * epistemic_factor) over incoming caused/enabled/supports edges
          direct_neg  = sum(w * epistemic_factor) over incoming prevented/contradicts edges
          two_hop     = 0.5 * sum(w_uv * min(1, upstream_pos(u) / 2)) — support flowing through bridge nodes
          raw         = direct_pos + two_hop - direct_neg
          graph_support = clamp(0.55 + 0.43 * tanh(0.85 * raw), 0.05, 0.98) if raw >= 0
                          else clamp(0.55 * exp(1.15 * raw), 0.05, 0.55)
        Also detects if the graph contains an active shot-blocking duel node so `selector_k.py`
        can apply `inst_06_blocked_shots_split` (+boost to 07/08/11-17, -penalty to 18-24).
        """
        with self._connect() as conn:
            nodes = conn.execute(
                "SELECT node_id, node_type, label FROM nodes WHERE fixture_id = ?",
                (fixture_id,),
            ).fetchall()
            edges = conn.execute(
                "SELECT source_node_id, target_node_id, weight, polarity, epistemic_tag FROM causal_edges WHERE fixture_id = ? AND run_id = ?",
                (fixture_id, run_id),
            ).fetchall()

        has_shot_block_duel = False
        for n in nodes:
            nid_u = str(n["node_id"]).upper()
            lbl_u = str(n["label"]).upper()
            if "BLOCK" in nid_u or "BLOQUE" in lbl_u:
                has_shot_block_duel = True
                break

        in_pos: Dict[str, float] = {}
        in_neg: Dict[str, float] = {}
        incoming_pos_edges: Dict[str, List[Tuple[str, float]]] = {}
        n_edges: Dict[str, int] = {}
        for e in edges:
            v = e["target_node_id"]
            u = e["source_node_id"]
            w = float(e["weight"]) * EPISTEMIC_FACTOR.get(e["epistemic_tag"], 0.6)
            n_edges[v] = n_edges.get(v, 0) + 1
            if int(e["polarity"]) > 0:
                in_pos[v] = in_pos.get(v, 0.0) + w
                incoming_pos_edges.setdefault(v, []).append((u, w))
            else:
                in_neg[v] = in_neg.get(v, 0.0) + w

        support: Dict[str, Dict[str, Any]] = {
            "__meta__": {"has_shot_block_duel": has_shot_block_duel, "total_edges": len(edges)}
        }
        for v, count in n_edges.items():
            pos = in_pos.get(v, 0.0)
            neg = in_neg.get(v, 0.0)
            two_hop = 0.5 * sum(w * min(1.0, in_pos.get(u, 0.0) / 2.0) for u, w in incoming_pos_edges.get(v, []))
            raw = pos + two_hop - neg
            if raw >= 0.0:
                g_sup = min(0.98, max(0.05, 0.55 + 0.43 * math.tanh(0.85 * raw)))
            else:
                g_sup = min(0.55, max(0.05, 0.55 * math.exp(1.15 * raw)))
            support[v] = {
                "graph_support": round(g_sup, 4),
                "direct_pos": round(pos, 4),
                "direct_neg": round(neg, 4),
                "two_hop_flow": round(two_hop, 4),
                "raw_signal": round(raw, 4),
                "n_edges": count,
            }
        return support

    def export_graphify_json(
        self,
        fixture_id: str,
        run_id: str,
        out_path: Path,
        extra_out_paths: Optional[List[Path]] = None,
    ) -> Dict[str, int]:
        """
        Exports the run's causal hypergraph in Graphify-Labs/graphify node-link format in a single DB query.
        Writes to `out_path` and any `extra_out_paths`.
        """
        with self._connect() as conn:
            nodes = conn.execute(
                "SELECT node_id, node_type, label, epistemic_tag FROM nodes WHERE fixture_id = ?",
                (fixture_id,),
            ).fetchall()
            edges = conn.execute(
                "SELECT source_node_id, target_node_id, relation, weight, polarity, epistemic_tag, mechanism_why, counter_hypothesis FROM causal_edges WHERE fixture_id = ? AND run_id = ?",
                (fixture_id, run_id),
            ).fetchall()

        connected_ids = {e["source_node_id"] for e in edges} | {e["target_node_id"] for e in edges}
        filtered_nodes = [
            n for n in nodes
            if not edges or (n["node_id"] in connected_ids)
        ]
        node_ids = {n["node_id"] for n in filtered_nodes}
        g_nodes = [
            {
                "id": n["node_id"],
                "label": n["label"],
                "file_type": "concept",
                "source_file": f"runs/{run_id}/input_bundle.json",
                "node_type": n["node_type"],
                "epistemic_tag": n["epistemic_tag"],
            }
            for n in filtered_nodes
        ]
        g_links = []
        for e in edges:
            for endpoint in (e["source_node_id"], e["target_node_id"]):
                if endpoint not in node_ids:
                    node_ids.add(endpoint)
                    g_nodes.append(
                        {
                            "id": endpoint,
                            "label": endpoint,
                            "file_type": "concept",
                            "source_file": f"runs/{run_id}/input_bundle.json",
                            "node_type": "market" if endpoint.startswith("mkt_") else "implicit",
                            "epistemic_tag": "INFERRED",
                        }
                    )
            conf = e["epistemic_tag"] if e["epistemic_tag"] in ("EXTRACTED", "INFERRED", "AMBIGUOUS") else "INFERRED"
            g_links.append(
                {
                    "source": e["source_node_id"],
                    "target": e["target_node_id"],
                    "relation": e["relation"],
                    "confidence": conf,
                    "source_file": f"runs/{run_id}/input_bundle.json",
                    "weight": float(e["weight"]),
                    "polarity": int(e["polarity"]),
                    "rationale": e["mechanism_why"],
                    "counter_hypothesis": e["counter_hypothesis"] or "",
                }
            )
        payload = {"directed": True, "multigraph": False, "graph": {"fixture_id": fixture_id, "run_id": run_id}, "nodes": g_nodes, "links": g_links}
        serialized = json.dumps(payload, indent=2, ensure_ascii=False)
        for p in [Path(out_path)] + [Path(x) for x in (extra_out_paths or [])]:
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(serialized, encoding="utf-8")
        return {"nodes": len(g_nodes), "links": len(g_links)}

    def explain_node(self, fixture_id: str, node_id: str, run_id: Optional[str] = None) -> Dict[str, Any]:
        """Returns node metadata plus all incoming and outgoing causal edges."""
        with self._connect() as conn:
            node_row = conn.execute(
                "SELECT node_id, node_type, label, epistemic_tag, payload_json FROM nodes WHERE fixture_id = ? AND node_id = ?",
                (fixture_id, node_id),
            ).fetchone()
            if run_id:
                edges = conn.execute(
                    "SELECT source_node_id, target_node_id, relation, weight, polarity, epistemic_tag, mechanism_why, counter_hypothesis FROM causal_edges WHERE fixture_id = ? AND run_id = ? AND (source_node_id = ? OR target_node_id = ?)",
                    (fixture_id, run_id, node_id, node_id),
                ).fetchall()
            else:
                edges = conn.execute(
                    "SELECT source_node_id, target_node_id, relation, weight, polarity, epistemic_tag, mechanism_why, counter_hypothesis FROM causal_edges WHERE fixture_id = ? AND (source_node_id = ? OR target_node_id = ?)",
                    (fixture_id, node_id, node_id),
                ).fetchall()
        return {
            "node": dict(node_row) if node_row else {"node_id": node_id, "status": "IMPLICIT_OR_MARKET_NODE"},
            "incoming": [dict(e) for e in edges if e["target_node_id"] == node_id],
            "outgoing": [dict(e) for e in edges if e["source_node_id"] == node_id],
        }

    def persist_run_outputs(
        self,
        run_id: str,
        evaluated: List[Dict[str, Any]],
        comparisons: List[Dict[str, Any]],
        selected: List[Dict[str, Any]],
        coverage_certificate: Dict[str, Any],
        dependency_matrix: List[Dict[str, Any]],
        receipt_sha256: str,
    ) -> None:
        """Persists predictions, comparisons and pick decisions in one transaction (used by post-mortem/Dream)."""
        now_utc = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        with self._connect() as conn:
            conn.execute("DELETE FROM predictions WHERE run_id = ?", (run_id,))
            conn.execute("DELETE FROM comparisons WHERE run_id = ?", (run_id,))
            for c in evaluated:
                conn.execute(
                    """
                    INSERT OR REPLACE INTO predictions (run_id, market_key, category_id, selection_key, line, direction, probability_mass, push_mass, expected_stat, mc_std_error, ci_low, ci_high, status)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'MODEL_READY')
                    """,
                    (
                        run_id,
                        c.get("market_title", c["selection_key"]),
                        c.get("category_id", ""),
                        c["selection_key"],
                        c.get("line"),
                        c.get("direction"),
                        float(c.get("probability", 0.0)),
                        float(c.get("push_probability", 0.0)),
                        float(c.get("expected_stat", 0.0)),
                        float(c.get("uncertainty_bands", {}).get("monte_carlo_se", 0.0)),
                        float(c.get("ci_95_low", 0.0)),
                        float(c.get("ci_95_high", 0.0)),
                    ),
                )
            for cmp in comparisons:
                conn.execute(
                    """
                    INSERT OR REPLACE INTO comparisons (run_id, id_a, id_b, preference, supporting_evidence, contrary_evidence, unresolved)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (run_id, cmp["id_a"], cmp["id_b"], cmp["preference"], cmp["supporting_evidence"], cmp["contrary_evidence"], int(cmp["unresolved"])),
                )
            conn.execute(
                """
                INSERT OR REPLACE INTO pick_decisions (run_id, selected_ids_json, reasons_json, coverage_certificate_json, dependencies_json, created_at_utc)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    run_id,
                    json.dumps([s["selection_key"] for s in selected]),
                    json.dumps(coverage_certificate.get("razones_y_limites", []), ensure_ascii=False),
                    json.dumps(coverage_certificate, ensure_ascii=False),
                    json.dumps(dependency_matrix, ensure_ascii=False),
                    now_utc,
                ),
            )
            conn.execute(
                "UPDATE runs SET status = 'PIPELINE_COMPLETE', receipt_sha256 = ? WHERE run_id = ?",
                (receipt_sha256, run_id),
            )

    def list_runs(self, limit: int = 10) -> List[Dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT r.run_id, r.fixture_id, r.as_of_utc, r.status, r.receipt_sha256, f.home_team, f.away_team, f.competition, f.kickoff_utc
                FROM runs r LEFT JOIN fixtures f ON f.fixture_id = r.fixture_id
                ORDER BY r.as_of_utc DESC LIMIT ?
                """,
                (int(limit),),
            ).fetchall()
        return [dict(r) for r in rows]

    def upsert_prompt_cache(
        self,
        prompt_name: str,
        item_type: str,
        source_path: str,
        content_sha256: str,
        version_label: str = "v3.4",
        langfuse_synced: bool = True,
    ) -> None:
        now_utc = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        with self._connect() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO prompt_cache (prompt_name, item_type, source_path, content_sha256, version_label, langfuse_synced, updated_at_utc)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (prompt_name, item_type, source_path, content_sha256, version_label, 1 if langfuse_synced else 0, now_utc),
            )

    def list_prompt_cache(self) -> List[Dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT prompt_name, item_type, source_path, content_sha256, version_label, langfuse_synced, updated_at_utc FROM prompt_cache ORDER BY item_type, prompt_name"
            ).fetchall()
        return [dict(r) for r in rows]
