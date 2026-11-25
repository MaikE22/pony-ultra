#!/usr/bin/env python3
"""
CLI Determinista de PONY-ULTRA 3.6 (D:\\GOAL\\pony_engine\\cli.py).
Integra y conecta extremo a extremo:
- Fases 0 a 7 en un único flujo determinista (<0.6s, 0% saturación de PC).
- Reloj Temporal (Temporal-Core): impone el piso `recommended_xi_uncertainty_floor` en `TeamParams`.
- Grafo Causal (Graphify + Causal-Memory + Recall + xT 2-hop Flow):
  * Carga transaccional (`load_graph_bundle`)
  * Exportación nativa en una sola consulta a `graphify-out/graph.json` para `graphify` y `graphify-mcp`
  * Modulación física de parámetros del simulador (`apply_causal_graph_to_params`) + Instintos activos
  * Puente directo Grafo -> Selector (`compute_market_graph_support`) con penalización a huérfanos
- Simulación Conjunta 2-Fases (0-45' / 45-90') FT_90 (Dixon-Coles balanceado + Shrinkage Bayesiano + SKM Game-State + C-Binomial).
- Selección K2 (Pareto 4D ortogonal + Bradley-Terry MLE + bloqueo Sheaf >= 0.40 + colinealidad Lift/Phi O(1) POPCNT).
- Persistencia SQLite completa (`persist_run_outputs`) y salida RTK Compact Digest.
"""
import argparse
import hashlib
import inspect
import json
import os
import re
import sqlite3
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from pony_engine import __version__
from pony_engine.sentry_telemetry import (
    add_sentry_breadcrumb,
    capture_sentry_exception,
    capture_sentry_message,
    flush_sentry,
    init_sentry,
    log_sentry,
    prewarm_sentry_transport_async,
    record_sentry_metric,
    start_sentry_agent_span,
    start_sentry_span,
    start_sentry_tool_span,
    start_sentry_transaction,
)

_CATALOG_40_ATTRS = frozenset(
    {
        "CANONICAL_40_MARKETS",
        "CATALOG_BY_ID",
        "CATALOG_BY_KEY",
        "build_default_40_inventory_status",
        "generate_canonical_benchmark_offers",
        "validate_catalog_exact_40",
    }
)
_HYPERGRAPH_DB_ATTRS = frozenset({"PonyHypergraphDB", "compute_temporal_context"})


def __getattr__(name: str) -> Any:
    if name in _CATALOG_40_ATTRS:
        from pony_engine import catalog_40 as _cat40

        for attr_name in _CATALOG_40_ATTRS:
            globals().setdefault(attr_name, getattr(_cat40, attr_name))
        return globals()[name]
    if name in _HYPERGRAPH_DB_ATTRS:
        from pony_engine import hypergraph_db as _hgdb

        for attr_name in _HYPERGRAPH_DB_ATTRS:
            globals().setdefault(attr_name, getattr(_hgdb, attr_name))
        return globals()[name]
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


def _cli_attr(name: str) -> Any:
    if name in globals():
        return globals()[name]
    return __getattr__(name)


def _ensure_site_packages_paths() -> None:
    """Appends standard site-packages paths when invoked with `python -S` without running .pth hooks."""
    if not getattr(sys.flags, "no_site", 0):
        return
    candidates = [
        Path(sys.prefix) / "Lib" / "site-packages",
        Path(sys.base_prefix) / "Lib" / "site-packages",
    ]
    appdata = os.environ.get("APPDATA")
    if appdata:
        py_ver = f"Python{sys.version_info.major}{sys.version_info.minor}"
        candidates.append(Path(appdata) / "Python" / py_ver / "site-packages")
    existing = set(sys.path)
    for cand in candidates:
        cand_str = str(cand)
        if cand_str not in existing and cand.is_dir():
            sys.path.append(cand_str)
            existing.add(cand_str)


def format_rtk_compact_digest(master: Dict[str, Any]) -> str:
    """
    Compresses the full master receipt + comparison ledger + Graphify bridge into a surgical
    <38-line digest with 100% of the numbers needed for Frontier Grill-Me and Phase 7 Render.
    """
    cert = master["coverage_certificate"]
    t_core = master.get("temporal_core", {})
    g_mod = master.get("graph_param_modulations", {})
    p_met = master.get("portfolio_metrics", {}) or {}
    lf_info = master.get("langfuse_telemetry", {})
    lf_tag = f" | LF_TRACE={(lf_info.get('trace_id') or 'LOCAL')[:8]}({'SYNCED' if lf_info.get('synced') else 'LOCAL'})" if lf_info else ""
    mods_list = g_mod.get("modulations", [])
    mods_short = "; ".join(str(m) for m in mods_list) if mods_list else "NONE"
    p_depth = cert.get("pareto_dominance_depth", p_met.get("pareto_dominance_depth", 0.90))
    real_el = cert.get("real_elegibles")
    synth_el = cert.get("synthetic_benchmarks")
    elig_str = f"{cert['total_elegibles']}/{cert['evaluadas_universalmente']}"
    if synth_el:
        elig_str += f" (real={real_el}, synth={synth_el})"
    r_aud = master.get("reasoning_audit") or {}
    r_tag = ""
    if "reasoning_coefficient" in r_aud:
        r_tag = (
            f" | REASONING={r_aud['reasoning_coefficient']:.4f}"
            f"({r_aud.get('reasoning_grade', 'NA')},lazy={len(r_aud.get('lazy_agent_flags') or [])})"
        )
    ctx_parts = []
    if master.get("venue"):
        ctx_parts.append(f"VENUE={master['venue']}")
    if master.get("referee"):
        ctx_parts.append(f"REF={master['referee']}")
    ctx_tag = f" | {' | '.join(ctx_parts)}" if ctx_parts else ""
    no_off = master.get("not_offered_verified_categories") or []
    no_off_tag = f" | not_offered={len(no_off)}" if no_off else ""
    lines = [
        f"=== [RTK COMPACT DIGEST | PONY-ULTRA 3.6] run_id={master['run_id']} | fixture={master['fixture_id']}{ctx_tag}{lf_tag} ===",
        f"SIMS={master['n_sims']} (2-Phase 45'+45') | INVARIANTS_OK={master['invariants_ok']} | LAMBDA_SHRUNK=({master['shrunk_lambda_home']}, {master['shrunk_lambda_away']}) | DC_RHO={master['dixon_coles_rho']} | TEMPORAL={t_core.get('temporal_regime', 'STANDARD')} (xi_floor={t_core.get('recommended_xi_uncertainty_floor', 0.065)}){r_tag}",
        f"K2_CERT: eligibles={elig_str}{no_off_tag} | pareto_opt={cert['pareto_optimal_count']} (depth={p_depth}) | frontier={cert['potenciales_top3']} | pairs={cert['pairwise_comparisons_count']} | BT_CR={cert['bradley_terry_consistency_ratio']} | unresolved={cert['no_resueltas']} | VERIFIED={cert['coverage_verified']}",
        f"GRAPH->SIM_MODS: actions={g_mod.get('applied_count', 0)} [{mods_short}] | RECEIPT_SHA256={master['receipt_sha256']}",
    ]
    script_dist = master.get("script_distribution")
    if isinstance(script_dist, dict) and script_dist:
        def _script_sort_key(kv: Tuple[Any, Any]) -> Tuple[float, str]:
            try:
                return (-float(kv[1]), str(kv[0]))
            except (TypeError, ValueError):
                return (0.0, str(kv[0]))

        script_parts = []
        for sk, sv in sorted(script_dist.items(), key=_script_sort_key):
            try:
                script_parts.append(f"{sk}={float(sv) * 100:.1f}%")
            except (TypeError, ValueError):
                script_parts.append(f"{sk}={sv}")
        lines.append(f"SCRIPTS: {' | '.join(script_parts)}")
    lines.append("--- GOD NODES (Graphify + xT 2-Hop Flow Bridge) ---")
    for g in master.get("god_nodes", [])[:4]:
        lines.append(
            f"  * {g['node_id']} [{g['node_type']}|{g['epistemic_tag']}] deg={g['degree']} exc={g['excitatory_mass']} flow_bridge={g.get('flow_bridge_score', 0.0)} :: {g['label']}"
        )

    lines.append("--- SHEAF CONTRADICTIONS (Recall H^1 Frustrated Cycles) ---")
    if not master.get("sheaf_contradictions"):
        lines.append("  * NONE (0 frustrated cycles)")
    else:
        for c in master["sheaf_contradictions"]:
            lines.append(
                f"  * {c['target_node_id']} [{c['status']}] frust={c['frustration_score']} (+{c['excitatory_weight']}/-{c['inhibitory_weight']}) | inhib: {'; '.join(c['inhibiting_mechanisms'])}"
            )

    lines.append("--- PARETO FRONTIER & BRADLEY-TERRY TOP 8 ---")
    for idx, f_cand in enumerate(master.get("pareto_frontier_top8", []), start=1):
        lines.append(
            f"  #{idx} {f_cand['selection_key']} (Cat {f_cand['category_id']}) | BT={f_cand['bt_rating']:.4f} | Score={f_cand['universal_score']:.4f} | P={f_cand['probability']*100:.1f}% [CI95_low={f_cand['ci_95_low']*100:.1f}%] | Tail={f_cand.get('tail_safety', 0.7):.3f} | Graph={f_cand.get('tactical_support', 0.7):.3f} (orphan={f_cand.get('graph_orphan', False)}) | Pareto={f_cand['is_pareto_optimal']}"
        )

    lines.append(f"--- SELECTED TOP 3 ({master['selection_status']}) ---")
    for p in master.get("selected_picks", []):
        unc = p.get("uncertainty_bands", {})
        lines.append(
            f"  [PICK {p['pick_rank']}] {p['selection_key']} | Cat={p['category_id']} | Title='{p['market_title']}' | OddsID={p.get('odds_identification_only')} | P={p['probability']*100:.2f}% | E[stat]={p['expected_stat']} (SD={p.get('std_stat')}, z={p.get('z_buffer')}) | CI95=[{p['ci_95_low']*100:.1f}% - {p['ci_95_high']*100:.1f}%] | BT={p.get('bradley_terry_rating', 0):.4f} | GraphSup={p.get('tactical_support_score')} (orphan={p.get('graph_orphan', False)}, frust={p.get('frustration_penalty', 0.0)}) | Stress={p.get('stress_test_survival')} | n={unc.get('sample_n')} | Rule={p.get('settlement_rule')}"
        )

    port_suffix = (
        f" [PORTFOLIO_3WAY: P(1^2^3)={p_met['top3_joint_hit_prob']*100:.1f}% | P(>=2)={p_met.get('top3_at_least_2_prob', 0.0)*100:.1f}% | P(0/3)={p_met.get('top3_all_fail_prob', 0.0)*100:.1f}% | Lift3={p_met.get('joint_3way_lift', 1.0)}x | EntropyEff={p_met.get('portfolio_entropy_efficiency', 1.0):.3f}]"
        if "top3_joint_hit_prob" in p_met
        else ""
    )
    lines.append(f"--- JOINT DEPENDENCY MATRIX P(A ^ B) & PHI CORRELATION{port_suffix} ---")
    for d in master.get("dependency_matrix", []):
        if "p_a_and_b" in d:
            lines.append(
                f"  * {d['pick_a']} ^ {d['pick_b']}: P(A)={d['p_a']*100:.2f}%, P(B)={d['p_b']*100:.2f}% -> P(A^B)={d['p_a_and_b']*100:.2f}% | P(B|A)={d['p_b_given_a']*100:.2f}% | Indep={d['independence_baseline']*100:.2f}% | Lift={d['correlation_lift']}x | phi={d.get('phi_correlation', 0.0):.3f} | {d['mechanical_relation']}"
            )
    if cert.get("razones_y_limites"):
        lines.append(f"--- FILTERED IN FRONTIER: {' | '.join(cert['razones_y_limites'][:5])} ---")
    return "\n".join(lines)


