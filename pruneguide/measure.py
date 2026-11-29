"""Step 6 · Detect branches: tree mask → TreeParts. No AI: plain geometry.

Called once by main.py:   tree_parts = measure.build_tree_parts(mask, image)

Input:   TreeMask from tree_outline.py: mask (trunk and branches), area (crown outline),
         trunk_base, issues
Output:  TreeParts. All values used for decisions are relative: lengths as a share of tree height,
         thickness as a share of trunk thickness, angles in degrees (0 = up, 90 = level, 180 = down).

═══════════════════════════════════════════════════════════════════════════════════════
STEPS IN THIS FILE
═══════════════════════════════════════════════════════════════════════════════════════
    1. _skeleton()          WHOLE mask → 1-pixel centre lines + half-width at every pixel
    2. _graph()             centre lines → nodes (forks, tips) and edges between them
    3. _root(), _prune()    trunk base; buds and spurs (shorter than TWIG_MAX_LENGTH) removed
    4. _connect()           from the trunk base: give every edge ONE parent (opens loops, crossings)
    5. _chain()             edges → branches (a branch continues straight through a fork)
    6. _measure()           length, thickness, angle, fork angle, tilt correction, roles
       _bushy_spots()       spots with many short shoots → chunks; every other branch keeps its line
    7. _big_branches_only() extreme crown → only trunk, leader, main limbs; rest becomes chunks
    8. _per_branch()        at most MAX_CHUNKS_PER_BRANCH chunks on one branch
    9. _crown() _checks()   crown outline and width, clutter score, photo issues

A line = one branch, traced along the mask from where it starts to where it ends.
A chunk = several short shoots sprouting at one spot, kept or cut together. Thickness does NOT decide.
Crossing branches (a flat photo makes them look joined):
    a real branch carries on straight and gets thinner outwards, so a parent is chosen by the
    straightest, thickest way back to the trunk; where 4 arms form two straight pairs it is marked
    as a crossing and those branches get LOW_CONFIDENCE (→ 🟡 "look: do they touch?").
Extreme crowns: more than MAX_ASSESSED_BRANCHES branches (twigs not counted) can't be judged one by
    one: only trunk, leader and main limbs are kept, everything else becomes chunks (purple + blue),
    issue "dense_crown" (a warning, not a retake: a dense tree stays dense).
Chunks:  at most MAX_CHUNKS_PER_BRANCH cut points per branch; each remembers all its patches.
Tilt:    "up" = the photo's vertical edge. A lower trunk leaning at most MAX_TILT_CORRECTION_DEG is
    phone tilt and is subtracted from every angle; more means the tree leans: no correction, lower
    confidence. The photo is never rotated.
Edge:    a tree touching the photo's edge ends there: nothing is guessed beyond it.
"""
from __future__ import annotations

import heapq
import math
from dataclasses import dataclass

import cv2
import numpy as np
from PIL import Image
from scipy import ndimage
from skimage.morphology import skeletonize

from . import parameters as P
from .models import Branch, Crown, TreeMask, TreeParts

EIGHT = np.ones((3, 3), int)


@dataclass
class Edge:
    """A piece of centre line between two nodes (forks or tips)."""
    a: int                      # node id at the first pixel
    b: int                      # node id at the last pixel
    pixels: list                # (x, y) from node a to node b
    length: float               # pixels
    half_width: float           # median half-width of the structure along it

    def other(self, node: int) -> int:
        return self.b if node == self.a else self.a

    def from_node(self, node: int) -> list:
        return self.pixels if node == self.a else self.pixels[::-1]


# ── The step called by main.py ───────────────────────────────────────────────
def build_tree_parts(mask: TreeMask, image: Image.Image) -> TreeParts:
    """Run steps 1–9 on the tree mask. `image` only gives the picture size."""
    height_px = _tree_height(mask)
    issues = list(mask.issues)
    whole = mask.mask.astype(bool)                       # lines follow the whole mask, thin parts too

    skeleton, half_width = _skeleton(whole, mask.trunk_base)                        # 1
    nodes, edges = _graph(skeleton, half_width)                                    # 2

    branches: list[Branch] = []
    if edges:
        root = _root(nodes, edges, mask.trunk_base, height_px)                     # 3
        edges = _prune(edges, root, P.TWIG_MAX_LENGTH * height_px)
        if edges:
            tree = _connect(nodes, edges, root)                                    # 4
            chains = _chain(nodes, edges, tree, height_px)                         # 5
            branches = _measure(chains, edges, height_px)                          # 6
    branches, bushy = _bushy_spots(branches, height_px)
    chunks: list[Branch] = []
    if sum(b.role != "twig" for b in branches) > P.MAX_ASSESSED_BRANCHES:
        branches, chunks = _big_branches_only(branches, height_px)                 # 7
        issues.append("dense_crown")
    if not any(b.role == "trunk" for b in branches):
        issues.append("no_trunk")
    groups = _per_branch(chunks + _attach(bushy, branches), height_px)             # 8
    branches += [g.model_copy(update={"id": len(branches) + n}) for n, g in enumerate(groups)]

    crown = _crown(mask, branches, height_px, image.size)                          # 9
    clutter, more = _checks(mask, crown, image.size)
    return TreeParts(crown=crown, branches=branches, tree_height_px=int(round(height_px)),
                     image_size=image.size, clutter_score=clutter,
                     quality_issues=list(dict.fromkeys(issues + more)))


