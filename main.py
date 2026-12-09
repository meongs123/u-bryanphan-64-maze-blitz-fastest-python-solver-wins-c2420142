"""64-Maze Blitz solver -- hybrid bitboard / flat BFS.

Reads a batch of mazes and writes, for each maze, the fewest
4-directional steps from S to E (-1 when unreachable).

I/O contract (graded): the program discovers the single ``*.in`` file in
``/input`` and writes the answers to ``/output/<same id>.out``.  Standard
input is closed and standard output is unread during grading, so a
stdin/stdout-only program would score zero.  When no ``/input/*.in`` file
exists (e.g. the public sample check), the program falls back to reading
stdin and writing stdout, so ``python3 main.py < sample.txt`` still works.

Solver (benchmarked, see README): every maze starts in a whole-grid
single-int bitboard BFS -- one Python int holds the grid, cell (r, c) is
bit ``L-1-(r*W+c)`` with a guard bit between rows, so one BFS layer is a
handful of big-int ops no matter how wide the frontier is.  That wins by
3-9x on open, random, small, pocket and braided mazes, but loses just as
badly on forced corridors (thousands of layers, a 1-2 cell frontier: a
whole-grid big-int op per layer).  So the frontier is sampled every 2nd
layer from depth 8: if it holds at most 2 cells for 3 consecutive
samples, the maze is a corridor and the solver restarts it with a flat
bytearray BFS (cost per visited cell, not per layer), which wins 5x
there.  A brief squeeze through a wall gap cannot fake a corridor, and
the wasted work on a switch is bounded by a dozen big-int ops.

Python 3.13, standard library only, no network, deterministic.
"""

import os
import sys

WALL = 35  # ord('#')

# Bitboard parse table: '.'/'S'/'E' -> '1' (open), '#' -> '0' (wall),
# '\n' (row separator) -> '0' (guard bit between rows).
TABLE = bytes.maketrans(b".#SE\n", b"10110")

# Corridor-switch rule (see module docstring).
SWITCH_MIN_DEPTH = 8    # start sampling the frontier from this layer
SWITCH_CHECK_EVERY = 2  # sample only every 2nd layer
SWITCH_MAX_FRONT = 2    # corridor frontier size
SWITCH_STREAK = 3       # consecutive small samples needed to switch


def _solve_flat(rows, r, c):
    """Flat BFS fallback for corridor mazes.

    Wall-padded bytearray grid, layer-by-layer BFS over flat cell
    indices.  Visited cells are overwritten with '#' so one
    ``grid[q] != WALL`` test covers wall and visited at once; no
    distance array is stored.  Two alternating lists avoid a per-layer
    allocation.
    """
    w = c + 2
    grid = bytearray(b"#" * (w * (r + 2)))
    s = e = -1
    for i, row in enumerate(rows):
        base = (i + 1) * w + 1
        grid[base:base + c] = row
        j = row.find(b"S")
        if j >= 0:
            s = base + j
        j = row.find(b"E")
        if j >= 0:
            e = base + j
    grid[s] = WALL
    cur = [s]
    nxt = []
    d = 0
    answer = -1
    done = False
    while cur and not done:
        d += 1
        for p in cur:
            q = p - 1
            if grid[q] != WALL:
                if q == e:
                    answer = d
                    done = True
                    break
                grid[q] = WALL
                nxt.append(q)
            q = p + 1
            if grid[q] != WALL:
                if q == e:
                    answer = d
                    done = True
                    break
                grid[q] = WALL
                nxt.append(q)
            q = p - w
            if grid[q] != WALL:
                if q == e:
                    answer = d
                    done = True
                    break
                grid[q] = WALL
                nxt.append(q)
            q = p + w
            if grid[q] != WALL:
                if q == e:
                    answer = d
                    done = True
                    break
                grid[q] = WALL
                nxt.append(q)
        cur, nxt = nxt, cur
        nxt.clear()
    return answer


def solve_all(data):
    """Solve every maze in ``data`` (bytes); return a list of answers."""
    lines = data.split(b"\n")
    if lines and lines[-1] == b"":
        lines.pop()
    t = int(lines[0])
    pos = 1
    answers = []
    for _ in range(t):
        r, c = map(int, lines[pos].split())
        pos += 1
        rows = lines[pos:pos + r]
        pos += r
        w = c + 1
        block = b"\n".join(rows)
        bits = block.translate(TABLE)
        open_mask = int(bits, 2)
        si = block.find(b"S")
        ei = block.find(b"E")
        nbits = len(bits)
        target = 1 << (nbits - 1 - ei)
        frontier = 1 << (nbits - 1 - si)
        # unvis: open cells not yet visited.  A new layer is the
        # expansion masked to unvis; then those cells leave unvis.
        unvis = open_mask ^ frontier
        d = 0
        streak = 0
        answer = -1
        while frontier:
            d += 1
            frontier = ((frontier << 1) | (frontier >> 1)
                        | (frontier << w) | (frontier >> w)) & unvis
            if frontier & target:
                answer = d
                break
            if d >= SWITCH_MIN_DEPTH and d % SWITCH_CHECK_EVERY == 0:
                if frontier.bit_count() <= SWITCH_MAX_FRONT:
                    streak += 1
                    if streak >= SWITCH_STREAK:
                        answer = _solve_flat(rows, r, c)
                        break
                else:
                    streak = 0
            unvis ^= frontier
        answers.append(answer)
    return answers


def main():
    in_dir = os.environ.get("MB_INPUT_DIR", "/input")
    out_dir = os.environ.get("MB_OUTPUT_DIR", "/output")
    stem = None
    data = None
    try:
        names = sorted(os.listdir(in_dir))
    except OSError:
        names = []
    for name in names:
        if name.endswith(".in"):
            stem = name[:-3]
            with open(os.path.join(in_dir, name), "rb") as handle:
                data = handle.read()
            break
    if data is None:
        data = sys.stdin.buffer.read()
    if not data.strip():
        return
    text = "\n".join(str(a) for a in solve_all(data)) + "\n"
    if stem is not None:
        os.makedirs(out_dir, exist_ok=True)
        with open(os.path.join(out_dir, stem + ".out"), "w") as handle:
            handle.write(text)
    else:
        sys.stdout.write(text)


if __name__ == "__main__":
    main()
