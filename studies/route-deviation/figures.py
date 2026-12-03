import argparse
import csv
import json
from pathlib import Path

import matplotlib.pyplot as plt

from schema import COLUMNS, NOISE_FLOOR_COLUMNS


COLORS = [
    "#0072B2",
    "#D55E00",
    "#009E73",
    "#E69F00",
    "#CC79A7",
]


# -------------------- DATA LOADING --------------------


def load_csv(path, columns):
    """Load a CSV and validate its schema."""
    with open(path, encoding="utf-8", newline="") as file:
        reader = csv.DictReader(file)

        if reader.fieldnames != columns:
            raise ValueError(f"Invalid CSV schema: {path}")

        return list(reader)


def load_results(results_csv):
    """Load valid, non-excluded study results."""
    rows = load_csv(results_csv, COLUMNS)

    return [
        row for row in rows
        if row["status"] == "ok"
        and row["excluded"] == "false"
    ]


def load_stats(stats_json):
    """Load statistical results if available."""
    if not Path(stats_json).exists():
        return {}

    with open(stats_json, encoding="utf-8") as file:
        return json.load(file)


# -------------------- SHARED STYLE --------------------


def configure_style():
    """Configure consistent styling for all figures."""
    plt.rcParams.update({
        "font.family": "sans-serif",
        "font.size": 11,
        "axes.titlesize": 14,
        "axes.labelsize": 12,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.grid": True,
        "grid.alpha": 0.2,
        "figure.dpi": 300,
        "savefig.dpi": 300,
        "svg.fonttype": "none",
    })


def save_figure(fig, name, output_dir):
    """Save a figure as both PNG and SVG."""
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    for extension in ["png", "svg"]:
        path = output_dir / f"{name}.{extension}"

        fig.savefig(
            path,
            dpi=300,
            bbox_inches="tight",
        )

        print(f"Saved {path}")

    plt.close(fig)


# -------------------- PANEL A --------------------


def make_panel_a(rows, noise_rows, output_dir):
    """Plot route deviation distributions by stop count."""
    rows = [row for row in rows if row["pair"] == "E-D"]

    stop_counts = sorted({
        int(row["n"]) for row in rows
    })

    fig, axes = plt.subplots(1, 2, figsize=(10, 5))

    metrics = [
        (
            "kendall_tau_norm",
            "kendall_tau_self",
            "Normalized Kendall Tau",
        ),
        (
            "segment_jaccard",
            "segment_jaccard_self",
            "Segment Jaccard Similarity",
        ),
    ]

    for ax, (metric, noise_metric, title) in zip(
        axes, metrics
    ):
        groups = []
        positions = []

        for n in stop_counts:
            values = [
                float(row[metric])
                for row in rows
                if int(row["n"]) == n
                and row[metric] != ""
            ]

            if values:
                groups.append(values)
                positions.append(n)

        if groups:
            ax.boxplot(
                groups,
                positions=positions,
                widths=0.6,
                patch_artist=True,
                boxprops={
                    "facecolor": COLORS[0],
                    "alpha": 0.4,
                },
                medianprops={"color": "black"},
            )
        else:
            ax.text(
                0.5,
                0.5,
                "Road geometry unavailable\nin fixture data" if metric == "segment_jaccard" else "Data not available",
                transform=ax.transAxes,
                ha="center",
                va="center",
            )

        # Shade the observed noise-floor range.
        noise_values = [
            float(row[noise_metric])
            for row in noise_rows
            if row[noise_metric] != ""
        ]

        if noise_values:
            low = min(noise_values)
            high = max(noise_values)

            if low == high:
                ax.axhline(
                    low,
                    color="gray",
                    linestyle="--",
                    label="Noise floor",
                )
            else:
                ax.axhspan(
                    low,
                    high,
                    color="gray",
                    alpha=0.2,
                    label="Noise floor",
                )

            ax.legend()

        ax.set_title(title)
        ax.set_xlabel("Number of stops")
        ax.set_ylabel(title)
        ax.set_xticks(stop_counts)
        if stop_counts:
            ax.set_xlim(min(stop_counts) - 0.5, max(stop_counts) + 0.5)
        ax.set_ylim(-0.05, 1.05)

    fig.suptitle("Route Deviation by Stop Count (E-D)")
    fig.tight_layout()

    save_figure(fig, "panel_a", output_dir)