def _tree_height(mask: TreeMask) -> float:
    """Height in pixels from the highest pixel of the tree to the bottom of the trunk."""
    rows = np.nonzero((mask.area | mask.structure).any(axis=1))[0]
    if not rows.size:
        return float(max(mask.mask.shape))
    return float(max(1, rows.max() - rows.min()))


# ── 1 · Centre lines ─────────────────────────────────────────────────────────
def _skeleton(structure: np.ndarray, trunk_base: tuple[int, int]) -> tuple[np.ndarray, np.ndarray]:
    """Thin the structure to 1-pixel centre lines.

    Input:   bool structure, trunk base
    Output:  (skeleton bool array, half-width of the structure at every pixel)
    How:     only the connected piece(s) at the trunk; 1-pixel breaks closed and tiny holes filled
             first (holes would become fake loops); then skeletonize.
    """
    closed = cv2.morphologyEx(structure.astype(np.uint8), cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8)) > 0
    count, parts, stats, _ = cv2.connectedComponentsWithStats(closed.astype(np.uint8), connectivity=8)
    if count <= 1:
        return np.zeros_like(structure), np.zeros(structure.shape, np.float32)
    x, y = trunk_base
    near = parts[max(0, y - 15): y + 16, max(0, x - 15): x + 16]
    ids = near[near > 0]
    main = int(np.bincount(ids).argmax()) if ids.size else 1 + int(stats[1:, cv2.CC_STAT_AREA].argmax())
    closed = parts == main

    trunk_hw = _trunk_half_width(cv2.distanceTransform(closed.astype(np.uint8), cv2.DIST_L2, 5), trunk_base)
    holes, hole_count = ndimage.label(~closed)
    if hole_count:
        sizes = np.bincount(holes.ravel())
        bark_hole = max(8.0, min((0.5 * trunk_hw) ** 2, P.MAX_HOLE_SHARE * closed.size))
        small = np.nonzero(sizes <= bark_hole)[0]                    # holes in rough bark, not gaps between branches
        closed |= np.isin(holes, small[small > 0])
    half_width = cv2.distanceTransform(closed.astype(np.uint8), cv2.DIST_L2, 5)
    return skeletonize(closed), half_width


# ── 2 · Nodes and edges ──────────────────────────────────────────────────────
def _graph(skeleton: np.ndarray, half_width: np.ndarray) -> tuple[dict, list[Edge]]:
    """Cut the centre lines at forks.

    Input:   skeleton, half-widths
    Output:  (nodes {id: (x, y)}, edges). A node is a fork (pixels with 3+ neighbours, grouped)
             or a tip (an edge end with no fork).
    """
    neighbours = ndimage.convolve(skeleton.astype(int), EIGHT, mode="constant") - 1
    forks = skeleton & (neighbours >= 3)
    fork_labels, fork_count = ndimage.label(forks, structure=EIGHT)
    nodes: dict[int, tuple[int, int]] = {}
    if fork_count:
        centres = ndimage.center_of_mass(forks, fork_labels, range(1, fork_count + 1))
        nodes = {i + 1: (int(round(x)), int(round(y))) for i, (y, x) in enumerate(centres)}

    segment_labels, segment_count = ndimage.label(skeleton & ~forks, structure=EIGHT)
    pixels_by_segment: list[list] = [[] for _ in range(segment_count + 1)]
    ys, xs = np.nonzero(segment_labels)
    for y, x in zip(ys.tolist(), xs.tolist()):
        pixels_by_segment[segment_labels[y, x]].append((x, y))

    height, width = skeleton.shape

    def forks_around(x: int, y: int) -> set[int]:
        window = fork_labels[max(0, y - 1): y + 2, max(0, x - 1): x + 2]
        return set(window[window > 0].tolist())

    edges: list[Edge] = []
    next_node = fork_count + 1
    for pixels in pixels_by_segment[1:]:
        ordered = _order(pixels)
        ends = []
        used: set[int] = set()
        for pixel in (ordered[0], ordered[-1]):
            found = forks_around(*pixel) - used if len(ordered) == 1 else forks_around(*pixel)
            if found:
                node = min(found)
                used.add(node)
            else:
                node, next_node = next_node, next_node + 1
                nodes[node] = pixel
            ends.append(node)
        a, b = ends
        if a == b and len(ordered) < 5:                            # a crumb touching one fork
            continue
        line = [nodes[a]] + ordered + [nodes[b]]
        length = sum(math.dist(p, q) for p, q in zip(line, line[1:]))
        widths = [half_width[min(y, height - 1), min(x, width - 1)] for x, y in ordered]
        edges.append(Edge(a, b, line, length, float(np.median(widths))))
    return nodes, _merge_forks(nodes, edges, fork_count, P.MAX_FORK_SHARE * max(skeleton.shape))


