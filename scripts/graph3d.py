#!/usr/bin/env python3
"""Generate a 3D network visualization (Plotly) from graphify-out/graph.json.

Writes `docs/graph3d.html` by default. Samples top-N nodes by degree to keep
the interactive visualization responsive (default N=1000). Use `--all` to
render the full graph (may be slow/large).
"""
import json
import argparse
from pathlib import Path

import networkx as nx

def build_graph(json_path: Path):
    data = json_path.read_text(encoding="utf-8")
    js = json.loads(data)
    G = nx.Graph()
    id_to_label = {}
    for n in js.get("nodes", []):
        nid = n.get("id")
        label = n.get("label") or n.get("norm_label") or nid
        id_to_label[nid] = label
        G.add_node(nid, label=label)
    for l in js.get("links", []):
        src = l.get("source")
        tgt = l.get("target")
        if src is None or tgt is None:
            continue
        G.add_edge(src, tgt)
    return G, id_to_label


def make_3d_plot(G: nx.Graph, id_to_label: dict, out_html: Path):
    try:
        import plotly.graph_objs as go
        from plotly.offline import plot
    except Exception as e:
        raise RuntimeError("Plotly is required: pip install plotly") from e

    # 3D spring layout
    pos = nx.spring_layout(G, dim=3, seed=42)

    # nodes
    xs = []
    ys = []
    zs = []
    texts = []
    for n in G.nodes():
        x, y, z = pos[n]
        xs.append(x)
        ys.append(y)
        zs.append(z)
        texts.append(id_to_label.get(n, n))

    node_trace = go.Scatter3d(
        x=xs,
        y=ys,
        z=zs,
        mode='markers',
        marker=dict(size=3, color='blue', opacity=0.7),
        text=texts,
        hoverinfo='text'
    )

    # edges
    edge_x = []
    edge_y = []
    edge_z = []
    for u, v in G.edges():
        x0, y0, z0 = pos[u]
        x1, y1, z1 = pos[v]
        edge_x += [x0, x1, None]
        edge_y += [y0, y1, None]
        edge_z += [z0, z1, None]

    edge_trace = go.Scatter3d(
        x=edge_x,
        y=edge_y,
        z=edge_z,
        mode='lines',
        line=dict(width=1, color='gray'),
        hoverinfo='none'
    )

    layout = go.Layout(
        title=f'Project Graph — {G.number_of_nodes()} nodes, {G.number_of_edges()} edges',
        showlegend=False,
        scene=dict(
            xaxis=dict(showbackground=False),
            yaxis=dict(showbackground=False),
            zaxis=dict(showbackground=False),
        ),
        margin=dict(l=0, r=0, b=0, t=30)
    )

    fig = go.Figure(data=[edge_trace, node_trace], layout=layout)
    plot(fig, filename=str(out_html), auto_open=False)


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--graph', default='graphify-out/graph.json', help='Path to graph.json')
    p.add_argument('--out', default='docs/graph3d.html', help='Output HTML file')
    p.add_argument('--top', type=int, default=1000, help='Sample top-N nodes by degree (use --all to disable)')
    p.add_argument('--all', action='store_true', help='Render the full graph (may be slow)')
    args = p.parse_args()

    graph_path = Path(args.graph)
    if not graph_path.exists():
        raise SystemExit(f'graph file not found: {graph_path}')

    G, id_to_label = build_graph(graph_path)

    if not args.all and G.number_of_nodes() > args.top:
        # sample by degree
        deg = sorted(G.degree(), key=lambda x: x[1], reverse=True)
        selected = set([n for n, d in deg[: args.top]])
        sub = G.subgraph(selected).copy()
        G = sub

    out_html = Path(args.out)
    out_html.parent.mkdir(parents=True, exist_ok=True)
    make_3d_plot(G, id_to_label, out_html)
    print(f'Wrote {out_html} ({G.number_of_nodes()} nodes, {G.number_of_edges()} edges)')


if __name__ == '__main__':
    main()
