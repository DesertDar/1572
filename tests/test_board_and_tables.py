import pytest

from lost_expedition.hexmap import Board, DIRS, edge
from lost_expedition.tables import Tables


@pytest.fixture(scope="module")
def board():
    return Board()


def test_hex_count_and_landmarks(board):
    assert len(board.hexes) == 45
    assert board.start == "0,0" and board.delta == "14,6"
    assert board.distance(board.start, board.delta) == 14
    assert board.prefilled == {"0,0": "mountains", "0,2": "mountains", "2,2": "mountains"}


def test_adjacency_is_symmetric(board):
    for h in board.hexes:
        for d, n in board.neighbors(h).items():
            assert h in board.neighbors(n).values()
            assert board.direction(h, n) == d


def test_river_is_a_connected_path_from_source_to_delta(board):
    r = board.river
    assert r[0] == "0,2" and r[-1] == board.delta and len(r) == 16
    for a, b in zip(r, r[1:]):
        assert board.are_adjacent(a, b), (a, b)
    assert board.downstream("1,1") == "2,2"
    assert board.downstream(board.delta) is None
    assert board.is_downstream_move("1,1", "2,2") and not board.is_downstream_move("2,2", "1,1")


def test_hex_at_finds_every_centre(board):
    for h in board.hexes:
        x, y = board.center(h)
        assert board.hex_at(x, y) == h
    assert board.hex_at(5, 5) is None


def test_triangles_are_mutually_adjacent(board):
    tris = board.triangles()
    assert tris
    for a, b, c in tris:
        assert board.are_adjacent(a, b) and board.are_adjacent(b, c) and board.are_adjacent(a, c)


def test_distance_matches_bfs(board):
    from collections import deque
    src = "3,1"
    dist = {src: 0}
    dq = deque([src])
    while dq:
        h = dq.popleft()
        for n in board.neighbors(h).values():
            if n not in dist:
                dist[n] = dist[h] + 1
                dq.append(n)
    # BFS on the real board can only be >= the unobstructed hex distance
    for h, d in dist.items():
        assert board.distance(src, h) <= d


@pytest.mark.parametrize("table,total,label", [
    ("movement", -5, "3 or less"), ("movement", 3, "3 or less"), ("movement", 4, "4-5"), ("movement", 8, "6-8"),
    ("movement", 9, "9"), ("movement", 10, "10"), ("movement", 11, "11"), ("movement", 12, "12+"), ("movement", 20, "12+"),
    ("mapping", 2, "2 or less"), ("mapping", 6, "6-9"), ("mapping", 9, "6-9"), ("mapping", 12, "12+"),
    ("exploring", 2, "2 or less"), ("exploring", 3, "3"), ("exploring", 5, "4-5"), ("exploring", 7, "6-7"), ("exploring", 10, "10+"),
    ("native", 4, "4 or less"), ("native", 5, "5"), ("native", 8, "6-8"), ("native", 9, "9"), ("native", 10, "10"), ("native", 11, "11+"),
    ("hunting", 3, "3 or less"), ("hunting", 4, "4"), ("hunting", 5, "5"), ("hunting", 8, "6-8"), ("hunting", 10, "9-10"), ("hunting", 11, "11+"),
    ("interests", 3, "3 or less"), ("interests", 4, "4"), ("interests", 7, "6-8"), ("interests", 9, "9"), ("interests", 10, "10"), ("interests", 12, "11+"),
])
def test_table_boundaries(table, total, label):
    assert Tables()[table].lookup(total).label == label


def test_every_table_covers_every_total_without_gaps():
    t = Tables()
    for key, table in t.tables.items():
        for total in range(-5, 25):
            hits = [r for r in table.rows if r.contains(total)]
            assert len(hits) == 1, (key, total)


def test_morale_chart():
    assert Tables().morale_by_direction == {"N": -1, "NE": 1, "SE": 3, "S": 1, "SW": -1, "NW": -3, "STAY": -1}