def _merge_forks(nodes: dict, edges: list[Edge], fork_count: int, largest: float) -> list[Edge]:
    """A thick fork often splits into two forks a few pixels apart. Edges between two forks that
    are shorter than the branch is wide are removed and the two forks become one, but only while
    the merged fork stays that small: in a mesh, merging one link after another would build one
    huge "fork" and branches would jump straight across it."""
    parent: dict[int, int] = {}
    box: dict[int, tuple] = {}

    def find(n):
        while parent.setdefault(n, n) != n:
            parent[n] = parent[parent[n]]
            n = parent[n]
        return n

    def bounds(n):
        x, y = nodes[n]
        return box.get(n, (x, y, x, y))

    short = set()
    for i, e in sorted(enumerate(edges), key=lambda item: item[1].length):
        limit = max(4.0, min(1.5 * e.half_width, largest))
        if e.a > fork_count or e.b > fork_count or e.length >= limit:
            continue
        ra, rb = find(e.a), find(e.b)
        a, b = bounds(ra), bounds(rb)
        merged = (min(a[0], b[0]), min(a[1], b[1]), max(a[2], b[2]), max(a[3], b[3]))
        if ra != rb and math.hypot(merged[2] - merged[0], merged[3] - merged[1]) > 1.5 * limit:
            continue
        parent[ra] = rb
        box[rb] = merged
        short.add(i)
    return [Edge(find(e.a), find(e.b), e.pixels, e.length, e.half_width)
            for i, e in enumerate(edges) if i not in short]


def _order(pixels: list[tuple[int, int]]) -> list[tuple[int, int]]:
    """Put the pixels of one segment in walking order, from one end to the other."""
    left = set(pixels)

    def around(p):
        x, y = p
        return [(x + dx, y + dy) for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (-1, 1), (1, -1), (-1, -1))
                if (x + dx, y + dy) in left]

    start = next((p for p in pixels if len(around(p)) <= 1), pixels[0])
    ordered = [start]
    left.discard(start)
    while True:
        step = around(ordered[-1])
        if not step:
            return ordered
        ordered.append(step[0])
        left.discard(step[0])


# ── 3 · Trunk base and stubs ─────────────────────────────────────────────────
def _trunk_half_width(half_width: np.ndarray, trunk_base: tuple[int, int]) -> float:
    x, y = trunk_base
    window = half_width[max(0, y - 30): y + 1, max(0, x - 40): x + 41]
    return float(window.max()) if window.size and window.max() > 0 else float(half_width.max())


def _root(nodes: dict, edges: list[Edge], trunk_base: tuple[int, int], height_px: float) -> int:
    """The node at the bottom of the trunk: the lowest node close to the trunk base."""
    used = {n for e in edges for n in (e.a, e.b)}
    x, y = trunk_base
    near = [n for n in used if abs(nodes[n][0] - x) <= 0.1 * height_px and nodes[n][1] >= y - 0.1 * height_px]
    if near:
        return max(near, key=lambda n: nodes[n][1])
    return min(used, key=lambda n: math.dist(nodes[n], (x, y)))


