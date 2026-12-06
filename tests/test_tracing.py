import pytest

from sudoku.board import InvalidBoardError
from sudoku.solvers import CONFIGS, SOLVERS
from sudoku.solvers.tracing import (
    ASSIGN,
    BACKTRACK,
    DOMAINS,
    FAIL,
    GRID,
    TraceRunner,
    trace_solve,
)
from sudoku.validation import is_valid_solution

CLASSIC = "530070000600195000098000060800060003400803001700020006060000280000419005000080079"
GRID1 = "003020600900305001001806400008102900700000008006708200002609500800203009005010300"
TOP95_001 = "4.....8.5.3..........7......2.....6.....8.4......1.......6.3.7.5..2.....1.4......"
SOLVED = "534678912672195348198342567859761423426853791713924856961537284287419635345286179"
NO_SOLUTION = "12345678." + "........9" + "." * 63
FAST_ON_TOP95 = ("forward-checking-mrv", "forward-checking-mrv-lcv", "ac3-mrv", "ac3-mrv-lcv")


def replay(trace):
    values = [0] * 81
    domains = [set(cells) for cells in trace.initial]
    stack = []
    for event in trace.events:
        if event["type"] == ASSIGN:
            values[event["cell"]] = event["value"]
            removed = [tuple(pair) for pair in event.get("removed", [])]
            for cell, value in removed:
                domains[cell].discard(value)
            stack.append(removed)
        elif event["type"] == BACKTRACK:
            values[event["cell"]] = 0
            for cell, value in stack.pop():
                domains[cell].add(value)
    return values, domains


@pytest.mark.parametrize("name", [config.name for config in CONFIGS])
@pytest.mark.parametrize("grid", [CLASSIC, GRID1])
def test_trace_matches_the_measured_solver(name, grid):
    expected = SOLVERS[name](grid)
    trace = trace_solve(grid, name, max_events=100_000)
    assert trace.result.nodes == expected.nodes
    assert trace.result.backtracks == expected.backtracks
    assert trace.result.solution == expected.solution
    assert not trace.timed_out
    assert not trace.truncated


@pytest.mark.parametrize("name", FAST_ON_TOP95)
def test_trace_matches_on_a_hard_puzzle(name):
    expected = SOLVERS[name](TOP95_001)
    trace = trace_solve(TOP95_001, name, max_events=100_000)
    assert (trace.result.nodes, trace.result.backtracks) == (expected.nodes, expected.backtracks)
    assert trace.result.solution == expected.solution


@pytest.mark.parametrize("name", [config.name for config in CONFIGS])
def test_events_rebuild_the_solution(name):
    trace = trace_solve(GRID1, name, max_events=100_000)
    values, _ = replay(trace)
    clues = [int(ch) for ch in GRID1]
    rebuilt = "".join(str(clue or value) for clue, value in zip(clues, values, strict=True))
    assert rebuilt == trace.result.solution
    assert is_valid_solution(GRID1, rebuilt)


def test_event_counts_match_nodes_and_backtracks():
    trace = trace_solve(TOP95_001, "forward-checking-mrv", max_events=100_000)
    kinds = [event["type"] for event in trace.events]
    assert kinds.count(ASSIGN) == trace.result.nodes
    assert kinds.count(BACKTRACK) == trace.result.backtracks
    assert kinds.count(FAIL) > 0
    assert trace.total_events == len(trace.events)


def test_domain_mode_records_initial_domains_and_removals():
    trace = trace_solve(CLASSIC, "forward-checking")
    assert trace.mode == DOMAINS
    assert len(trace.initial) == 81
    assert trace.initial[0] == (5,)
    assert all(1 <= len(domain) <= 9 for domain in trace.initial)
    first = trace.events[0]
    assert first["type"] == ASSIGN
    assert first["value"] in first["options"]
    assert all(len(pair) == 2 for pair in first["removed"])


def test_backtracking_uses_grid_mode_with_candidates():
    trace = trace_solve(CLASSIC, "backtracking")
    assert trace.mode == GRID
    assert trace.initial[0] == (5,)
    assert trace.initial[2] == (1, 2, 4)
    assert all("removed" not in event for event in trace.events)


def test_recording_stops_at_the_limit_but_search_continues():
    full = SOLVERS["forward-checking"](CLASSIC)
    trace = trace_solve(CLASSIC, "forward-checking", max_events=50)
    assert len(trace.events) == 50
    assert trace.truncated
    assert trace.total_events > 50
    assert trace.result.nodes == full.nodes
    assert trace.result.solution == full.solution


def test_time_limit_returns_partial_trace():
    trace = trace_solve(TOP95_001, "backtracking", max_events=20, time_limit=0.05)
    assert trace.timed_out
    assert trace.result.solution is None
    assert len(trace.events) == 20
    assert trace.result.nodes > 0


def test_contradiction_in_initial_propagation_has_no_events():
    trace = trace_solve(NO_SOLUTION, "forward-checking")
    assert trace.result.solution is None
    assert trace.events == ()
    assert () in trace.initial


def test_fail_event_points_to_the_emptied_domain():
    trace = trace_solve(TOP95_001, "forward-checking-mrv", max_events=100_000)
    fail = next(event for event in trace.events if event["type"] == FAIL)
    position = trace.events.index(fail)
    assign = trace.events[position - 1]
    assert assign["type"] == ASSIGN
    assert assign["cell"] == fail["cell"]
    assert fail["emptied"] == assign["removed"][-1][0]


def test_solved_grid_has_no_events():
    trace = trace_solve(SOLVED, "ac3-mrv")
    assert trace.result.solution == SOLVED
    assert trace.events == ()


def test_invalid_grid_is_rejected():
    with pytest.raises(InvalidBoardError):
        trace_solve("11" + "." * 79, "ac3")


def test_unknown_configuration_is_rejected():
    with pytest.raises(ValueError):
        trace_solve(CLASSIC, "min-conflicts")


def test_negative_limit_is_rejected():
    with pytest.raises(ValueError):
        trace_solve(CLASSIC, "ac3", max_events=-1)


def test_trace_runner_ignores_seed():
    runner = TraceRunner("ac3-mrv", max_events=10)
    first, second = runner(CLASSIC, 1), runner(CLASSIC, 2)
    assert first.events == second.events
    assert (first.result.nodes, first.result.solution) == (
        second.result.nodes,
        second.result.solution,
    )