# -------------------- PANEL B --------------------


def make_panel_b(rows, output_dir):
    """Plot distance change against CO2 change."""
    rows = [
        row for row in rows
        if row["pair"] == "E-D"
        and row["d_distance_pct"] != ""
        and row["d_co2_pct"] != ""
    ]

    fig, ax = plt.subplots(figsize=(8, 6))

    sampling_methods = sorted({
        row["sampling"] for row in rows
    })

    for i, sampling in enumerate(sampling_methods):
        group = [
            row for row in rows
            if row["sampling"] == sampling
        ]

        x = [
            float(row["d_distance_pct"])
            for row in group
        ]

        y = [
            float(row["d_co2_pct"])
            for row in group
        ]

        ax.scatter(
            x,
            y,
            color=COLORS[i % len(COLORS)],
            label=sampling.capitalize(),
            alpha=0.8,
            s=45,
        )

    # Separate the different outcome regions.
    ax.axhline(0, color="gray", linestyle="--")
    ax.axvline(0, color="gray", linestyle="--")

    ax.set_title(f"Emissions Savings vs. Distance Change (E-D, n={len(rows)})")
    ax.set_xlabel("Change in Distance (%)")
    ax.set_ylabel("Change in CO₂ Emissions (%)")

    # Label regions using the existing classifications.
    for category in ["free_win", "tradeoff", "no_gain"]:
        group = [
            row for row in rows
            if row["detour_type"] == category
        ]

        if not group:
            continue

        x = [
            float(row["d_distance_pct"])
            for row in group
        ]

        y = [
            float(row["d_co2_pct"])
            for row in group
        ]

        ax.annotate(
            f"{category.replace('_', ' ').title()} (n={len(group)})",
            (sum(x) / len(x), sum(y) / len(y)),
            xytext=(-8, 8) if category == "tradeoff" else (8, 8),
            ha="right" if category == "tradeoff" else "left",
            textcoords="offset points",
            fontsize=10,
        )

    if sampling_methods:
        ax.legend(title="Sampling")

    fig.tight_layout()

    save_figure(fig, "panel_b", output_dir)


# -------------------- HEADLINE TABLE --------------------


def format_stat(metric, percentage=False):
    """Format a median and its 95% confidence interval."""
    median = metric.get("median")
    ci = metric.get("ci95")

    if median is None or not ci or len(ci) != 2:
        return "N/A"

    low, high = ci
    suffix = "%" if percentage else ""
    precision = 2 if percentage else 3

    return (
        f"{median:.{precision}f}{suffix}\n"
        f"[{low:.{precision}f}, "
        f"{high:.{precision}f}]{suffix}"
    )


def make_headline_table(stats, output_dir):
    """Create a table of medians and confidence intervals."""
    fig, ax = plt.subplots(figsize=(8, 4))

    ax.axis("off")

    metrics = [
        ("CO₂ Change", "co2_pct", True),
        ("Distance Change", "distance_pct", True),
        ("Duration Change", "duration_pct", True),
        ("Kendall Tau", "kendall_tau_norm", False),
    ]

    pairs = stats.get("pairs", {})
    table_data = []

    for label, key, percentage in metrics:
        row = [label]

        for pair in ["E-D", "E-T"]:
            metric = pairs.get(pair, {}).get(key, {})
            row.append(format_stat(metric, percentage))

        table_data.append(row)

    table = ax.table(
        cellText=table_data,
        colLabels=[
            "Metric",
            "Eco vs. Distance",
            "Eco vs. Time",
        ],
        cellLoc="center",
        loc="center",
        colWidths=[0.34, 0.33, 0.33],
    )

    table.auto_set_font_size(False)
    table.set_fontsize(11)
    table.scale(1, 2.8)

    for (row, col), cell in table.get_celld().items():
        cell.set_edgecolor("#CCCCCC")

        if row == 0:
            cell.set_facecolor(COLORS[0])
            cell.set_text_props(
                color="white",
                weight="bold",
            )
        elif row % 2 == 0:
            cell.set_facecolor("#F2F2F2")

    ax.set_title(
        "Median Route Differences (95% CI)",
        pad=15,
    )

    fig.tight_layout()

    save_figure(fig, "headline_table", output_dir)