def _prune(edges: list[Edge], root: int, min_length: float) -> list[Edge]:
    """Remove buds and spurs: stubs shorter than min_length, the shortest first.

    After a stub goes, the two pieces left at that spot are joined into one edge, so the end of a
    branch beyond its last bud is not mistaken for a stub and the line runs to the tip.
    """
    live = dict(enumerate(edges))
    at: dict[int, set] = {}
    for i, e in live.items():
        at.setdefault(e.a, set()).add(i)
        at.setdefault(e.b, set()).add(i)

    def is_stub(i: int) -> bool:
        e = live[i]
        if e.a == e.b or root in (e.a, e.b):
            return False
        tip = len(at[e.a]) == 1 or len(at[e.b]) == 1
        return tip and e.length < max(min_length, 2 * e.half_width)

    queue = [(e.length, i) for i, e in live.items() if is_stub(i)]
    heapq.heapify(queue)
    number = len(edges)
    while queue:
        _, i = heapq.heappop(queue)
        if i not in live or not is_stub(i):
            continue
        e = live.pop(i)
        for node in (e.a, e.b):
            at[node].discard(i)
        for node in (e.a, e.b):
            if node == root or len(at[node]) != 2:
                continue
            j, k = sorted(at[node])
            first, second = live[j], live[k]
            if first.a == first.b or second.a == second.b:
                continue
            start, end = first.other(node), second.other(node)
            joined = Edge(start, end, first.from_node(start) + second.from_node(node)[1:],
                          first.length + second.length,
                          float(np.average([first.half_width, second.half_width],
                                           weights=[max(first.length, 1), max(second.length, 1)])))
            for old, ends in ((j, (first.a, first.b)), (k, (second.a, second.b))):
                del live[old]
                for n in ends:
                    at[n].discard(old)
            live[number] = joined
            at.setdefault(start, set()).add(number)
            at.setdefault(end, set()).add(number)
            if is_stub(number):
                heapq.heappush(queue, (joined.length, number))
            number += 1
    return list(live.values())


# ── 4 · One parent for every edge ────────────────────────────────────────────
def _direction(edge: Edge, node: int, reach: float) -> tuple[float, float]:
    """Unit vector leaving `node` along `edge`, measured over `reach` pixels."""
    line = edge.from_node(node)
    walked, end = 0.0, line[-1]
    for p, q in zip(line, line[1:]):
        walked += math.dist(p, q)
        if walked >= reach:
            end = q
            break
    dx, dy = end[0] - line[0][0], end[1] - line[0][1]
    norm = math.hypot(dx, dy) or 1.0
    return dx / norm, dy / norm


def _between(u: tuple[float, float], v: tuple[float, float]) -> float:
    return math.degrees(math.acos(max(-1.0, min(1.0, u[0] * v[0] + u[1] * v[1]))))


def _connect(nodes: dict, edges: list[Edge], root: int) -> dict:
    """Walk out from the trunk base and give every edge exactly one parent.

    Input:   graph, root node
    Output:  {edge index: (parent edge index or None, node where it starts, closes a loop?, at a crossing?)}
    How:     cheapest first (like a shortest-path search). The cost of continuing into an edge is
             small if it is thick, straight and not thicker than its parent; large for sharp turns.
             So at a loop or a crossing, the straighter, thicker way back to the trunk wins, and every
             edge is used once (loops are opened where they are most unlikely).
    """
    at: dict[int, list[int]] = {}
    for i, e in enumerate(edges):
        at.setdefault(e.a, []).append(i)
        at.setdefault(e.b, []).append(i)
    thickest = max(e.half_width for e in edges) or 1.0
    reach = {i: max(8.0, 3 * e.half_width) for i, e in enumerate(edges)}

    def cost(parent: int | None, child: int, node: int) -> float:
        e = edges[child]
        value = e.length * (thickest / max(e.half_width, 0.5)) ** 0.5
        if parent is not None:
            up = edges[parent]
            back = _direction(up, node, reach[parent])
            turn = _between((-back[0], -back[1]), _direction(e, node, reach[child]))
            value += turn / 180 * 4 * thickest
            if e.half_width > P.CHILD_THICKER_RATIO * max(up.half_width, 0.5):
                value += 10 * thickest
        return value

    queue = [(cost(None, i, root), i, None, root) for i in at.get(root, [])]
    heapq.heapify(queue)
    tree: dict[int, tuple] = {}
    reached = {root}
    while queue:
        so_far, i, parent, node = heapq.heappop(queue)
        if i in tree:
            continue
        far = edges[i].other(node)
        tree[i] = (parent, node, far in reached, False)
        if far in reached:
            continue                                               # closes a loop: nothing grows from here
        reached.add(far)
        for j in at.get(far, []):
            if j not in tree:
                heapq.heappush(queue, (so_far + cost(i, j, far), j, i, far))

    for node, ids in at.items():                                   # crossings: 4 arms in two straight pairs
        if len(ids) != 4 or len(set(ids)) != 4:            # a small loop counts twice: not a crossing
            continue
        arms = [(i, _direction(edges[i], node, reach[i])) for i in ids]
        straight = lambda p, q: _between((-p[0], -p[1]), q) <= P.CROSSING_STRAIGHT_DEG
        first = arms[0]
        for other in arms[1:]:
            rest = [a for a in arms[1:] if a[0] != other[0]]
            if straight(first[1], other[1]) and straight(rest[0][1], rest[1][1]):
                for i, _ in arms:
                    if i in tree:
                        tree[i] = tree[i][:3] + (True,)
                break
    return tree