def _open_hypergraph_db_ro() -> Any:
    """Opens PonyHypergraphDB in read-only mode when supported, with safe fallback."""
    db_cls = _cli_attr("PonyHypergraphDB")
    try:
        sig = inspect.signature(db_cls.__init__)
        if "read_only" in sig.parameters:
            return db_cls(read_only=True)
    except (TypeError, ValueError, FileNotFoundError, sqlite3.OperationalError):
        pass
    try:
        return db_cls(read_only=True)
    except (TypeError, FileNotFoundError, sqlite3.OperationalError):
        return db_cls()


def _parse_utc_iso(ts: Any) -> Optional[datetime]:
    if not isinstance(ts, str):
        return None
    s = ts.strip()
    if not s or s.upper() in ("NONE", "NULL", "UNSPECIFIED"):
        return None
    try:
        if s.endswith("Z"):
            s = s[:-1] + "+00:00"
        dt = datetime.fromisoformat(s)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    except ValueError:
        return None


def _extract_venue_and_referee(
    bundle: Dict[str, Any],
    fix_meta: Dict[str, Any],
    nodes_list: List[Any],
) -> Tuple[Optional[str], Optional[str]]:
    """Extracts venue and referee from bundle, 0_fixture.json, or context/referee/venue nodes."""
    invalid_vals = {
        "",
        "NONE",
        "NULL",
        "UNSPECIFIED",
        "VENUE_UNCONFIRMED",
        "REFEREE_UNCONFIRMED",
        "UNCONFIRMED",
        "NO_DISPONIBLE",
        "TBD",
        "UNKNOWN",
    }
    b_meta = bundle.get("fixture_meta") if isinstance(bundle.get("fixture_meta"), dict) else {}

    venue_val: Optional[str] = None
    for cand_v in (
        bundle.get("venue"),
        bundle.get("stadium"),
        fix_meta.get("venue"),
        fix_meta.get("stadium"),
        b_meta.get("venue"),
        b_meta.get("stadium"),
    ):
        if isinstance(cand_v, dict):
            v_name = str(cand_v.get("name") or cand_v.get("venue") or cand_v.get("stadium") or "").strip()
            if v_name and v_name.upper() not in invalid_vals:
                venue_val = v_name
                break
        elif isinstance(cand_v, str) and cand_v.strip().upper() not in invalid_vals:
            venue_val = cand_v.strip()
            break
    if venue_val is None:
        for cand_dict in (
            bundle.get("venue_weather"),
            bundle.get("stadium_weather"),
            bundle.get("weather"),
            bundle.get("context"),
            bundle.get("match_context"),
            bundle.get("environment"),
            fix_meta.get("venue_weather"),
            fix_meta.get("stadium_weather"),
            fix_meta.get("weather"),
            b_meta.get("venue_weather"),
            b_meta.get("stadium_weather"),
            b_meta.get("weather"),
        ):
            if isinstance(cand_dict, dict):
                v_name = str(cand_dict.get("name") or cand_dict.get("venue") or cand_dict.get("stadium") or "").strip()
                if v_name and v_name.upper() not in invalid_vals:
                    venue_val = v_name
                    break

    if not venue_val and nodes_list:
        venue_pat = re.compile(r"(?:Estadio|Venue|Stadium|Sede)\s*[:\-]\s*([^|;\n\(\)]+)", re.IGNORECASE)
        named_venue_pat = re.compile(
            r"\b((?:Estadio|Stade|Stadion|Stadio)\s+[A-ZÁÉÍÓÚÑÜ][A-Za-zÀ-ÿ0-9'\-\. ]{2,45}?)(?=[,;:\(\)\|]|\s+\d|\s*$)"
            r"|\b([A-ZÁÉÍÓÚÑÜ][A-Za-zÀ-ÿ'\-\.]+(?:\s+[A-ZÁÉÍÓÚÑÜ][A-Za-zÀ-ÿ'\-\.]+){0,3}\s+(?:Stadium|Arena|Park))\b"
        )
        for n in nodes_list:
            if not isinstance(n, dict):
                continue
            for vk in ("venue", "stadium"):
                nv = n.get(vk)
                if isinstance(nv, str) and nv.strip().upper() not in invalid_vals:
                    venue_val = nv.strip()
                    break
            if venue_val:
                break
            nid_u = str(n.get("node_id") or "").upper()
            ntype_u = str(n.get("node_type") or "").upper()
            lbl = str(n.get("label") or "")
            if (
                "VENUE" in ntype_u
                or "STADIUM" in ntype_u
                or "CONTEXT" in ntype_u
                or "TACTICAL_SYSTEM" in ntype_u
                or nid_u.startswith(("N_CTX", "N_VENUE", "N_STADIUM", "CONTEXT_", "N_COACH"))
            ):
                mv = venue_pat.search(lbl)
                if mv:
                    cand_vs = mv.group(1).strip().rstrip(",.")
                    if cand_vs and cand_vs.upper() not in invalid_vals:
                        venue_val = cand_vs
                        break
                mv2 = named_venue_pat.search(lbl)
                if mv2:
                    cand_vs2 = (mv2.group(1) or mv2.group(2) or "").strip().rstrip(",.")
                    if cand_vs2 and cand_vs2.upper() not in invalid_vals:
                        venue_val = cand_vs2
                        break

    referee_val: Optional[str] = None
    for cand_r in (
        bundle.get("referee"),
        bundle.get("referee_name"),
        bundle.get("context_referee"),
        fix_meta.get("referee"),
        fix_meta.get("referee_name"),
        b_meta.get("referee"),
        b_meta.get("referee_name"),
        b_meta.get("context_referee"),
        (bundle.get("context") or {}).get("referee") if isinstance(bundle.get("context"), dict) else None,
        (bundle.get("match_context") or {}).get("referee") if isinstance(bundle.get("match_context"), dict) else None,
    ):
        if isinstance(cand_r, dict):
            r_name = str(
                cand_r.get("name")
                or cand_r.get("referee")
                or cand_r.get("referee_name")
                or cand_r.get("full_name")
                or ""
            ).strip()
            if r_name and r_name.upper() not in invalid_vals:
                referee_val = r_name
                break
        elif isinstance(cand_r, str) and cand_r.strip().upper() not in invalid_vals:
            referee_val = cand_r.strip()
            break

    if not referee_val and nodes_list:
        ref_pat = re.compile(
            r"(?:Árbitro|Arbitro|Referee)\s*(?:principal|central|designado|oficial)?\s*[:\-]?\s*"
            r"([A-ZÁÉÍÓÚÑÜ][A-Za-zÀ-ÿ'\-.]+(?:\s+(?:de\s+|del\s+|da\s+|dos\s+|van\s+|von\s+)?[A-ZÁÉÍÓÚÑÜ][A-Za-zÀ-ÿ'\-.]+){1,4})"
        )
        for n in nodes_list:
            if not isinstance(n, dict):
                continue
            for rk in ("referee_name", "referee"):
                nr = n.get(rk)
                if isinstance(nr, str) and nr.strip().upper() not in invalid_vals:
                    referee_val = nr.strip()
                    break
            if referee_val:
                break
            nid_u = str(n.get("node_id") or "").upper()
            ntype_u = str(n.get("node_type") or "").upper()
            lbl = str(n.get("label") or "")
            if (
                "REFEREE" in ntype_u
                or nid_u.startswith(("N_CTX_REF", "N_REF", "CONTEXT_REFEREE"))
                or any(k in lbl.upper() for k in ("ÁRBITRO", "ARBITRO", "REFEREE"))
            ):
                m = ref_pat.search(lbl)
                if m:
                    referee_val = m.group(1).strip().rstrip(".,;")
                    break

    return venue_val, referee_val


