"""
Geometry metric (RQ2, descriptive) — how much ACTUAL ROAD two routes share.

Input is each route's OSM node sequence from OSRM (`annotations=nodes`): the
ordered list of map-node IDs the vehicle drives through. Each consecutive pair of
node IDs is a road "edge". We measure how much the two routes' edge sets overlap,
as a Jaccard ratio (shared / union).

pathOS geometry is fully determined by the stop order, so this metric is reported
to describe the routes, not used to test a hypothesis.
"""


def _edges(node_seq):
    """Undirected edges: a road piece is the same driven either direction."""
    out = []
    for u, v in zip(node_seq[:-1], node_seq[1:]):
        out.append((u, v) if u <= v else (v, u))
    return out


def segment_jaccard(nodes_a, nodes_b, edge_lengths_a=None, edge_lengths_b=None):
    """Return (jaccard, shared_road_km, union_road_km).

    * With per-edge lengths (metres, one per edge of each node sequence) the
      Jaccard is LENGTH-WEIGHTED and the shared/union road lengths come back in km.
    * Without lengths it falls back to an unweighted edge-COUNT Jaccard, and the
      two km values are None. (The real OSRM run should request
      `annotations=nodes,distance` to get true length weighting.)
    * If either route has no node data, returns (None, None, None).
    """
    if not nodes_a or not nodes_b:
        return (None, None, None)

    ea, eb = _edges(nodes_a), _edges(nodes_b)

    if edge_lengths_a is not None and edge_lengths_b is not None:
        la, lb = {}, {}
        for e, L in zip(ea, edge_lengths_a):
            la[e] = la.get(e, 0.0) + L
        for e, L in zip(eb, edge_lengths_b):
            lb[e] = lb.get(e, 0.0) + L
        keys = set(la) | set(lb)
        shared = sum(min(la.get(k, 0.0), lb.get(k, 0.0)) for k in keys)
        union = sum(max(la.get(k, 0.0), lb.get(k, 0.0)) for k in keys)
        if union == 0:
            return (None, None, None)
        return (shared / union, shared / 1000.0, union / 1000.0)

    sa, sb = set(ea), set(eb)
    union = sa | sb
    if not union:
        return (None, None, None)
    return (len(sa & sb) / len(union), None, None)