# ── 5 · Edges → branches ─────────────────────────────────────────────────────
def _chain(nodes: dict, edges: list[Edge], tree: dict, height_px: float) -> list[dict]:
    """Join edges into branches: a branch continues straight on through a fork, the others start there.

    Output:  list of {"edges": [...], "start": node, "parent": chain index or None, "trunk": bool,
             "loop": bool, "crossing": bool}, parents before their children
    Trunk:   starts at the root and ends at the first real fork: it continues only while one child
             goes straight on and all others carry less than TRUNK_SIDE_SHOOT_SHARE of it (bumps,
             bark loops, small side shoots).
    """
    children: dict[int | None, list[int]] = {}
    for i, (parent, *_) in tree.items():
        children.setdefault(parent, []).append(i)
    if not children.get(None):
        return []
    first = max(children[None], key=lambda i: edges[i].half_width * edges[i].length)
    trunk_hw = edges[first].half_width or 1.0
    reach = max(8.0, P.ANGLE_SAMPLE_SHARE * height_px)

    def turn(parent: int, child: int) -> float:
        node = tree[child][1]
        back = _direction(edges[parent], node, reach)
        return _between((-back[0], -back[1]), _direction(edges[child], node, reach))

    def subtree(i: int) -> float:
        """Total length of centre line from edge i outwards."""
        total, todo = 0.0, [i]
        while todo:
            j = todo.pop()
            total += edges[j].length
            todo += children.get(j, [])
        return total

    def goes_on(current: int, is_trunk: bool) -> int | None:
        kids = children.get(current, [])
        if not kids:
            return None
        if len(kids) == 1:
            return kids[0]
        carried = {k: subtree(k) for k in kids}
        biggest = max(carried.values()) or 1.0
        best = min(kids, key=lambda k: turn(current, k) - 30 * edges[k].half_width / trunk_hw
                   - 30 * carried[k] / biggest)
        if is_trunk:
            main = subtree(best)
            minor = all(subtree(k) < P.TRUNK_SIDE_SHOOT_SHARE * main for k in kids if k != best)
            return best if minor and turn(current, best) <= P.LEADER_MAX_DEG else None
        return best if turn(current, best) <= 70 else None

    chains: list[dict] = []
    todo = [(first, None, True)] + [(i, 0, False) for i in children[None] if i != first]
    while todo:
        start_edge, parent_chain, is_trunk = todo.pop(0)
        index = len(chains)
        chain = {"edges": [], "start": tree[start_edge][1], "parent": parent_chain, "trunk": is_trunk,
                 "loop": False, "crossing": False}
        chains.append(chain)
        current = start_edge
        while current is not None:
            chain["edges"].append(current)
            chain["loop"] |= tree[current][2]
            chain["crossing"] |= tree[current][3]
            following = goes_on(current, is_trunk)
            todo += [(k, index, False) for k in children.get(current, []) if k != following]
            current = following
    return chains


# ── 6 · Measure ──────────────────────────────────────────────────────────────
def _signed_angle(start, end) -> float:
    """Degrees from straight up: negative = to the left, positive = to the right, ±180 = straight down."""
    return math.degrees(math.atan2(end[0] - start[0], start[1] - end[1]))


def _point_along(points: list, distance: float):
    walked = 0.0
    for p, q in zip(points, points[1:]):
        walked += math.dist(p, q)
        if walked >= distance:
            return q
    return points[-1]


def _wrap(angle: float) -> float:
    return (angle + 180) % 360 - 180


def _lean(points: list, half_width: float) -> float:
    """The lower trunk's signed angle from vertical. The bottom end is skipped (twice the trunk's
    half-width): there the centre line bends into the corners of the cut-off trunk."""
    length = sum(math.dist(p, q) for p, q in zip(points, points[1:]))
    skip = min(2 * half_width, length / 4)
    return _signed_angle(_point_along(points, skip), _point_along(points, max(2 * skip, length * 0.7)))