def cmd_init_run(args: argparse.Namespace) -> None:
    db = _cli_attr("PonyHypergraphDB")()
    info = db.init_fixture_and_run(
        home_team=args.home,
        away_team=args.away,
        competition=args.competition,
        season=args.season,
        kickoff_utc=args.kickoff,
        as_of_utc=args.as_of,
        seed=args.seed,
    )
    run_dir = BASE_DIR / "runs" / info["run_id"]
    run_dir.mkdir(parents=True, exist_ok=True)
    (run_dir / "0_fixture.json").write_text(json.dumps(info, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(info, indent=2, ensure_ascii=False))


def cmd_temporal_check(args: argparse.Namespace) -> None:
    as_of_utc = getattr(args, "as_of", None) or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    kickoff_utc = getattr(args, "kickoff", None)
    res = _cli_attr("compute_temporal_context")(as_of_utc, kickoff_utc)
    print(json.dumps(res, indent=2, ensure_ascii=False))


def backfill_metadata(
    db: Optional[Any] = None,
    runs_root: Optional[Path] = None,
) -> Dict[str, Any]:
    """
    Idempotent administrative backfill for historical SQLite rows:
    1. Rehydrates missing `source_registry` rows from `runs/run_*/input_bundle.json` (including
       intra-bundle `source_id` collisions) and sets `as_of_valid = 0` when `published_at_utc > runs.as_of_utc`.
    2. Backfills `fixtures` (`venue`, `referee`, `competition`, `kickoff_utc`) from `input_bundle.json`,
       `0_fixture.json`, and SQLite `nodes` when currently empty/placeholder.
    3. Synchronizes `instincts.rule_text` with `_FOUNDATIONAL_INSTINCTS` without modifying
       `confidence`, `evidence_count`, `active`, or `updated_at_utc`.
    """
    from pony_engine.hypergraph_db import VALID_EPISTEMIC_STATUS, _FOUNDATIONAL_INSTINCTS

    db_inst = db if db is not None else _cli_attr("PonyHypergraphDB")()
    r_root = Path(runs_root) if runs_root is not None else (BASE_DIR / "runs")
    invalid_vals = {
        "",
        "NONE",
        "NULL",
        "UNSPECIFIED",
        "VENUE_UNCONFIRMED",
        "REFEREE_UNCONFIRMED",
        "UNCONFIRMED",
        "NO_DISPONIBLE",
        "TBD",
        "UNKNOWN",
    }

    sources_inserted = 0
    sources_temporal_flagged = 0
    fixtures_venue_updated = 0
    fixtures_referee_updated = 0
    fixtures_competition_updated = 0
    fixtures_kickoff_updated = 0
    instincts_rule_text_updated = 0
    runs_scanned = 0

    with db_inst._connect() as conn:
        run_rows = conn.execute(
            """
            SELECT r.run_id, r.fixture_id, r.as_of_utc,
                   f.competition, f.kickoff_utc, f.venue, f.referee
            FROM runs r
            JOIN fixtures f ON f.fixture_id = r.fixture_id
            ORDER BY r.as_of_utc ASC, r.run_id ASC
            """
        ).fetchall()

        existing_src_rows = conn.execute(
            "SELECT run_id, source_id, url, published_at_utc, as_of_valid FROM source_registry"
        ).fetchall()
        existing_src_by_pk: Dict[Tuple[str, str], Dict[str, Any]] = {}
        existing_urls_by_run: Dict[str, set[str]] = {}
        for sr in existing_src_rows:
            rid_s = str(sr["run_id"])
            sid_s = str(sr["source_id"])
            url_s = str(sr["url"])
            existing_src_by_pk[(rid_s, sid_s)] = dict(sr)
            existing_urls_by_run.setdefault(rid_s, set()).add(url_s)

        fixture_state: Dict[str, Dict[str, Any]] = {}
        for rr in run_rows:
            fid = str(rr["fixture_id"])
            if fid not in fixture_state:
                fixture_state[fid] = {
                    "competition": rr["competition"],
                    "kickoff_utc": rr["kickoff_utc"],
                    "venue": rr["venue"],
                    "referee": rr["referee"],
                }

        for rr in run_rows:
            rid = str(rr["run_id"])
            fid = str(rr["fixture_id"])
            r_as_of = str(rr["as_of_utc"] or "")
            as_of_dt = _parse_utc_iso(r_as_of)

            # Audit existing source_registry rows for temporal validity against runs.as_of_utc
            for (er_rid, er_sid), er_info in list(existing_src_by_pk.items()):
                if er_rid != rid:
                    continue
                pub_dt_existing = _parse_utc_iso(er_info.get("published_at_utc"))
                if pub_dt_existing is not None and as_of_dt is not None and pub_dt_existing > as_of_dt:
                    if int(er_info.get("as_of_valid", 1)) != 0:
                        conn.execute(
                            "UPDATE source_registry SET as_of_valid = 0 WHERE run_id = ? AND source_id = ?",
                            (rid, er_sid),
                        )
                        er_info["as_of_valid"] = 0
                        sources_temporal_flagged += 1

            r_dir = r_root / rid
            bundle_file = r_dir / "input_bundle.json"
            fix_file = r_dir / "0_fixture.json"
            bundle: Dict[str, Any] = {}
            fix_meta: Dict[str, Any] = {}

            if bundle_file.is_file():
                try:
                    bundle = json.loads(bundle_file.read_text(encoding="utf-8"))
                except Exception:
                    bundle = {}
            if fix_file.is_file():
                try:
                    fix_meta = json.loads(fix_file.read_text(encoding="utf-8"))
                except Exception:
                    fix_meta = {}

            if bundle or fix_meta:
                runs_scanned += 1

            # 1. Rehydrate missing source_registry rows from bundle["sources"]
            raw_sources = bundle.get("sources") if isinstance(bundle.get("sources"), list) else []
            run_urls = existing_urls_by_run.setdefault(rid, set())
            for item in raw_sources:
                if isinstance(item, str):
                    url = item.strip()
                    if not url:
                        continue
                    source_id = f"src_{hashlib.sha256(f'{rid}:{url}'.encode('utf-8')).hexdigest()[:12]}"
                    provider = url.split("/")[2] if "://" in url else url.split()[0]
                    pub_utc = None
                    cap_utc = r_as_of or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
                    valid = 1
                    c_sha = hashlib.sha256(url.encode("utf-8")).hexdigest()[:16]
                    tag = "EXTRACTED"
                elif isinstance(item, dict):
                    url = str(item.get("url") or item.get("source") or item.get("name") or "").strip()
                    if not url:
                        continue
                    source_id = str(
                        item.get("source_id")
                        or f"src_{hashlib.sha256(f'{rid}:{url}'.encode('utf-8')).hexdigest()[:12]}"
                    )
                    provider = str(item.get("provider") or (url.split("/")[2] if "://" in url else "web"))
                    pub_utc = item.get("published_at_utc") or item.get("published_at")
                    cap_utc = str(
                        item.get("captured_at_utc")
                        or item.get("captured_at")
                        or r_as_of
                        or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
                    )
                    valid = int(item.get("as_of_valid", 1))
                    c_sha = str(item.get("content_sha256") or hashlib.sha256(url.encode("utf-8")).hexdigest()[:16])
                    tag = str(item.get("epistemic_tag", "EXTRACTED"))
                    if tag not in VALID_EPISTEMIC_STATUS:
                        tag = "EXTRACTED"
                else:
                    continue

                pub_dt = _parse_utc_iso(pub_utc)
                if pub_dt is not None and as_of_dt is not None and pub_dt > as_of_dt:
                    valid = 0

                if (rid, source_id) in existing_src_by_pk:
                    existing_url = str(existing_src_by_pk[(rid, source_id)].get("url") or "")
                    if existing_url == url or url in run_urls:
                        if valid == 0 and int(existing_src_by_pk[(rid, source_id)].get("as_of_valid", 1)) != 0:
                            conn.execute(
                                "UPDATE source_registry SET as_of_valid = 0 WHERE run_id = ? AND source_id = ?",
                                (rid, source_id),
                            )
                            existing_src_by_pk[(rid, source_id)]["as_of_valid"] = 0
                            sources_temporal_flagged += 1
                        continue
                    source_id = f"{source_id}_{hashlib.sha256(url.encode('utf-8')).hexdigest()[:6]}"
                    if (rid, source_id) in existing_src_by_pk:
                        continue
                elif url in run_urls:
                    continue

                conn.execute(
                    """
                    INSERT OR IGNORE INTO source_registry
                    (source_id, run_id, url, provider, published_at_utc, captured_at_utc, as_of_valid, content_sha256, epistemic_tag)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (source_id, rid, url, provider, pub_utc, cap_utc, valid, c_sha, tag),
                )
                existing_src_by_pk[(rid, source_id)] = {
                    "run_id": rid,
                    "source_id": source_id,
                    "url": url,
                    "published_at_utc": pub_utc,
                    "as_of_valid": valid,
                }
                run_urls.add(url)
                sources_inserted += 1

            # 2. Backfill fixture metadata (venue, referee, competition, kickoff_utc)
            f_cur = fixture_state[fid]
            nodes_list = (
                bundle.get("nodes")
                if isinstance(bundle.get("nodes"), list)
                else (bundle.get("graph_nodes") if isinstance(bundle.get("graph_nodes"), list) else [])
            )
            if not nodes_list:
                db_nodes = conn.execute(
                    "SELECT node_id, node_type, label, payload_json FROM nodes WHERE fixture_id = ? AND run_id IN (?, '')",
                    (fid, rid),
                ).fetchall()
                nodes_list = []
                for dn in db_nodes:
                    nd = {"node_id": dn["node_id"], "node_type": dn["node_type"], "label": dn["label"]}
                    try:
                        pj = json.loads(dn["payload_json"] or "{}")
                        if isinstance(pj, dict):
                            for k, v in pj.items():
                                nd.setdefault(k, v)
                    except Exception:
                        pass
                    nodes_list.append(nd)

            venue_val, referee_val = _extract_venue_and_referee(bundle, fix_meta, nodes_list)
            cur_venue = str(f_cur.get("venue") or "").strip()
            if venue_val and cur_venue.upper() in invalid_vals:
                conn.execute("UPDATE fixtures SET venue = ? WHERE fixture_id = ?", (venue_val, fid))
                f_cur["venue"] = venue_val
                fixtures_venue_updated += 1

            cur_ref = str(f_cur.get("referee") or "").strip()
            if referee_val and cur_ref.upper() in invalid_vals:
                conn.execute("UPDATE fixtures SET referee = ? WHERE fixture_id = ?", (referee_val, fid))
                f_cur["referee"] = referee_val
                fixtures_referee_updated += 1

            comp_cand = str(bundle.get("competition") or fix_meta.get("competition") or "").strip()
            cur_comp = str(f_cur.get("competition") or "").strip()
            if comp_cand and comp_cand not in ("PENDING_VERIFICATION", "OFFICIALLY_VERIFIED") and cur_comp in (
                "",
                "PENDING_VERIFICATION",
                "OFFICIALLY_VERIFIED",
            ):
                conn.execute("UPDATE fixtures SET competition = ? WHERE fixture_id = ?", (comp_cand, fid))
                f_cur["competition"] = comp_cand
                fixtures_competition_updated += 1

            ko_cand = (
                bundle.get("kickoff_utc")
                or fix_meta.get("kickoff_utc")
                or ((fix_meta.get("temporal_core") or {}).get("kickoff_utc") if isinstance(fix_meta.get("temporal_core"), dict) else None)
            )
            ko_str = str(ko_cand or "").strip()
            cur_ko = str(f_cur.get("kickoff_utc") or "").strip()
            if ko_str and ko_str.upper() not in invalid_vals and ko_str != r_as_of:
                if cur_ko.upper() in invalid_vals or cur_ko == r_as_of:
                    conn.execute("UPDATE fixtures SET kickoff_utc = ? WHERE fixture_id = ?", (ko_str, fid))
                    f_cur["kickoff_utc"] = ko_str
                    fixtures_kickoff_updated += 1

        # 3. Synchronize drifted foundational rule_text (specifically inst_11 or banned legacy odds wording)
        # without touching genuine post-mortem learned lessons on inst_02/06/10 or confidence/evidence_count.
        for iid, _pkey, expected_rule, _conf in _FOUNDATIONAL_INSTINCTS:
            i_row = conn.execute(
                "SELECT rule_text FROM instincts WHERE instinct_id = ?",
                (iid,),
            ).fetchone()
            if i_row is None:
                continue
            cur_rule = str(i_row["rule_text"] or "")
            needs_sync = (
                iid == "inst_11_market_line_divergence_guard" and cur_rule != expected_rule
            ) or ("respaldo de cuota" in cur_rule.lower() and cur_rule != expected_rule)
            if needs_sync:
                conn.execute(
                    "UPDATE instincts SET rule_text = ? WHERE instinct_id = ?",
                    (expected_rule, iid),
                )
                instincts_rule_text_updated += 1

    return {
        "status": "OK",
        "runs_scanned": runs_scanned,
        "sources_inserted": sources_inserted,
        "sources_temporal_flagged": sources_temporal_flagged,
        "fixtures_venue_updated": fixtures_venue_updated,
        "fixtures_referee_updated": fixtures_referee_updated,
        "fixtures_competition_updated": fixtures_competition_updated,
        "fixtures_kickoff_updated": fixtures_kickoff_updated,
        "instincts_rule_text_updated": instincts_rule_text_updated,
    }


def cmd_backfill_metadata(args: argparse.Namespace) -> None:
    runs_dir = Path(args.runs_dir) if getattr(args, "runs_dir", None) else None
    res = backfill_metadata(runs_root=runs_dir)
    print(json.dumps(res, indent=2, ensure_ascii=False))


def _normalize_set_piece_audit(
    raw_sp: Any,
    player_aliases: Optional[Dict[str, str]] = None,
) -> Optional[Dict[str, Any]]:
    """Normalizes string/alias set_piece_audit entries into canonical dict form without data loss."""
    if not isinstance(raw_sp, dict) or not raw_sp:
        return None
    aliases = player_aliases if isinstance(player_aliases, dict) else {}
    norm_sp: Dict[str, Any] = dict(raw_sp)

    def _alias_name(nm: Any) -> Any:
        if isinstance(nm, str) and nm.strip() in aliases:
            return aliases[nm.strip()]
        return nm

    for side in ("home", "away"):
        side_sub = raw_sp.get(side) if isinstance(raw_sp.get(side), dict) else {}
        if f"{side}_pen_taker" not in norm_sp:
            for alt_k in (f"{side}_penalty_taker", f"{side}_pk_taker"):
                if raw_sp.get(alt_k) is not None:
                    norm_sp[f"{side}_pen_taker"] = raw_sp[alt_k]
                    break
            else:
                for sub_k in ("pen_taker", "penalty_taker", "pk_taker"):
                    if side_sub.get(sub_k) is not None:
                        norm_sp[f"{side}_pen_taker"] = side_sub[sub_k]
                        break
        pen_v = norm_sp.get(f"{side}_pen_taker")
        if isinstance(pen_v, str) and pen_v.strip():
            norm_sp[f"{side}_pen_taker"] = {"player": _alias_name(pen_v.strip())}
        elif isinstance(pen_v, dict):
            p_cp = dict(pen_v)
            raw_pn = p_cp.get("player") or p_cp.get("player_name") or p_cp.get("name")
            if raw_pn:
                p_cp["player"] = _alias_name(raw_pn)
            norm_sp[f"{side}_pen_taker"] = p_cp

        if f"{side}_fk_taker" not in norm_sp:
            for alt_fk in (f"{side}_free_kick_taker", f"{side}_freekick_taker"):
                if raw_sp.get(alt_fk) is not None:
                    norm_sp[f"{side}_fk_taker"] = raw_sp[alt_fk]
                    break
            else:
                for sub_fk in ("fk_taker", "free_kick_taker"):
                    if side_sub.get(sub_fk) is not None:
                        norm_sp[f"{side}_fk_taker"] = side_sub[sub_fk]
                        break
        fk_v = norm_sp.get(f"{side}_fk_taker")
        if isinstance(fk_v, str) and fk_v.strip():
            norm_sp[f"{side}_fk_taker"] = {"player": _alias_name(fk_v.strip())}
        elif isinstance(fk_v, list) and fk_v:
            norm_sp[f"{side}_fk_taker"] = {"players": [_alias_name(x) for x in fk_v if x]}
        elif isinstance(fk_v, dict):
            f_cp = dict(fk_v)
            raw_fn = f_cp.get("player") or f_cp.get("player_name") or f_cp.get("name")
            if raw_fn:
                f_cp["player"] = _alias_name(raw_fn)
            if isinstance(f_cp.get("players"), list):
                f_cp["players"] = [_alias_name(x) for x in f_cp["players"] if x]
            norm_sp[f"{side}_fk_taker"] = f_cp
    return norm_sp


def _augment_nodes_with_bundle_context(
    base_nodes: List[Dict[str, Any]],
    bundle: Dict[str, Any],
) -> List[Dict[str, Any]]:
    """
    Synthesizes read-only context nodes for top-level `referee` or `venue_weather` numeric fields
    ONLY when no existing graph node already carries those metrics, preventing silent context loss.
    """
    out = list(base_nodes)
    ref_obj = bundle.get("referee")
    if isinstance(ref_obj, dict):
        yc = ref_obj.get("yellows_per_match")
        if yc is None:
            yc = ref_obj.get("avg_cards") if ref_obj.get("avg_cards") is not None else ref_obj.get("cards_per_match")
        cyc = ref_obj.get("career_yellows_per_match")
        if yc is not None or cyc is not None:
            card_re = re.compile(r"\d+(?:[.,]\d+)?\s*(?:amarillas|tarjetas|(?:yellow\s+)?cards|yc)\b", re.IGNORECASE)
            has_ref_cards_node = any(
                isinstance(n, dict)
                and (
                    "REF" in str(n.get("node_id", "")).upper()
                    or "REFEREE" in str(n.get("node_type", "")).upper()
                    or "ARBITR" in str(n.get("label", "")).upper()
                )
                and card_re.search(f"{n.get('label', '')} {n.get('description', '')}")
                for n in out
            )
            if not has_ref_cards_node:
                r_nm = str(ref_obj.get("name") or ref_obj.get("referee") or "Referee").strip()
                parts = [f"Referee {r_nm}:"]
                if yc is not None:
                    sn = ref_obj.get("sample_n")
                    sn_txt = f" (n={int(sn)})" if isinstance(sn, (int, float)) and not isinstance(sn, bool) else ""
                    parts.append(f"{float(yc):.2f} amarillas/p{sn_txt}")
                if cyc is not None:
                    parts.append(f"carrera {float(cyc):.2f} amarillas/p")
                out.append(
                    {
                        "node_id": "N_BUNDLE_REFEREE_CTX",
                        "node_type": "CONTEXT_REFEREE",
                        "label": " ".join(parts),
                        "epistemic_tag": str(ref_obj.get("epistemic_tag") or "EXTRACTED"),
                    }
                )
    vw_obj = bundle.get("venue_weather") if isinstance(bundle.get("venue_weather"), dict) else None
    if vw_obj:
        alt_m = vw_obj.get("altitude_m")
        if isinstance(alt_m, (int, float)) and not isinstance(alt_m, bool) and float(alt_m) >= 2000.0:
            has_alt_node = any(
                isinstance(n, dict)
                and (
                    "ALTITUDE" in str(n.get("node_id", "")).upper()
                    or "MSNM" in str(n.get("label", "")).upper()
                    or "ALTURA" in str(n.get("label", "")).upper()
                )
                for n in out
            )
            if not has_alt_node:
                out.append(
                    {
                        "node_id": "N_BUNDLE_ALTITUDE_CTX",
                        "node_type": "CONTEXT_ENVIRONMENTAL",
                        "label": f"Altitud {int(round(float(alt_m)))} msnm",
                        "epistemic_tag": "EXTRACTED",
                    }
                )
    return out


def cmd_run_pipeline(args: argparse.Namespace) -> None:
    _ensure_site_packages_paths()
    prewarm_sentry_transport_async()
    if not getattr(args, "no_langfuse", False):
        try:
            from pony_engine.langfuse_bridge import prewarm_langfuse_async

            prewarm_langfuse_async()
        except Exception:
            pass

    from pony_engine.selector_k import evaluate_universal_eligibility, generate_comparisons_and_select_top3
    from pony_engine.simulator_ft90 import (
        apply_causal_graph_to_params,
        evaluate_offer_on_simulations,
        simulate_fixture_ft90,
        team_params_from_config,
    )

    t_pipeline_start = time.perf_counter()
    db = _cli_attr("PonyHypergraphDB")()
    run_dir = BASE_DIR / "runs" / args.run_id
    run_dir.mkdir(parents=True, exist_ok=True)

    raw_ib = getattr(args, "input_bundle", None)
    bundle_path = Path(raw_ib) if raw_ib else (run_dir / "input_bundle.json")
    if not bundle_path.exists():
        raise FileNotFoundError(f"Input bundle not found at {bundle_path}")

    raw_bundle_text = bundle_path.read_text(encoding="utf-8")
    from scripts.hook_gate import _validate_input_bundle_content

    valid_bundle, bundle_msg = _validate_input_bundle_content(raw_bundle_text)
    if not valid_bundle:
        raise ValueError(f"Input bundle validation failed in cli.py: {bundle_msg}")

    bundle: Dict[str, Any] = json.loads(raw_bundle_text)
    fixture_id = bundle["fixture_id"]
    run_id = bundle.get("run_id", args.run_id)
    seed = int(bundle.get("seed", 42))
    n_sims = int(bundle.get("n_sims", 5000))
    dc_rho = float(bundle.get("dixon_coles_rho", -0.07))
    raw_nodes_list = bundle.get("nodes") if bundle.get("nodes") is not None else (bundle.get("graph_nodes") or [])
    nodes_list = list(raw_nodes_list) if isinstance(raw_nodes_list, list) else []

    # 0. Temporal-Core integration: load 0_fixture.json if present & compute temporal floor
    t_p0 = time.perf_counter()
    fixture_file = run_dir / "0_fixture.json"
    as_of_utc = bundle.get("as_of_utc")
    kickoff_utc = bundle.get("kickoff_utc")
    if kickoff_utc and str(kickoff_utc).strip().upper() in ("", "NONE", "NULL", "UNSPECIFIED"):
        kickoff_utc = None
    fix_meta: Dict[str, Any] = {}
    if fixture_file.exists():
        try:
            fix_meta = json.loads(fixture_file.read_text(encoding="utf-8"))
            as_of_utc = as_of_utc or fix_meta.get("as_of_utc")
            ko_meta = fix_meta.get("kickoff_utc") or (fix_meta.get("temporal_core") or {}).get("kickoff_utc")
            if not kickoff_utc and ko_meta and str(ko_meta).strip().upper() not in ("", "NONE", "NULL", "UNSPECIFIED"):
                kickoff_utc = ko_meta
        except Exception as fix_exc:
            log_sentry("warning", "pony.cli.fixture_meta_read_error", run_id=run_id, error=str(fix_exc))
    as_of_utc = as_of_utc or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    temporal_ctx = _cli_attr("compute_temporal_context")(as_of_utc, kickoff_utc)
    if fix_meta and kickoff_utc and (fix_meta.get("temporal_core") or {}).get("kickoff_utc") == "UNSPECIFIED":
        fix_meta["temporal_core"] = temporal_ctx
        fixture_file.write_text(json.dumps(fix_meta, indent=2, ensure_ascii=False), encoding="utf-8")

    venue_val, referee_val = _extract_venue_and_referee(bundle, fix_meta, nodes_list)
    comp_val = str(bundle.get("competition") or "").strip()
    explicit_as_of = str(bundle.get("as_of_utc") or "").strip()
    h_team_val = (
        str(
            bundle.get("home_team")
            or (bundle.get("home_params") or {}).get("name")
            or fix_meta.get("home_team")
            or fixture_id.split("_vs_")[0].replace("fix_", "")
        ).strip()
        or "HOME"
    )
    a_team_val = (
        str(
            bundle.get("away_team")
            or (bundle.get("away_params") or {}).get("name")
            or fix_meta.get("away_team")
            or (fixture_id.split("_vs_")[1].rsplit("_", 1)[0] if "_vs_" in fixture_id else "AWAY")
        ).strip()
        or "AWAY"
    )
    season_val = str(bundle.get("season") or fix_meta.get("season") or "2025/26").strip() or "2025/26"
    init_comp_val = comp_val or str(fix_meta.get("competition") or "PENDING_VERIFICATION").strip() or "PENDING_VERIFICATION"
    dataset_kind_val = (
        str(bundle.get("dataset_kind") or ("backtest" if "backtest" in str(run_id).lower() else "real")).strip()
        or "real"
    )
    try:
        with db._connect() as f_conn:
            f_conn.execute(
                """
                INSERT OR IGNORE INTO fixtures
                (fixture_id, competition, season, home_team, away_team, kickoff_utc, venue, referee, status, created_at_utc)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'SCHEDULED', ?)
                """,
                (
                    fixture_id,
                    init_comp_val,
                    season_val,
                    h_team_val,
                    a_team_val,
                    kickoff_utc,
                    venue_val,
                    referee_val or "REFEREE_UNCONFIRMED",
                    as_of_utc,
                ),
            )
            f_conn.execute(
                """
                INSERT OR IGNORE INTO runs
                (run_id, fixture_id, as_of_utc, dataset_kind, model_version, schema_version, seed, status)
                VALUES (?, ?, ?, ?, 'pony-ultra-3.6', 'pony-3.6', ?, 'INITIALIZED')
                """,
                (run_id, fixture_id, as_of_utc, dataset_kind_val, seed),
            )
            if explicit_as_of:
                f_conn.execute(
                    "UPDATE runs SET as_of_utc = ? WHERE run_id = ?",
                    (explicit_as_of, run_id),
                )
            if kickoff_utc:
                f_conn.execute(
                    "UPDATE fixtures SET kickoff_utc = COALESCE(?, kickoff_utc) WHERE fixture_id = ?",
                    (kickoff_utc, fixture_id),
                )
            if comp_val and comp_val != "PENDING_VERIFICATION":
                f_conn.execute(
                    "UPDATE fixtures SET competition = ? WHERE fixture_id = ? AND competition IN ('PENDING_VERIFICATION', 'OFFICIALLY_VERIFIED', '')",
                    (comp_val, fixture_id),
                )
            if venue_val:
                f_conn.execute(
                    "UPDATE fixtures SET venue = ? WHERE fixture_id = ? AND (venue IS NULL OR TRIM(venue) = '' OR UPPER(venue) IN ('NONE', 'NULL', 'UNSPECIFIED', 'VENUE_UNCONFIRMED', 'UNCONFIRMED', 'NO_DISPONIBLE', 'TBD', 'UNKNOWN'))",
                    (venue_val, fixture_id),
                )
            if referee_val:
                f_conn.execute(
                    "UPDATE fixtures SET referee = ? WHERE fixture_id = ? AND (referee IS NULL OR TRIM(referee) = '' OR UPPER(referee) IN ('REFEREE_UNCONFIRMED', 'UNCONFIRMED', 'NONE', 'NULL', 'UNSPECIFIED', 'NO_DISPONIBLE', 'TBD', 'UNKNOWN'))",
                    (referee_val, fixture_id),
                )
    except Exception as meta_exc:
        log_sentry("warning", "pony.cli.fixture_meta_update_error", run_id=run_id, fixture_id=fixture_id, error=str(meta_exc))
    xi_floor = float(temporal_ctx.get("recommended_xi_uncertainty_floor", 0.05))
    add_sentry_breadcrumb(
        category="temporal_core",
        message=f"Temporal regime={temporal_ctx.get('temporal_regime')} xi_floor={xi_floor}",
        data={"run_id": run_id, "fixture_id": fixture_id},
    )

    # 1. Validate 40 canonical markets
    cat_ok, cat_errors = _cli_attr("validate_catalog_exact_40")()
    if not cat_ok:
        raise ValueError(f"Catalog validation failed: {cat_errors}")
    phase0_temporal_ms = round((time.perf_counter() - t_p0) * 1000.0, 3)

    # 2. Populate Hypergraph Nodes, Causal Edges, Sources & Observations in a single transaction + export Graphify JSON
    raw_edges_list = bundle.get("causal_edges") if bundle.get("causal_edges") is not None else (bundle.get("graph_edges") or [])
    edges_list: List[Dict[str, Any]] = []
    for raw_e in (raw_edges_list if isinstance(raw_edges_list, list) else []):
        if not isinstance(raw_e, dict):
            continue
        if ("source" not in raw_e and "source_node_id" in raw_e) or ("target" not in raw_e and "target_node_id" in raw_e):
            e_norm = dict(raw_e)
            if "source" not in e_norm and e_norm.get("source_node_id") is not None:
                e_norm["source"] = e_norm["source_node_id"]
            if "target" not in e_norm and e_norm.get("target_node_id") is not None:
                e_norm["target"] = e_norm["target_node_id"]
            edges_list.append(e_norm)
        else:
            edges_list.append(raw_e)
    sources_list = bundle.get("sources", []) or bundle.get("source_registry", []) or []
    observations_list = list(bundle.get("observations", []) or [])
    seen_obs = {
        (str(o.get("subject_id", "")), str(o.get("metric", "")))
        for o in observations_list
        if isinstance(o, dict)
    }
    canonical_obs_metrics = (
        "expected_goals",
        "expected_xg",
        "expected_xga",
        "expected_shots",
        "expected_shots_against",
        "expected_sot",
        "sot_accuracy_rate",
        "opponent_block_rate",
        "expected_corners",
        "expected_fouls",
        "expected_cards",
        "expected_tackles",
        "expected_throw_ins",
        "expected_passes",
        "possession_share",
        "xi_uncertainty",
        "sample_n",
        "coach_tenure_matches",
        "overdispersion_k",
        "league_prior_goals",
        "shrinkage_k",
        "trailing_volume_boost",
        "referee_foul_multiplier",
        "referee_discipline_multiplier",
        "rest_days",
        "matches_21d",
        "ppda",
        "field_tilt",
        "set_piece_xg_share",
        "gk_save_rate",
    )
    for subj, params_dict in (("home", bundle.get("home_params") or {}), ("away", bundle.get("away_params") or {})):
        if not isinstance(params_dict, dict):
            continue
        for m_k in canonical_obs_metrics:
            if (subj, m_k) in seen_obs:
                continue
            val = params_dict.get(m_k)
            if isinstance(val, (int, float)) and not isinstance(val, bool):
                observations_list.append(
                    {
                        "subject_id": subj,
                        "metric": m_k,
                        "value": float(val),
                        "period": "FT_90",
                        "provider": "pony_engine_params_topup",
                        "published_at_utc": as_of_utc,
                        "epistemic_tag": "INFERRED",
                    }
                )
                seen_obs.add((subj, m_k))
    ref_dict = bundle.get("referee") if isinstance(bundle.get("referee"), dict) else {}
    for rk in (
        "yellows_per_match",
        "avg_cards",
        "cards_per_match",
        "reds_per_match",
        "fouls_per_match",
        "career_yellows_per_match",
        "career_fouls_per_match",
    ):
        rval = ref_dict.get(rk)
        if ("referee", rk) not in seen_obs and isinstance(rval, (int, float)) and not isinstance(rval, bool):
            observations_list.append(
                {
                    "subject_id": "referee",
                    "metric": rk,
                    "value": float(rval),
                    "period": "FT_90",
                    "provider": "pony_engine_params_topup",
                    "published_at_utc": as_of_utc,
                    "epistemic_tag": str(ref_dict.get("epistemic_tag") or "EXTRACTED"),
                }
            )
            seen_obs.add(("referee", rk))
    vw_dict = bundle.get("venue_weather") if isinstance(bundle.get("venue_weather"), dict) else {}
    for vk in ("temp_c", "altitude_m", "humidity_pct", "wind_kmh"):
        vval = vw_dict.get(vk)
        if ("venue", vk) not in seen_obs and isinstance(vval, (int, float)) and not isinstance(vval, bool):
            observations_list.append(
                {
                    "subject_id": "venue",
                    "metric": vk,
                    "value": float(vval),
                    "period": "FT_90",
                    "provider": "pony_engine_params_topup",
                    "published_at_utc": as_of_utc,
                    "epistemic_tag": "EXTRACTED",
                }
            )
            seen_obs.add(("venue", vk))
    phase4b_graphify_ms = 0.0
    phase5a_params_ms = 0.0
    phase5b_simulate_ms = 0.0
    phase5c_inventory_ms = 0.0
    phase6a_selector_ms = 0.0

    with start_sentry_agent_span(
        agent_name="dir-orchestrator",
        conversation_id=run_id,
        description=f"PONY-ULTRA FT_90 pipeline for {fixture_id}",
    ):
        t_p4b = time.perf_counter()
        with start_sentry_span("pony.phase4.hypergraph", "Load Hypergraph, Sheaf & Graphify"):
            with start_sentry_tool_span(
                "load_graph_and_graphify",
                agent_name="tac-22-graph",
                conversation_id=run_id,
                description="Load causal bundle, Graphify export & Sheaf contradictions",
            ):
                graph_load_stats = db.load_graph_bundle(
                    fixture_id=fixture_id,
                    run_id=run_id,
                    nodes=nodes_list,
                    edges=edges_list,
                    sources=sources_list,
                    observations=observations_list,
                    as_of_utc=as_of_utc,
                )
                with db._connect() as p4b_conn:
                    sanitized_nodes, sanitized_edges = db.get_run_graph_for_params(fixture_id, run_id, conn=p4b_conn)
                    god_nodes = db.compute_god_nodes(fixture_id, top_k=5, run_id=run_id, conn=p4b_conn)
                    contradictions = db.detect_sheaf_contradictions(fixture_id, run_id, conn=p4b_conn)
                    contradictions_map = {c["target_node_id"]: c for c in contradictions}
                    graph_support_map = db.compute_market_graph_support(fixture_id, run_id, conn=p4b_conn)

                    # Export native Graphify-Labs/graphify graph.json in a single SQLite pass to run_dir and latest_match_graph.json
                    extra_graph_paths = [BASE_DIR / "runs" / "latest_match_graph.json"]
                    if bool(getattr(args, "update_workspace_graph", False)):
                        extra_graph_paths.append(BASE_DIR / "graphify-out" / "graph.json")
                    graphify_stats = db.export_graphify_json(
                        fixture_id,
                        run_id,
                        run_dir / "graphify-out" / "graph.json",
                        extra_out_paths=extra_graph_paths,
                        conn=p4b_conn,
                    )
        phase4b_graphify_ms = round((time.perf_counter() - t_p4b) * 1000.0, 3)

        # 3. Build TeamParams, apply Temporal-Core XI floor + Causal Graph & Instinct physical modulations
        t_p5a = time.perf_counter()
        bundle_aliases = bundle.get("player_aliases") if isinstance(bundle.get("player_aliases"), dict) else None
        raw_sp_info = bundle.get("set_piece_gate") or bundle.get("set_piece_audit")
        normalized_sp_info = _normalize_set_piece_audit(raw_sp_info, player_aliases=bundle_aliases)
        with start_sentry_span("pony.phase5a.params", "Graph -> TeamParams Modulation"):
            hp_cfg = dict(bundle["home_params"])
            ap_cfg = dict(bundle["away_params"])
            for root_ck, side_cfg in (("home_coach", hp_cfg), ("away_coach", ap_cfg)):
                if isinstance(side_cfg.get("coach"), dict):
                    c_dict = side_cfg["coach"]
                    side_cfg["coach"] = str(c_dict.get("name") or c_dict.get("coach") or "").strip()
                    if side_cfg.get("coach_tenure_matches") is None and c_dict.get("tenure_matches") is not None:
                        side_cfg["coach_tenure_matches"] = c_dict.get("tenure_matches")
                if "coach_name" in side_cfg:
                    cn_val = side_cfg.pop("coach_name")
                    if not str(side_cfg.get("coach") or "").strip() and cn_val:
                        side_cfg["coach"] = str(cn_val).strip()
                r_coach = bundle.get(root_ck)
                if not str(side_cfg.get("coach") or "").strip() and r_coach:
                    if isinstance(r_coach, dict):
                        c_str = str(r_coach.get("name") or r_coach.get("coach") or "").strip()
                        if c_str:
                            side_cfg["coach"] = c_str
                        if side_cfg.get("coach_tenure_matches") is None and r_coach.get("tenure_matches") is not None:
                            side_cfg["coach_tenure_matches"] = r_coach.get("tenure_matches")
                    elif isinstance(r_coach, str) and r_coach.strip():
                        side_cfg["coach"] = r_coach.strip()
            home_params, h_unknown = team_params_from_config(hp_cfg)
            away_params, a_unknown = team_params_from_config(ap_cfg)
            home_params.xi_uncertainty = max(home_params.xi_uncertainty, xi_floor)
            away_params.xi_uncertainty = max(away_params.xi_uncertainty, xi_floor)

            active_instincts = db.get_active_instincts()
            params_nodes = _augment_nodes_with_bundle_context(
                sanitized_nodes if sanitized_nodes else nodes_list,
                bundle,
            )
            graph_param_modulations = apply_causal_graph_to_params(
                home=home_params,
                away=away_params,
                nodes=params_nodes,
                edges=sanitized_edges if sanitized_edges else edges_list,
                active_instincts=active_instincts,
                set_piece_info=normalized_sp_info,
            )
        phase5a_params_ms = round((time.perf_counter() - t_p5a) * 1000.0, 3)

        t_p5b = time.perf_counter()
        with start_sentry_span("pony.phase5b.simulate", f"Simulate {n_sims} FT_90"):
            with start_sentry_tool_span(
                "simulate_fixture_ft90",
                agent_name="quant-mod",
                conversation_id=run_id,
                description=f"Monte Carlo 2-Phase FT_90 simulation ({n_sims} sims)",
            ):
                sim_bundle = simulate_fixture_ft90(home_params, away_params, n_sims=n_sims, seed=seed, dixon_coles_rho=dc_rho)
                if not sim_bundle["invariants_ok"]:
                    raise RuntimeError(f"Simulation invariants violated: {sim_bundle['invariant_errors']}")
        phase5b_simulate_ms = round((time.perf_counter() - t_p5b) * 1000.0, 3)

        # 4. Build 40-Market Inventory & Evaluate 100% of Active Offers with Benchmark Generation (Feature 4)
        t_p5c = time.perf_counter()
        offers: List[Dict[str, Any]] = list(bundle.get("offers", []))

        # Discover categories lacking non-colliding commercial offers to generate canonical benchmark lines
        catalog_by_id = _cli_attr("CATALOG_BY_ID")
        catalog_by_key = _cli_attr("CATALOG_BY_KEY")
        canonical_40_markets = _cli_attr("CANONICAL_40_MARKETS")
        offered_non_colliding_cats = set()
        explicit_placeholder_unoffered_cats: Dict[str, bool] = {}
        seen_offer_sigs = set()
        for o in offers:
            cid_raw = str(o.get("category_id", "")).strip()
            cid = catalog_by_key[cid_raw.lower()].category_id if cid_raw.lower() in catalog_by_key else cid_raw.zfill(2)
            st = str(o.get("offer_status", "AVAILABLE")).strip().upper()
            if cid in catalog_by_id:
                if st in ("NOT_OFFERED_VERIFIED", "NOT_OFFERED", "UNAVAILABLE"):
                    explicit_placeholder_unoffered_cats.setdefault(cid, True)
                else:
                    explicit_placeholder_unoffered_cats[cid] = False
                    spec_o = catalog_by_id[cid]
                    parent_o = spec_o.parent_category_id or cid
                    norm_l = round(float(o["line"]), 3) if o.get("line") is not None else None
                    norm_p = str(o.get("player_name") or "").strip().lower()
                    sig_o = (
                        parent_o,
                        str(o.get("target", "")).strip().lower(),
                        str(o.get("direction", "")).strip().lower(),
                        norm_l,
                        norm_p,
                    )
                    if sig_o not in seen_offer_sigs:
                        seen_offer_sigs.add(sig_o)
                        offered_non_colliding_cats.add(cid)

        not_offered_cats = (
            bundle.get("not_offered_verified_categories")
            or bundle.get("verified_not_offered_categories")
            or bundle.get("not_offered_categories")
            or []
        )
        not_offered_set: set[str] = {
            cid for cid, all_unoff in explicit_placeholder_unoffered_cats.items() if all_unoff
        }
        for raw_c in (not_offered_cats if isinstance(not_offered_cats, (list, tuple, set)) else [not_offered_cats]):
            c_val = str(raw_c.get("category_id") or raw_c.get("key") or "").strip() if isinstance(raw_c, dict) else str(raw_c).strip()
            if not c_val:
                continue
            if c_val.lower() in catalog_by_key:
                not_offered_set.add(catalog_by_key[c_val.lower()].category_id)
            else:
                cid_norm = c_val.zfill(2)
                if cid_norm in catalog_by_id:
                    not_offered_set.add(cid_norm)

        missing_cat_ids = [
            m.category_id
            for m in canonical_40_markets
            if m.category_id not in offered_non_colliding_cats and m.category_id not in not_offered_set
        ]
        benchmark_offers = _cli_attr("generate_canonical_benchmark_offers")(
            sim_bundle["records"],
            missing_cat_ids,
            existing_offers=offers,
        )

        all_offers = offers + benchmark_offers
        inventory_offers = [
            o
            for o in all_offers
            if not (o.get("is_synthetic_benchmark") and str(o.get("category_id", "")).zfill(2) in not_offered_set)
        ]
        inventory_40 = _cli_attr("build_default_40_inventory_status")(
            inventory_offers,
            verified_not_offered_categories=sorted(not_offered_set),
        )

        active_offers = [
            o
            for o in all_offers
            if str(o.get("offer_status", "AVAILABLE")).strip().upper() not in ("NOT_OFFERED_VERIFIED", "NOT_OFFERED", "UNAVAILABLE")
            and not o.get("is_not_offered_benchmark")
        ]
        phase5c_inventory_ms = round((time.perf_counter() - t_p5c) * 1000.0, 3)

        t_p6a = time.perf_counter()
        with start_sentry_span("pony.phase5c.selector", "Evaluate 40 Markets & K2 Selector"):
            with start_sentry_tool_span(
                "selector_k2_top3",
                agent_name="red-judge-grill",
                conversation_id=run_id,
                description="Pareto 4D + Bradley-Terry MLE + Sheaf + Phi/Lift Top 3",
            ):
                evaluated_sim_map: Dict[str, Dict[str, Any]] = {}
                bundle_aliases = bundle.get("player_aliases") if isinstance(bundle.get("player_aliases"), dict) else None
                for offer in active_offers:
                    sim_eval = evaluate_offer_on_simulations(
                        offer,
                        sim_bundle,
                        home_params,
                        away_params,
                        player_aliases=bundle_aliases,
                    )
                    evaluated_sim_map[offer["selection_key"]] = sim_eval

                # 5. Universal Eligibility (K1) wired with Graph Support + Pareto Frontier & Bradley-Terry Selector (K2-K7)
                eligible, rejected = evaluate_universal_eligibility(
                    offers=active_offers,
                    evaluated_sim_map=evaluated_sim_map,
                    contradictions_by_node=contradictions_map,
                    graph_support_by_node=graph_support_map,
                )
                p_props = bundle.get("max_player_props")
                c_props = bundle.get("min_collective_props")
                max_p = int(p_props) if p_props is not None else 1
                min_c = int(c_props) if c_props is not None else 2

                selection_result = generate_comparisons_and_select_top3(
                    eligible_candidates=eligible,
                    min_robustness_threshold=float(bundle.get("min_robustness_threshold", 0.52)),
                    max_correlation_lift=float(bundle.get("max_correlation_lift", 1.35)),
                    max_player_props=max_p,
                    min_collective_props=min_c,
                )
        phase6a_selector_ms = round((time.perf_counter() - t_p6a) * 1000.0, 3)

    # 6. Write Auditable Stage Outputs & Immutable SHA256 Receipt
    t_pers = time.perf_counter()
    selected_rank_by_key = {
        str(p.get("selection_key")): p.get("pick_rank")
        for p in selection_result.get("selected_picks", [])
        if p.get("selection_key") is not None
    }
    eligible_rows = []
    for e in eligible:
        row = {k: v for k, v in e.items() if k not in ("hit_vector", "hit_mask", "half_win_mask")}
        s_key = str(e.get("selection_key", ""))
        rank_val = selected_rank_by_key.get(s_key, e.get("pick_rank"))
        row["pick_rank"] = rank_val if rank_val in (1, 2, 3) else None
        eligible_rows.append(row)

    (run_dir / "1_market_inventory_40.json").write_text(
        json.dumps(inventory_40, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    (run_dir / "4_hypergraph_audit.json").write_text(
        json.dumps(
            {
                "god_nodes": god_nodes,
                "sheaf_contradictions": contradictions,
                "market_graph_support": graph_support_map,
                "graph_param_modulations": graph_param_modulations,
                "graphify_export": graphify_stats,
                "graph_load_stats": graph_load_stats,
            },
            indent=2,
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    (run_dir / "5_candidates_evaluated.json").write_text(
        json.dumps(
            {
                "eligible_count": len(eligible),
                "rejected_count": len(rejected),
                "rejected": rejected,
                "eligible": eligible_rows,
            },
            indent=2,
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    (run_dir / f"comparisons_{run_id}.json").write_text(
        json.dumps(selection_result["comparisons"], indent=2, ensure_ascii=False), encoding="utf-8"
    )

    from scripts.hook_gate import compute_reasoning_completeness_audit

    real_orphan_cnt = sum(
        1
        for e in eligible
        if e.get("graph_orphan", False)
        and not e.get("is_synthetic_benchmark", False)
        and not e.get("is_not_offered_benchmark", False)
    )
    reasoning_audit = compute_reasoning_completeness_audit(
        bundle,
        orphan_offers_count=real_orphan_cnt,
    )

    eff_comp = comp_val or str(fix_meta.get("competition") or "PENDING_VERIFICATION")
    master_output = {
        "schema_version": "pony-3.6",
        "run_id": run_id,
        "fixture_id": fixture_id,
        "competition": eff_comp,
        "venue": venue_val,
        "referee": referee_val,
        "n_sims": n_sims,
        "temporal_core": temporal_ctx,
        "set_piece_audit": normalized_sp_info or {},
        "not_offered_verified_categories": sorted(not_offered_set),
        "reasoning_audit": reasoning_audit,
        "graph_param_modulations": graph_param_modulations,
        "shrunk_lambda_home": sim_bundle["shrunk_lambda_home"],
        "shrunk_lambda_away": sim_bundle["shrunk_lambda_away"],
        "effective_shots_home": sim_bundle.get("effective_shots_home"),
        "effective_shots_away": sim_bundle.get("effective_shots_away"),
        "dixon_coles_rho": sim_bundle["dixon_coles_rho"],
        "invariants_ok": sim_bundle["invariants_ok"],
        "script_distribution": sim_bundle.get("script_distribution", {}),
        "ignored_team_param_keys": {"home": h_unknown, "away": a_unknown},
        "god_nodes": god_nodes,
        "sheaf_contradictions": contradictions,
        "graphify_export": graphify_stats,
        "selection_status": selection_result["status"],
        "pareto_frontier_top8": selection_result["pareto_frontier_top8"],
        "selected_picks": selection_result["selected_picks"],
        "dependency_matrix": selection_result["dependency_matrix"],
        "portfolio_metrics": selection_result.get("portfolio_metrics", {}),
        "coverage_certificate": selection_result["coverage_certificate"],
        "eligible_candidates_summary": {
            "market_divergence_warns_count": sum(1 for e in eligible if e.get("market_line_divergence_warn")),
            "benchmark_offers_count": sum(
                1
                for b in benchmark_offers
                if not b.get("is_not_offered_benchmark")
                and str(b.get("offer_status", "")).upper() != "NOT_OFFERED_VERIFIED"
            ),
            "benchmark_categories_count": len(
                {
                    str(b.get("category_id", "")).zfill(2)
                    for b in benchmark_offers
                    if b.get("category_id")
                    and not b.get("is_not_offered_benchmark")
                    and str(b.get("offer_status", "")).upper() != "NOT_OFFERED_VERIFIED"
                }
            ),
            "not_offered_benchmark_offers_count": sum(
                1
                for b in benchmark_offers
                if b.get("is_not_offered_benchmark")
                or str(b.get("offer_status", "")).upper() == "NOT_OFFERED_VERIFIED"
            ),
            "not_offered_verified_categories_count": len(not_offered_set),
        },
    }

    master_bytes = json.dumps(master_output, sort_keys=True, ensure_ascii=False).encode("utf-8")
    receipt_sha256 = hashlib.sha256(master_bytes).hexdigest()
    master_output["receipt_sha256"] = receipt_sha256

    # Persist predictions, comparisons and decisions in SQLite BEFORE remote Langfuse sync
    db.persist_run_outputs(
        run_id=run_id,
        evaluated=eligible,
        comparisons=selection_result["comparisons"],
        selected=selection_result["selected_picks"],
        coverage_certificate=selection_result["coverage_certificate"],
        dependency_matrix=selection_result["dependency_matrix"],
        receipt_sha256=receipt_sha256,
    )
    sqlite_persist_ms = round((time.perf_counter() - t_pers) * 1000.0, 3)
    master_output["hypergraph_load_summary"] = graph_load_stats
    master_output["pipeline_timings_ms"] = {
        "phase0_temporal_ms": phase0_temporal_ms,
        "phase4b_graphify_ms": phase4b_graphify_ms,
        "phase5a_params_ms": phase5a_params_ms,
        "phase5b_simulate_ms": phase5b_simulate_ms,
        "phase5c_inventory_ms": phase5c_inventory_ms,
        "phase6a_selector_ms": phase6a_selector_ms,
        "sqlite_persist_ms": sqlite_persist_ms,
        "total_cpu_ms": round((time.perf_counter() - t_pipeline_start) * 1000.0, 3),
    }

    # Sync run trace + spans + pick spans + 21 scores to Langfuse Pro Cloud (unless --no-langfuse)
    if not getattr(args, "no_langfuse", False):
        from pony_engine.langfuse_bridge import sync_run_to_langfuse

        t_lf = time.perf_counter()
        with start_sentry_span("pony.phase6.langfuse", "Sync Run to Langfuse v4"):
            try:
                lf_res = sync_run_to_langfuse(master_output, bundle=bundle, version_tag=__version__)
                lf_ms = round((time.perf_counter() - t_lf) * 1000.0, 3)
                master_output["pipeline_timings_ms"]["langfuse_sync_ms"] = lf_ms
                lf_tel: Dict[str, Any] = {
                    "synced": lf_res.get("synced", False),
                    "trace_id": lf_res.get("trace_id"),
                    "session_id": lf_res.get("session_id"),
                    "events_sent": lf_res.get("events_sent", 0),
                    "payload_bytes": lf_res.get("payload_bytes", 0),
                    "queued_in_outbox": bool(lf_res.get("queued_in_outbox", False)),
                    "sync_ms": lf_ms,
                }
                if lf_res.get("status") is not None:
                    lf_tel["status"] = lf_res.get("status")
                if lf_res.get("error"):
                    lf_tel["error"] = lf_res.get("error")
                master_output["langfuse_telemetry"] = lf_tel
            except Exception as exc:
                master_output["langfuse_telemetry"] = {
                    "synced": False,
                    "queued_in_outbox": False,
                    "error": str(exc),
                }

    try:
        cert = selection_result.get("coverage_certificate", {})
        p_met = selection_result.get("portfolio_metrics", {})
        record_sentry_metric("gauge", "pony.pipeline.eligibles", len(eligible), unit="none", attributes={"fixture_id": fixture_id})
        record_sentry_metric("gauge", "pony.pipeline.rejected", len(rejected), unit="none", attributes={"fixture_id": fixture_id})
        record_sentry_metric("gauge", "pony.pipeline.bt_cr", float(cert.get("bradley_terry_consistency_ratio", 0.0)), unit="ratio", attributes={"fixture_id": fixture_id})
        record_sentry_metric("gauge", "pony.pipeline.pareto_opt", float(cert.get("pareto_optimal_count", 0)), unit="none", attributes={"fixture_id": fixture_id})
        record_sentry_metric("gauge", "pony.pipeline.top3_joint_prob", float(p_met.get("top3_joint_hit_prob", 0.0)), unit="ratio", attributes={"fixture_id": fixture_id})
        record_sentry_metric("gauge", "pony.pipeline.reasoning_coeff", float(reasoning_audit.get("reasoning_coefficient", 0.0)), unit="ratio", attributes={"fixture_id": fixture_id})
        log_sentry(
            "info",
            "pony.run.complete",
            run_id=run_id,
            fixture_id=fixture_id,
            selection_status=selection_result.get("status"),
            eligibles=len(eligible),
            bt_cr=cert.get("bradley_terry_consistency_ratio"),
            coverage_verified=cert.get("coverage_verified"),
        )
        if selection_result.get("status") != "COMPLETE_TOP_3" or not cert.get("coverage_verified", True):
            capture_sentry_message(
                f"Run {run_id} ended with status={selection_result.get('status')} coverage_verified={cert.get('coverage_verified')}",
                level="warning",
                component="cli",
                tags={"run_id": run_id, "fixture_id": fixture_id},
            )
    except Exception:
        pass

    (run_dir / "7_master_receipt.json").write_text(
        json.dumps(master_output, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    rtk_digest = format_rtk_compact_digest(master_output)
    (run_dir / "7_rtk_compact_digest.txt").write_text(rtk_digest, encoding="utf-8")

    if bool(getattr(args, "full_json", False)):
        print(json.dumps(master_output, indent=2, ensure_ascii=False))
    else:
        print(rtk_digest)


def cmd_post_mortem(args: argparse.Namespace) -> None:
    _ensure_site_packages_paths()
    prewarm_sentry_transport_async()
    from pony_engine.instinct_dream import record_post_mortem_and_dream
    from pony_engine.langfuse_bridge import ingest_post_mortem_scores, prewarm_langfuse_async

    prewarm_langfuse_async()
    db = _cli_attr("PonyHypergraphDB")()
    payload = json.loads(Path(args.file).read_text(encoding="utf-8"))
    pm_run_id = str(payload.get("run_id") or "")
    with start_sentry_agent_span(
        agent_name="knowledge-dream",
        conversation_id=pm_run_id,
        description=f"Post-mortem calibration for {payload.get('fixture_id')}",
    ):
        res = record_post_mortem_and_dream(
            db=db,
            fixture_id=payload["fixture_id"],
            run_id=payload["run_id"],
            actual_metrics=payload.get("actual_metrics", {}),
            evaluated_outcomes=payload.get("evaluated_outcomes", []),
            new_lessons=payload.get("new_lessons", []),
        )
        lf_pm = ingest_post_mortem_scores(
            run_id=payload["run_id"],
            fixture_id=payload["fixture_id"],
            calibration_res=res,
            evaluated_outcomes=payload.get("evaluated_outcomes", []),
        )
        res["langfuse_post_mortem"] = lf_pm
    print(json.dumps(res, indent=2, ensure_ascii=False))


def cmd_langfuse_sync(args: argparse.Namespace) -> None:
    _ensure_site_packages_paths()
    from pony_engine.langfuse_bridge import (
        sync_prompts_to_langfuse,
        sync_run_to_langfuse,
        sync_skills_to_langfuse,
    )

    if getattr(args, "prompts", False) or getattr(args, "skills", False):
        p_res = sync_prompts_to_langfuse(force=True)
        s_res = sync_skills_to_langfuse(force=True)
        print(json.dumps({"prompts": p_res, "skills": s_res}, indent=2, ensure_ascii=False))
        return
    run_id = getattr(args, "run_id", None)
    if run_id:
        r_dir = BASE_DIR / "runs" / run_id
        master = json.loads((r_dir / "7_master_receipt.json").read_text(encoding="utf-8"))
        bundle = json.loads((r_dir / "input_bundle.json").read_text(encoding="utf-8")) if (r_dir / "input_bundle.json").exists() else None
        res = sync_run_to_langfuse(master, bundle=bundle)
        print(json.dumps(res, indent=2, ensure_ascii=False))
    else:
        results = []
        for r_dir in sorted((BASE_DIR / "runs").iterdir()):
            if r_dir.is_dir() and not r_dir.name.startswith("test_") and (r_dir / "7_master_receipt.json").exists():
                master = json.loads((r_dir / "7_master_receipt.json").read_text(encoding="utf-8"))
                bundle = json.loads((r_dir / "input_bundle.json").read_text(encoding="utf-8")) if (r_dir / "input_bundle.json").exists() else None
                res = sync_run_to_langfuse(master, bundle=bundle)
                results.append({"run_id": master["run_id"], "synced": res.get("synced"), "trace_id": res.get("trace_id")})
        print(json.dumps({"synced_runs": len(results), "runs": results}, indent=2, ensure_ascii=False))


def cmd_validate_bundle(args: argparse.Namespace) -> None:
    from scripts.pony_mcp_server import validate_bundle_dict

    p = Path(args.file)
    bundle = json.loads(p.read_text(encoding="utf-8"))
    res = validate_bundle_dict(bundle)
    print(json.dumps(res, indent=2, ensure_ascii=False))


def cmd_query_graph(args: argparse.Namespace) -> None:
    db = _open_hypergraph_db_ro()
    out: Dict[str, Any] = {
        "active_instincts": db.get_active_instincts(),
        "recent_runs": db.list_runs(limit=5),
    }
    if args.fixture_id:
        out["god_nodes"] = db.compute_god_nodes(args.fixture_id, top_k=args.top_k, run_id=args.run_id)
    if args.fixture_id and args.run_id:
        out["sheaf_contradictions"] = db.detect_sheaf_contradictions(args.fixture_id, args.run_id)
        out["market_graph_support"] = db.compute_market_graph_support(args.fixture_id, args.run_id)
    if args.fixture_id and args.node_id:
        out["node_explanation"] = db.explain_node(args.fixture_id, args.node_id, run_id=args.run_id)
    print(json.dumps(out, indent=2, ensure_ascii=False))


def cmd_langfuse_experiment(args: argparse.Namespace) -> None:
    _ensure_site_packages_paths()
    from pony_engine.langfuse_bridge import run_langfuse_dataset_experiment

    res = run_langfuse_dataset_experiment(
        dataset_name=getattr(args, "dataset", "pony-ultra-golden-fixtures"),
        experiment_name=getattr(args, "name", f"v{__version__}-otel-v4-verified"),
    )
    print(json.dumps(res, indent=2, ensure_ascii=False))


def cmd_langfuse_metrics(args: argparse.Namespace) -> None:
    _ensure_site_packages_paths()
    from pony_engine.langfuse_bridge import query_langfuse_metrics

    res = query_langfuse_metrics(limit=int(getattr(args, "limit", 15)))
    print(json.dumps(res, indent=2, ensure_ascii=False))


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description="PONY-ULTRA 3.6 Deterministic Engine CLI")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_init = sub.add_parser("init-run", help="Initialize fixture & run in SQLite Hypergraph")
    p_init.add_argument("--home", required=True)
    p_init.add_argument("--away", required=True)
    p_init.add_argument("--competition", default="PENDING_VERIFICATION")
    p_init.add_argument("--season", default="2026/27")
    p_init.add_argument("--kickoff", default=None)
    p_init.add_argument("--as-of", default=None)
    p_init.add_argument("--seed", type=int, default=42)
    p_init.set_defaults(func=cmd_init_run)

    p_tc = sub.add_parser("temporal-check", help="Compute Temporal-Core regime and recommended XI uncertainty floor")
    p_tc.add_argument("--kickoff", "--kickoff-utc", dest="kickoff", default=None)
    p_tc.add_argument("--as-of", "--as-of-utc", dest="as_of", default=None)
    p_tc.set_defaults(func=cmd_temporal_check)

    p_run = sub.add_parser("run-pipeline", help="Run full FT_90 simulation, Hypergraph, K2 selector & Langfuse Trace")
    p_run.add_argument("--run-id", required=True)
    p_run.add_argument("--input-bundle", default=None)
    p_run.add_argument("--full-json", action="store_true", help="Print full JSON instead of RTK compact digest")
    p_run.add_argument("--no-langfuse", action="store_true", help="Skip Langfuse Cloud ingestion")
    p_run.add_argument("--update-workspace-graph", action="store_true", help="Also overwrite workspace graphify-out/graph.json")
    p_run.set_defaults(func=cmd_run_pipeline)

    p_pm = sub.add_parser("post-mortem", help="Run Knowledge-Dream calibration, instinct update & Langfuse empirical scores")
    p_pm.add_argument("--file", required=True)
    p_pm.set_defaults(func=cmd_post_mortem)

    p_bf = sub.add_parser(
        "backfill-metadata",
        help="Idempotently backfill source_registry, fixtures metadata & foundational instinct rule_text",
    )
    p_bf.add_argument("--runs-dir", default=None, help="Optional override path to runs directory")
    p_bf.set_defaults(func=cmd_backfill_metadata)

    p_lfs = sub.add_parser("langfuse-sync", help="Sync runs, prompts, or skills to Langfuse Pro Cloud")
    p_lfs.add_argument("--run-id", default=None)
    p_lfs.add_argument("--prompts", action="store_true")
    p_lfs.add_argument("--skills", action="store_true")
    p_lfs.set_defaults(func=cmd_langfuse_sync)

    p_lfe = sub.add_parser("langfuse-experiment", help="Run Dataset & Experiment benchmark on Langfuse Pro Cloud")
    p_lfe.add_argument("--dataset", default="pony-ultra-golden-fixtures")
    p_lfe.add_argument("--name", default=f"v{__version__}-otel-v4-verified")
    p_lfe.set_defaults(func=cmd_langfuse_experiment)

    p_lfm = sub.add_parser("langfuse-metrics", help="Query traces, scores, skills, and datasets from Langfuse Pro Cloud")
    p_lfm.add_argument("--limit", type=int, default=15)
    p_lfm.set_defaults(func=cmd_langfuse_metrics)

    p_vb = sub.add_parser("validate-bundle", help="Validate an input_bundle.json against PONY-ULTRA 3.6 invariants")
    p_vb.add_argument("--file", required=True)
    p_vb.set_defaults(func=cmd_validate_bundle)

    p_qg = sub.add_parser("query-graph", help="Query SQLite Hypergraph God Nodes, Sheaf contradictions & support")
    p_qg.add_argument("--fixture-id", default=None)
    p_qg.add_argument("--run-id", default=None)
    p_qg.add_argument("--node-id", default=None)
    p_qg.add_argument("--top-k", type=int, default=5)
    p_qg.set_defaults(func=cmd_query_graph)

    args = parser.parse_args()
    is_fast_diag = str(getattr(args, "cmd", "")) in (
        "init-run",
        "temporal-check",
        "validate-bundle",
        "query-graph",
        "langfuse-metrics",
        "backfill-metadata",
    )
    sentry_patched = (
        getattr(init_sentry, "__module__", "") != "pony_engine.sentry_telemetry"
        or getattr(flush_sentry, "__module__", "") != "pony_engine.sentry_telemetry"
    )
    force_cli_sentry = os.environ.get("PONY_CLI_ALWAYS_SENTRY", "0").strip() == "1"
    use_sentry = (not is_fast_diag) or sentry_patched or force_cli_sentry
    if not use_sentry:
        args.func(args)
        return

    init_sentry(component="cli")
    try:
        with start_sentry_transaction(op="cli.command", name=f"pony.{args.cmd}"):
            args.func(args)
    except Exception as exc:
        capture_sentry_exception(exc, component="cli", tags={"cli.cmd": str(args.cmd)})
        raise
    finally:
        flush_sentry(timeout=0.5)


if __name__ == "__main__":
    main()
