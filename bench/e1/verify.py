"""Post-measurement verification (never inside the timed loop).

* every update matched exactly one document;
* every sampled read returned the right document: stable content (everything except
  status/counter) equals the generator, status/counter inside their M1 domains, exact
  logical JSON size, and no engine key in the payload (neither engine returns its lookup key:
  PostgreSQL selects only the doc column, MongoDB projects out _id). Identity is checked by
  content: the stable fields of every generated document are seeded per id;
* the final stored state equals the state obtained by replaying the schedule(s) on the
  generator documents with the M1 update semantics (status and counter of every touched
  document), plus unchanged stable content for all documents. Both engines must end in
  the same logical state; the final logical checksum is recorded for comparison.
"""
from __future__ import annotations

import hashlib

from bench.db.equivalence import canonical_json, compare_content, without_update_fields
from bench.generator import dumps, field_path, get_path, make_doc
from bench.generator.domains import next_counter
from bench.generator.updates import update_fields_valid

MAX_LISTED = 20


def check_updates(result) -> dict:
    bad = [i for i in range(result.n_completed) if result.is_update[i] and result.matched[i] != 1]
    n_upd = sum(1 for i in range(result.n_completed) if result.is_update[i])
    return {"updates": n_upd, "not_exactly_one_match": len(bad), "first": bad[:MAX_LISTED], "passed": not bad}


def _body(engine: str, doc, doc_id: int):
    """The timed read must return exactly the generated body for both engines."""
    if doc is None:
        return None, "no document returned"
    if "_id" in doc:
        return None, f"read payload contains _id ({engine}); the timed read must return the body only"
    return doc, None


def check_sampled_reads(result, ops, cfg, engine: str) -> dict:
    problems = []
    for i, doc in result.sampled_reads:
        doc_id = ops[i].doc_id
        body, err = _body(engine, doc, doc_id)
        if err:
            problems.append({"op": i, "id": doc_id, "problem": err})
            continue
        expected = make_doc(doc_id, cfg)
        if canonical_json(without_update_fields(body, cfg.depth)) != canonical_json(without_update_fields(expected, cfg.depth)):
            problems.append({"op": i, "id": doc_id, "problem": "stable content differs from generator"})
        elif not update_fields_valid(body, cfg):
            problems.append({"op": i, "id": doc_id, "problem": "status/counter outside M1 domain"})
        elif len(dumps(body).encode()) != cfg.target_bytes:
            problems.append({"op": i, "id": doc_id, "problem": "logical JSON size changed"})
    return {"sampled": len(result.sampled_reads), "problems": len(problems), "first": problems[:MAX_LISTED],
            "passed": not problems}


def replay(cfg, op_lists, state: dict | None = None) -> dict:
    """Expected (status, counter) per touched document after applying the op lists in order."""
    state = {} if state is None else state
    ps, pc = field_path(cfg.depth, "status"), field_path(cfg.depth, "counter")
    for ops in op_lists:
        for op in ops:
            if op.kind != "update":
                continue
            if op.doc_id not in state:
                d = make_doc(op.doc_id, cfg)
                state[op.doc_id] = [get_path(d, ps), get_path(d, pc)]
            s = state[op.doc_id]
            if op.update_op == "set_status":
                s[0] = op.value
            elif op.update_op == "set_counter":
                s[1] = op.value
            else:
                s[1] = next_counter(s[1])
    return state


def state_digest(state: dict) -> str:
    """SHA-256 of an expected (status, counter) state, independent of insertion order."""
    h = hashlib.sha256()
    for doc_id in sorted(state):
        status, counter = state[doc_id]
        h.update(f"{doc_id}\t{status}\t{counter}\n".encode())
    return h.hexdigest()


def restore_plan(cfg, warm_state: dict) -> list[tuple[int, str, object]]:
    """Minimal set of (id, op, original value) updates returning touched documents to the generator state."""
    ps, pc = field_path(cfg.depth, "status"), field_path(cfg.depth, "counter")
    plan = []
    for doc_id in sorted(warm_state):
        d = make_doc(doc_id, cfg)
        status, counter = warm_state[doc_id]
        if status != get_path(d, ps):
            plan.append((doc_id, "set_status", get_path(d, ps)))
        if counter != get_path(d, pc):
            plan.append((doc_id, "set_counter", get_path(d, pc)))
    return plan


def check_final_state(store, cfg, state: dict, batch_size: int = 1000) -> dict:
    """Stable content via M2 compare_content(allow_updated) + exact status/counter for every document."""
    stable = compare_content(store, cfg, batch_size=batch_size, allow_updated=True)
    ps, pc = field_path(cfg.depth, "status"), field_path(cfg.depth, "counter")
    h = hashlib.sha256()
    wrong = []
    n = 0
    for doc_id, body in store.iter_documents(batch_size=batch_size):
        n += 1
        if doc_id in state:
            exp = tuple(state[doc_id])
        else:
            d = make_doc(doc_id, cfg)
            exp = (get_path(d, ps), get_path(d, pc))
        if (get_path(body, ps), get_path(body, pc)) != exp:
            wrong.append(doc_id)
        h.update(f"{doc_id}\t{canonical_json(body)}\n".encode())
    return {"stable_content": {k: stable[k] for k in ("compared", "content_mismatches", "missing_ids",
                                                       "unexpected_ids", "update_domain_failures",
                                                       "logical_json_size_failures", "passed")},
            "documents": n, "touched_documents": len(state),
            "update_field_mismatches": {"count": len(wrong), "first": wrong[:MAX_LISTED]},
            "final_logical_checksum": h.hexdigest(),
            "passed": stable["passed"] and not wrong and n == cfg.count}