def _measure(chains: list[dict], edges: list[Edge], height_px: float) -> list[Branch]:
    """Turn every chain into a Branch with relative measurements, tilt correction and a role."""
    if not chains:
        return []
    reach = max(8.0, P.ANGLE_SAMPLE_SHARE * height_px)
    raw = []
    for chain in chains:
        node, points, widths, lengths = chain["start"], [], [], []
        for i in chain["edges"]:
            e = edges[i]
            line = e.from_node(node)
            points += line if not points else line[1:]
            widths.append(e.half_width)
            lengths.append(e.length)
            node = e.other(node)
        length = sum(math.dist(p, q) for p, q in zip(points, points[1:]))
        # thickness where the branch starts (the half nearest its base): the tip is always thin
        before = np.cumsum([0.0] + lengths[:-1])
        near = np.clip(sum(lengths) / 2 - before, 0, lengths)
        half_width = float(np.average(widths, weights=near if near.sum() > 0 else np.maximum(lengths, 1)))
        raw.append({"points": points, "length": length, "half_width": half_width})

    trunk = raw[0]
    trunk_hw = max(trunk["half_width"], 0.5)
    lean = _lean(trunk["points"], trunk_hw)
    tilt = lean if abs(lean) <= P.MAX_TILT_CORRECTION_DEG else 0.0
    tree_confidence = 1.0 if abs(lean) <= P.MAX_TILT_CORRECTION_DEG else P.LEANING_CONFIDENCE

    # leader: of the long branches growing from the trunk's top, the most upright one
    upright = []
    for i, (chain, m) in enumerate(zip(chains, raw)):
        if chain["parent"] == 0 and m["length"] >= P.TWIG_MAX_LENGTH * height_px:
            angle = abs(_wrap(_signed_angle(m["points"][0], _point_along(m["points"], m["length"] * 0.7)) - tilt))
            if angle <= P.LEADER_MAX_DEG:
                upright.append((angle, m["length"], i))
    longest = max((length for _, length, _ in upright), default=0)
    leader = min((u for u in upright if u[1] >= longest / 2), default=(0, 0, None))[2]

    branches: list[Branch] = []
    for i, (chain, m) in enumerate(zip(chains, raw)):
        points = m["points"]
        parent = chain["parent"]
        # skip the part inside the parent's own width, where the centre line bends towards it
        skip = min(raw[parent]["half_width"], m["length"] / 4) if parent is not None else 0.0
        start = _point_along(points, skip) if skip else points[0]
        direction = _signed_angle(start, _point_along(points, skip + reach))
        if chain["trunk"]:
            direction = lean
        angle = abs(_wrap(direction - tilt))
        fork = None
        if parent is not None:
            along = raw[parent]["points"]
            at = min(range(len(along)), key=lambda k: math.dist(along[k], points[0]))
            ahead = _point_along(along[at:], reach) if at < len(along) - 1 else along[-1]
            behind = along[max(0, at - int(reach))]
            if math.dist(ahead, behind) > 0:
                fork = abs(_wrap(direction - _signed_angle(behind, ahead)))
        thickness = 1.0 if chain["trunk"] else min(1.5, m["half_width"] / trunk_hw)
        relative = m["length"] / height_px

        if chain["trunk"]:
            role = "trunk"
        elif relative < P.TWIG_MAX_LENGTH:
            role = "twig"
        elif i == leader:
            role = "leader"
        elif parent is not None and branches[parent].role in ("trunk", "leader") \
                and (thickness >= P.MAIN_LIMB_MIN_THICKNESS or relative >= P.MAIN_LIMB_MIN_LENGTH):
            role = "scaffold"
        else:
            role = "side"

        confidence = tree_confidence
        if chain["loop"] or chain["crossing"]:
            confidence *= P.LOW_CONFIDENCE
        thin = cv2.approxPolyDP(np.array(points, np.int32).reshape(-1, 1, 2), 2, False).reshape(-1, 2)
        branches.append(Branch(
            id=i, role=role, parent_id=parent, points=[(int(x), int(y)) for x, y in thin],
            length=round(max(relative, 1e-4), 4), thickness=round(max(thickness, 0.01), 3),
            angle_from_vertical=round(angle, 1), fork_angle=None if fork is None else round(fork, 1),
            confidence=round(confidence, 2)))
    return branches