# -------------------- HERO MAP --------------------


def make_hero_map(rows, output_dir):
    """Draw a schematic of eco and distance stop orders."""
    import math

    candidates = [
        row for row in rows
        if row["pair"] == "E-D"
        and row["order_a"]
        and row["order_b"]
        and row["kendall_tau_norm"] != ""
    ]

    fig, ax = plt.subplots(figsize=(8, 7))

    if not candidates:
        ax.text(
            0.5,
            0.5,
            "Route data not available",
            transform=ax.transAxes,
            ha="center",
        )

        ax.axis("off")
        save_figure(fig, "hero_map", output_dir)
        return

    # Select the instance with the greatest ordering deviation.
    row = max(
        candidates,
        key=lambda row: float(row["kendall_tau_norm"]),
    )

    eco_order = json.loads(row["order_a"])
    distance_order = json.loads(row["order_b"])

    stops = sorted(set(eco_order + distance_order))
    n = len(stops)

    # Arrange stops around a circle as placeholder coordinates.
    coordinates = {
        stop: (
            math.cos(2 * math.pi * i / n),
            math.sin(2 * math.pi * i / n),
        )
        for i, stop in enumerate(stops)
    }

    eco_edges = set(zip(eco_order, eco_order[1:]))
    distance_edges = set(
        zip(distance_order, distance_order[1:])
    )

    shared_edges = eco_edges & distance_edges

    def draw_edge(edge, color, linestyle, width, alpha=1):
        start, end = edge

        x = [
            coordinates[start][0],
            coordinates[end][0],
        ]

        y = [
            coordinates[start][1],
            coordinates[end][1],
        ]

        ax.plot(
            x,
            y,
            color=color,
            linestyle=linestyle,
            linewidth=width,
            alpha=alpha,
        )

    # Shared segments.
    for edge in shared_edges:
        draw_edge(edge, "gray", "-", 2, 0.5)

    # Segments unique to each route.
    for edge in eco_edges - shared_edges:
        draw_edge(edge, COLORS[0], "-", 2.5)

    for edge in distance_edges - shared_edges:
        draw_edge(edge, COLORS[1], "--", 2.5)

    # Draw and label stops.
    for stop, (x, y) in coordinates.items():
        ax.scatter(
            x,
            y,
            color="white",
            edgecolor="black",
            s=250,
            zorder=5,
        )

        ax.text(
            x,
            y,
            str(stop),
            ha="center",
            va="center",
            zorder=6,
        )

    # Legend entries.
    ax.plot([], [], color=COLORS[0], label="Eco")
    ax.plot(
        [], [],
        color=COLORS[1],
        linestyle="--",
        label="Shortest Distance",
    )
    ax.plot([], [], color="gray", label="Shared")

    ax.legend()
    ax.set_aspect("equal")
    ax.axis("off")

    ax.set_title(
        f"Route Deviation: {row['instance_id']}\n"
        "Schematic — not actual road geometry"
    )

    fig.tight_layout()

    save_figure(fig, "hero_map", output_dir)


# -------------------- ENTRY POINT --------------------


def make_all(results_csv, stats_json):
    """Generate all four poster figures."""
    configure_style()

    results_csv = Path(results_csv)
    output_dir = results_csv.parent / "figures"

    noise_csv = results_csv.with_name(
        f"{results_csv.stem}_noise_floor.csv"
    )

    rows = load_results(results_csv)
    stats = load_stats(stats_json)

    noise_rows = (
        load_csv(noise_csv, NOISE_FLOOR_COLUMNS)
        if noise_csv.exists()
        else []
    )

    make_panel_a(rows, noise_rows, output_dir)
    make_panel_b(rows, output_dir)
    make_headline_table(stats, output_dir)
    make_hero_map(rows, output_dir)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Generate route-deviation study figures."
    )

    parser.add_argument(
        "--source",
        required=True,
        help="Path to the results CSV",
    )

    parser.add_argument(
        "--stats",
        help="Path to the statistics JSON",
    )

    args = parser.parse_args()

    source = Path(args.source)

    stats_json = args.stats or source.with_name(
        f"{source.stem}_stats.json"
    )

    make_all(source, stats_json)