# ── Chunks: spots with many short shoots ─────────────────────────────────────
def _bushy_spots(branches: list[Branch], height_px: float) -> tuple[list[Branch], list[tuple]]:
    """Turn spots where many short shoots sprout into chunks. Every other branch keeps its line.

    Input:   all measured branches, tree height
    Output:  (remaining branches with new ids, [(chunk part, parent's first point)])
    Short shoot: a side branch or twig shorter than CHUNK_SHORT_SHOOT of the tree height with
    nothing growing from it. CHUNK_MIN_SHOOTS or more of them on one branch, each within
    CROWDED_DISTANCE of another, make one chunk: cut point where the lowest one starts.
    """
    parents = {b.parent_id for b in branches}
    short: dict = {}
    for b in branches:
        if b.role in ("side", "twig") and b.id not in parents and b.length < P.CHUNK_SHORT_SHOOT:
            short.setdefault(b.parent_id, []).append(b)

    taken: set[int] = set()
    spots = []
    for parent_id, shoots in short.items():
        left = list(shoots)
        while left:
            cluster = [left.pop()]
            for member in cluster:                      # grows while we walk it
                near = [s for s in left if math.dist(s.points[0], member.points[0]) <= P.CROWDED_DISTANCE * height_px]
                cluster += near
                left = [s for s in left if s not in near]
            if len(cluster) >= P.CHUNK_MIN_SHOOTS:
                spots.append((parent_id, cluster))
                taken.update(s.id for s in cluster)

    total = sum(b.length * b.thickness for b in branches) or 1.0
    kept = [b for b in branches if b.id not in taken]
    new_id = {b.id: i for i, b in enumerate(kept)}
    chunks = []
    for parent_id, cluster in spots:
        base = max((s.points[0] for s in cluster), key=lambda p: p[1])
        tips = [s.points[-1] for s in cluster]
        centre = (int(np.mean([x for x, _ in tips])), int(np.mean([y for _, y in tips])))
        share = round(sum(s.length * s.thickness for s in cluster) / total, 4)
        chunk = Branch(id=0, role="shoot_group", parent_id=new_id.get(parent_id, 0), points=[base, centre],
                       length=round(math.dist(base, centre) / height_px, 4),
                       thickness=round(float(np.mean([s.thickness for s in cluster])), 3),
                       angle_from_vertical=round(abs(_signed_angle(base, centre)), 1),
                       area_share=share, tree_share=share, shoots=[s.points for s in cluster])
        chunks.append((chunk, base))
    kept = [b.model_copy(update={"id": new_id[b.id], "parent_id": new_id.get(b.parent_id)}) for b in kept]
    return kept, chunks


# ── 7 · Very dense crown: big branches only ──────────────────────────────────
def _big_branches_only(branches: list[Branch], height_px: float) -> tuple[list[Branch], list[Branch]]:
    """Extreme crown: keep only the trunk, leader and main limbs; the rest becomes chunks.

    Input:   list of Branch (ids = positions; parents come before children), tree height
    Output:  (kept branches, chunks as shoot_group parts)
    Everything that is not kept is handled like thin growth: all that grows from one spot of a kept
    branch is one chunk with one cut point at its start, its middle and its share of the crown
    (share of length × thickness).
    """
    by_id = {b.id: b for b in branches}
    keep = {b.id for b in branches if b.role in ("trunk", "leader", "scaffold")}
    kept = [b for b in branches if b.id in keep]
    new_id = {b.id: i for i, b in enumerate(kept)}
    big = [b.model_copy(update={"id": new_id[b.id], "parent_id": new_id.get(b.parent_id)}) for b in kept]

    root: dict[int, int] = {}                      # dropped branch → the first dropped one above it
    members: dict[int, list[Branch]] = {}
    for b in branches:
        if b.id in keep:
            continue
        root[b.id] = root.get(b.parent_id, b.id)
        members.setdefault(root[b.id], []).append(b)

    total = sum(b.length * b.thickness for b in branches) or 1.0
    spots: list[dict] = []
    for first_id, group in members.items():
        first = by_id[first_id]
        base, parent = first.points[0], new_id.get(first.parent_id, 0)
        points = [p for b in group for p in b.points]
        share = sum(b.length * b.thickness for b in group) / total
        near = next((s for s in spots if s["parent"] == parent and math.dist(s["base"], base) <= 3), None)   # same spot
        if near:
            near["points"] += points
            near["share"] += share
        else:
            spots.append({"base": base, "parent": parent, "points": points, "share": share})

    chunks = []
    for spot in spots:
        centre = (int(np.mean([x for x, _ in spot["points"]])), int(np.mean([y for _, y in spot["points"]])))
        chunks.append(Branch(
            id=0, role="shoot_group", parent_id=spot["parent"], points=[spot["base"], centre],
            length=round(math.dist(spot["base"], centre) / height_px, 4),
            thickness=round(P.MIN_BRANCH_THICKNESS / 2, 3),
            angle_from_vertical=round(abs(_signed_angle(spot["base"], centre)), 1),
            area_share=round(spot["share"], 4), tree_share=round(spot["share"], 4)))
    return big, chunks


def _per_branch(chunks: list[Branch], height_px: float) -> list[Branch]:
    """At most MAX_CHUNKS_PER_BRANCH cut points on one branch.

    Input:   shoot_group parts
    Output:  per parent branch: the two closest cut points merged until the limit is reached. The
             merged part keeps the cut point of the larger one, adds up the crown share, and
             remembers every patch it stands for (patches), so none is left without a cut point.
             Never merged beyond MAX_CHUNK_SHARE of the tree (then a branch keeps more cut points).
    """
    by_parent: dict = {}
    for c in chunks:
        by_parent.setdefault(c.parent_id, []).append(c.model_copy(update={"patches": c.patches or [c.points[1]]}))
    result: list[Branch] = []
    for group in by_parent.values():
        while len(group) > P.MAX_CHUNKS_PER_BRANCH:
            allowed = [(i, j) for i in range(len(group)) for j in range(i + 1, len(group))
                       if (group[i].tree_share or 0) + (group[j].tree_share or 0) <= P.MAX_CHUNK_SHARE]
            if not allowed:                                   # merging would make a chunk too big to cut
                break
            i, j = min(allowed, key=lambda p: math.dist(group[p[0]].points[0], group[p[1]].points[0]))
            a, b = sorted((group[i], group[j]), key=lambda c: -(c.area_share or 0))
            wa, wb = (a.area_share or 1e-6), (b.area_share or 1e-6)
            base = a.points[0]
            centre = tuple(int(round((wa * p + wb * q) / (wa + wb))) for p, q in zip(a.points[1], b.points[1]))
            merged = a.model_copy(update={
                "points": [base, centre], "area_share": round(wa + wb, 4), "patches": a.patches + b.patches,
                "tree_share": round((a.tree_share or 0) + (b.tree_share or 0), 4), "shoots": a.shoots + b.shoots,
                "length": round(math.dist(base, centre) / height_px, 4),
                "angle_from_vertical": round(abs(_signed_angle(base, centre)), 1)})
            group = [c for k, c in enumerate(group) if k not in (i, j)] + [merged]
        result += group
    return result


# ── 8 · Shoot groups → parts ─────────────────────────────────────────────────
def _attach(bushy: list[tuple], branches: list[Branch]) -> list[Branch]:
    """Give each bushy-spot chunk the id of the branch it grows from (ids may have changed)."""
    out = []
    for chunk, parent_start in bushy:
        parent = min((b for b in branches if b.role != "shoot_group"),
                     key=lambda b: min(math.dist(p, chunk.points[0]) for p in b.points), default=None)
        out.append(chunk.model_copy(update={"parent_id": parent.id if parent else 0}))
    return out


# ── 9 · Crown and checks ─────────────────────────────────────────────────────
def _crown(mask: TreeMask, branches: list[Branch], height_px: float, size: tuple[int, int]) -> Crown:
    contours, _ = cv2.findContours(mask.area.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    outline, width = [], 0.0
    if contours:
        largest = max(contours, key=cv2.contourArea)
        epsilon = 0.005 * cv2.arcLength(largest, True)
        outline = [(int(x), int(y)) for x, y in cv2.approxPolyDP(largest, epsilon, True).reshape(-1, 2)]
        width = cv2.boundingRect(largest)[2] / height_px
    trunk = next((b for b in branches if b.role == "trunk"), None)
    axis = np.mean([x for x, _ in trunk.points]) if trunk else mask.trunk_base[0]
    return Crown(outline=outline, width=round(float(width), 3),
                 centre_axis_x=round(float(min(max(axis / size[0], 0), 1)), 3),
                 foliage=mask.foliage, branch_count=len(branches))


def _checks(mask: TreeMask, crown: Crown, size: tuple[int, int]) -> tuple[float, list[str]]:
    """Clutter score (0–1) and photo issues.

    Clutter: share of the WHOLE mask's pixels NOT connected to our trunk (MAX_DETACHED_SHARE of them
             = the score reaches CLUTTER_MAX); a very wide crown adds "some clutter". (Not the thick
             parts only: they break apart at thin spots, which rejected good photos.)
    Issues:  the tree is too small or too big in the photo (box around it).
    """
    # pieces are joined exactly as the outline step does (1-pixel growth), then their own pixels counted
    whole = mask.mask.astype(np.uint8)
    count, pieces = cv2.connectedComponents(cv2.dilate(whole, np.ones((3, 3), np.uint8)), connectivity=8)
    clutter = 0.0
    if count > 1:
        areas = np.bincount(pieces[whole > 0], minlength=count)[1:]
        detached = 1 - areas.max() / max(1, areas.sum())
        clutter = min(1.0, float(detached) / P.MAX_DETACHED_SHARE * P.CLUTTER_MAX)
    if crown.width > P.MAX_CROWN_WIDTH_RATIO:
        clutter = max(clutter, (P.CLUTTER_CLEAN + P.CLUTTER_MAX) / 2)

    issues = []
    rows, cols = np.nonzero(mask.area)
    if rows.size:
        box = (rows.max() - rows.min() + 1) * (cols.max() - cols.min() + 1) / mask.area.size
        if box < P.MIN_TREE_SHARE:
            issues.append("tree_too_small")
        if mask.area.mean() > P.MAX_TREE_SHARE:
            issues.append("tree_too_big")
    return round(clutter, 3), issues


def _disc(radius: int) -> np.ndarray:
    return cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * radius + 1, 2 * radius + 1))
