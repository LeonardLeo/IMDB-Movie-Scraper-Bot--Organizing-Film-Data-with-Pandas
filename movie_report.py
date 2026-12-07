"""Build a private, self-contained HTML report from a local film summary."""
import argparse
import html
from pathlib import Path
from movie_summary import summarise


def escape(value):
    return html.escape(str(value), quote=True)


def percentage(n, d):
    return f"{n/d:.1%}" if d else "—"


def bars(items):
    if not items:
        return '<p class="muted">No eligible observations.</p>'
    maximum = max(v for _, v in items) or 1
    return '<div class="bars">' + ''.join(
        f'<div class="bar"><span>{escape(k)}</span><div class="track" aria-hidden="true"><i style="width:{100*v/maximum:.2f}%"></i></div><strong>{v:,}</strong></div>'
        for k, v in items
    ) + '</div>'


def columns(items, label):
    """Zero-baseline categorical chart with a text equivalent for every value."""
    if not items or not any(v for _, v in items):
        return '<p class="muted">No eligible observations.</p>'
    maximum = max(v for _, v in items)
    cells = ''.join(
        f'<div class="column"><strong>{v:,}</strong><div class="column-track"><i style="height:{100*v/maximum:.2f}%;--value:{100*v/maximum:.2f}%"></i></div><span>{escape(k)}</span></div>'
        for k, v in items
    )
    return f'<div class="column-scroll" role="region" tabindex="0" aria-label="{escape(label)}"><div class="columns">{cells}</div></div>'


def annual_release_plot(items):
    """Plot observed yearly counts; missing years break the line."""
    points = sorted((int(year), int(count)) for year, count in items)
    if not points:
        return '<p class="muted">No known release years.</p>'
    low, high = points[0][0], points[-1][0]
    maximum = max(count for _, count in points) or 1
    left, top, width, height = 46, 18, 820, 180
    def x(year):
        return left + width * (year - low) / max(1, high - low) if high != low else left + width / 2
    def y(count):
        return top + height * (1 - count / maximum)
    elements = []
    ticks = sorted({0, maximum // 2, maximum})
    for tick in ticks:
        yy = y(tick)
        elements.append(f'<line x1="{left}" x2="{left+width}" y1="{yy:.2f}" y2="{yy:.2f}" class="year-grid"/><text x="{left-8}" y="{yy+4:.2f}" text-anchor="end">{tick:,}</text>')
    previous = None
    path = []
    for year, count in points:
        xx, yy = x(year), y(count)
        path.append(f'{"L" if previous is not None and year == previous+1 else "M"}{xx:.2f},{yy:.2f}')
        previous = year
        elements.append(f'<circle cx="{xx:.2f}" cy="{yy:.2f}" r="2.4" class="year-point"><title>{year}: {count:,} films</title></circle>')
    elements.insert(len(ticks), f'<path class="year-line" d="{" ".join(path)}"/>')
    step = max(1, (high-low+5)//6)
    for year in sorted(set([low, high, *range(low,high,step)])):
        elements.append(f'<text x="{x(year):.2f}" y="220" text-anchor="middle">{year}</text>')
    return '<div class="year-chart"><svg viewBox="0 0 880 236" role="img" aria-label="Annual releases in the local snapshot">' + ''.join(elements) + '</svg></div>'


def retention_chart(observations, rated):
    if not observations or not rated:
        return '<p class="muted">No rated films.</p>'
    cells = ''.join(
        f'<div class="bar"><span>{v["minimum_votes"]:,}+</span><div class="track" aria-hidden="true"><i style="width:{100*v["films"]/rated:.2f}%"></i></div><strong>{percentage(v["films"],rated)}</strong></div>'
        for v in observations
    )
    return '<div class="retention" aria-label="Share of rated films retained">' + cells + '</div>'


def table(headers, rows, caption):
    head = ''.join(f'<th scope="col">{escape(h)}</th>' for h in headers)
    body = ''.join('<tr><th scope="row">' + escape(r[0]) + '</th>' +
                   ''.join(f'<td>{escape(v)}</td>' for v in r[1:]) + '</tr>' for r in rows)
    if not body:
        body = f'<tr><td colspan="{len(headers)}">No eligible observations.</td></tr>'
    return f'<div class="table-wrap" role="region" tabindex="0" aria-label="{escape(caption)}"><table><caption class="sr">{escape(caption)}</caption><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>'


def cohort_plot(cohorts):
    """Display means on a fixed rating scale, never a truncated comparison axis."""
    points = []
    for cohort in cohorts:
        position = 100 * (cohort["mean"] - 1) / 9
        points.append(
            f'<div class="cohort-point" data-genre="{escape(cohort["genre"])}" data-count="{cohort["films"]}">'
            f'<span>{escape(cohort["decade"])}</span>'
            f'<div class="cohort-track" aria-hidden="true"><i style="left:{position:.3f}%"></i></div>'
            f'<strong>{cohort["mean"]:.2f}</strong><span class="cohort-n">n={cohort["films"]:,}</span></div>'
        )
    return ('<div class="cohort-chart" role="region" tabindex="0" aria-label="Mean rating across decades">'
            '<div class="cohort-axis" aria-hidden="true"><span></span><div><span>1</span><span>4</span><span>7</span><span>10</span></div><span>Mean</span><span>Films</span></div>'
            + ''.join(points) + '</div>')


def create_report(summary, path, *, synthetic=False):
    total = summary["movies"]
    rated = summary["rated_movies"]
    eligible = summary["movies_meeting_threshold"]
    threshold = summary["minimum_votes"]
    genre_counts = sorted(summary["genre_counts"].items(), key=lambda a: (-a[1], a[0]))
    decades = {}
    for year, n in summary["releases_by_year"].items():
        d = int(year)//10*10
        decades[d] = decades.get(d, 0) + n
    coverage = summary.get("genre_coverage", {})
    ratings = summary["genre_ratings"]
    genre_rows = []
    genre_stats = summary.get("genre_rating_statistics", {})
    for genre, count in genre_counts:
        score = ratings.get(genre, {})
        c = coverage.get(genre)
        genre_rows.append((genre, f"{count:,}", percentage(c["rated"], count) if c else "—",
                           f'{score.get("movies", 0):,}', f'{score["mean_rating"]:.3f}' if score else "—",
                           f'{genre_stats[genre]["sample_sd"]:.3f}' if genre in genre_stats and genre_stats[genre]["sample_sd"] is not None else "—"))
    decade_rows = [(d, f'{v["films"]:,}', percentage(v["rated"], v["films"]),
                    f'{v["eligible"]:,}') for d, v in summary.get("decade_coverage", {}).items()]
    missing = summary.get("missing_fields", {})
    missing_rows = [(k.capitalize(), f"{v:,}", percentage(v, total)) for k, v in missing.items()]
    genre_table = table(("Genre", "Films", "Rated", "Eligible", "Mean / 10", "Sample SD"), genre_rows, "All genre comparisons")
    decade_table = table(("Decade", "Films", "Rated", "Eligible"), decade_rows, "Release and rating coverage by decade")
    missing_table = table(("Field", "Missing", "Share"), missing_rows, "Missing data")
    sensitivity_rows = [(f'{v["minimum_votes"]:,}', f'{v["films"]:,}',
                         percentage(v["films"], rated),
                         f'{v["mean_rating"]:.3f}' if v["mean_rating"] is not None else "—")
                        for v in summary.get("vote_sensitivity", [])]
    retention = retention_chart(summary.get("vote_sensitivity", []), rated)
    sensitivity_table = table(("Minimum votes", "Films", "Share of rated", "Mean / 10"), sensitivity_rows, "Vote threshold sensitivity")
    cohorts = summary.get("genre_decade_ratings", [])
    cohort_rows = [(c["genre"], c["decade"], f'{c["films"]:,}', f'{c["mean"]:.3f}',
                    f'{c["sample_sd"]:.3f}' if c["sample_sd"] is not None else "—") for c in cohorts]
    cohort_table = table(("Genre", "Decade", "Eligible films", "Mean / 10", "Sample SD"), cohort_rows, "Genre by decade")
    cohort_genres = sorted({c["genre"] for c in cohorts})
    initial_genre = "Drama" if "Drama" in cohort_genres else (cohort_genres[0] if cohort_genres else "")
    cohort_options = ''.join(f'<option value="{escape(g)}"{" selected" if g == initial_genre else ""}>{escape(g)}</option>' for g in cohort_genres)
    cohort_chart = cohort_plot(cohorts)
    distribution = [(f'{i}–<{i+1}' if i < 10 else "10", summary.get("rating_distribution", {}).get(str(i), 0)) for i in range(1, 11)]
    overall = summary.get("eligible_rating_statistics", {})
    mean_label = f'{overall["mean"]:.2f}' if overall.get("mean") is not None else "—"
    sd_label = f'{overall["sample_sd"]:.2f}' if overall.get("sample_sd") is not None else "—"
    stamp = "Invented demonstration data" if synthetic else "Private snapshot"
    attribution = ("All film records in this demonstration are invented."
                   if synthetic else 'Information courtesy of IMDb (https://www.imdb.com). Used with permission.')
    document = f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Film catalogue analysis</title>
<style>
*{{box-sizing:border-box}}body{{margin:0;background:#f8f6f1;color:#24252a;font:15px/1.5 system-ui, sans-serif}}main{{max-width:1180px;margin:auto;padding:38px 38px 26px}}header{{border-top:5px solid #283654;border-bottom:1px solid #c8c5bd;padding:18px 0 24px;display:flex;justify-content:space-between;gap:24px;align-items:end}}h1{{font:normal clamp(34px,5vw,59px)/1.06 Georgia,serif;letter-spacing:-.035em;margin:8px 0 10px}}h2{{font:normal 24px/1.2 Georgia,serif;margin:0 0 8px}}p{{margin:8px 0}}.eyebrow{{font-size:11px;letter-spacing:.13em;font-weight:700;text-transform:uppercase;color:#50576a}}.stamp{{color:#50576a;font-size:12px;white-space:nowrap}}.muted{{font-size:13px;color:#555761}}.metrics{{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));border-bottom:1px solid #c8c5bd}}.metric{{padding:22px 18px 20px 0;min-width:0}}.metric+.metric{{border-left:1px solid #c8c5bd;padding-left:24px}}.metric strong{{font:normal clamp(26px,4vw,40px)/1.2 Georgia,serif;display:block;font-variant-numeric:tabular-nums}}.layout{{display:grid;grid-template-columns:1fr 1fr;gap:32px;margin:30px 0}}section{{min-width:0;border-top:2px solid #283654;padding-top:15px}}.bar{{display:grid;grid-template-columns:minmax(78px,1fr) minmax(35px,2fr) minmax(48px,auto);gap:8px;align-items:center;margin:8px 0;font-size:13px}}.bar span{{overflow-wrap:anywhere}}.bar strong{{text-align:right;font-variant-numeric:tabular-nums;font-weight:600}}.track{{background:#e7e4df;height:12px}}.track i{{display:block;background:#40577f;height:100%}}.bars{{max-height:340px;overflow:auto;padding-right:5px}}.table-wrap{{overflow:auto;max-height:365px;border-bottom:1px solid #c8c5bd}}table{{border-collapse:collapse;width:100%;font-size:13px;font-variant-numeric:tabular-nums}}th,td{{padding:10px 8px;text-align:right;border-bottom:1px solid #dedbd5;white-space:nowrap}}th:first-child,td:first-child{{text-align:left;white-space:normal}}tbody th{{font-weight:500}}thead th{{position:sticky;top:0;background:#efede7;font-weight:650}}:focus-visible{{outline:2px solid #283654;outline-offset:3px}}.sr{{position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0,0,0,0)}}footer{{margin:28px 0 0;color:#555761;font-size:12px;border-top:1px solid #c8c5bd;padding-top:16px}}@media(max-width:720px){{main{{padding:20px 16px}}header{{display:block}}.stamp{{display:block;margin-top:12px}}.metric{{padding:14px 8px 14px 0}}.metric+.metric{{padding-left:10px}}.metric strong{{font-size:25px}}.metric .muted{{font-size:11px}}.layout{{grid-template-columns:1fr;gap:23px;margin:23px 0}}}}@media print{{main{{max-width:none;padding:0}}.bars,.table-wrap{{max-height:none;overflow:visible}}thead th{{position:static}}section{{break-inside:auto}}tr{{break-inside:avoid}}}}
[hidden]{{display:none!important}}#views{{display:grid;grid-template-columns:repeat(5,1fr);border-bottom:1px solid #c8c5bd;margin:18px 0 22px}}#views button{{font:600 14px system-ui;color:#50576a;background:transparent;border:0;border-bottom:3px solid transparent;padding:12px 4px;cursor:pointer}}#views button[aria-pressed=true]{{color:#283654;border-bottom-color:#283654;background:#eeece6}}[data-panel]>.layout{{margin-top:0}}#genre-tools{{display:flex;align-items:center;gap:12px;flex-wrap:wrap;margin:16px 0}}#genre-search{{font:inherit;border:1px solid #a5a5a8;background:white;padding:8px 10px;min-width:0;max-width:100%}}#genre-count{{font-size:12px;color:#555761}}@media(max-width:720px){{#views button{{font-size:12px}}#genre-tools{{gap:8px}}#genre-search{{width:100%}}}}@media print{{#views,#genre-tools{{display:none!important}}[data-panel][hidden],tr[hidden]{{display:revert!important}}[data-panel]{{margin-bottom:20px}}}}

.column-scroll{{overflow-x:auto;padding:8px 0 6px}}.columns{{display:flex;gap:10px;align-items:stretch;min-width:max-content}}.column{{flex:1;min-width:54px;display:grid;grid-template-rows:24px 112px auto;align-items:end;text-align:center;font-size:12px;font-variant-numeric:tabular-nums}}.column strong{{font-size:12px;white-space:nowrap}}.column-track{{height:112px;border-bottom:1px solid #a5a5a8;display:flex;align-items:end;justify-content:center;background:repeating-linear-gradient(to top,#e7e4df 0,#e7e4df 1px,transparent 1px,transparent 28px)}}.column-track i{{display:block;width:62%;background:#40577f}}.column span{{align-self:start;padding-top:6px;white-space:nowrap}}.retention{{margin:14px 0 18px}}#genre-sort,#genre-min{{font:inherit;border:1px solid #a5a5a8;background:white;padding:8px;max-width:100%}}#genre-min{{width:100px}}#genre-empty{{padding:12px 0}}@media(max-width:720px){{.columns{{gap:7px}}.column{{min-width:49px}}#genre-tools label{{font-size:13px}}#genre-sort{{flex:1}}#genre-count{{flex-basis:100%}}}}@media(max-width:720px){{[aria-label="Release counts by decade"] .columns{{display:grid;min-width:0;gap:8px}}[aria-label="Release counts by decade"] .column{{grid-template-columns:42px minmax(0,1fr) 56px;grid-template-rows:20px;gap:8px;min-width:0;align-items:center;text-align:left}}[aria-label="Release counts by decade"] .column span{{grid-column:1;grid-row:1;padding-top:0;align-self:center}}[aria-label="Release counts by decade"] .column strong{{grid-column:3;grid-row:1;text-align:right}}[aria-label="Release counts by decade"] .column-track{{grid-column:2;grid-row:1;height:13px;background:#e7e4df;border:0;justify-content:start;align-items:stretch}}[aria-label="Release counts by decade"] .column-track i{{width:var(--value);height:100%!important}}}}@media print{{.column-scroll{{overflow:visible}}.column{{min-width:0}}}}
#cohort-tools{{display:flex;flex-wrap:wrap;align-items:center;gap:10px;margin:14px 0}}#cohort-tools select,#cohort-tools input{{font:inherit;background:white;border:1px solid #a5a5a8;padding:8px;max-width:100%}}#cohort-min{{width:105px}}#cohort-count{{font-size:12px;color:#555761}}.statline{{display:flex;flex-wrap:wrap;gap:18px;margin:14px 0 18px;font-size:13px}}.statline strong{{font:normal 25px Georgia,serif;color:#283654;display:block}}.rating-distribution{{margin:22px 0 28px}}@media(max-width:720px){{#cohort-tools label{{font-size:13px}}#cohort-tools select{{flex:1}}#cohort-count{{flex-basis:100%}}.rating-distribution .bars{{max-height:none}}}}@media print{{#cohort-tools{{display:none!important}}}}
#cohort-visual{{margin:18px 0 26px}}.cohort-chart{{max-height:350px;overflow:auto;padding-right:6px}}.cohort-point,.cohort-axis{{display:grid;grid-template-columns:70px minmax(0,1fr) 58px 75px;gap:12px;align-items:center;padding:7px 0;font-size:13px;font-variant-numeric:tabular-nums}}.cohort-axis{{color:#555761;font-size:11px;position:sticky;top:0;background:#f8f6f1;z-index:1}}.cohort-axis>div{{display:flex;justify-content:space-between}}.cohort-point>strong{{text-align:right;color:#283654}}.cohort-n{{text-align:right;color:#555761}}.cohort-track{{position:relative;height:20px;border-bottom:1px solid #c8c5bd;background:repeating-linear-gradient(to right,#dedbd5 0,#dedbd5 1px,transparent 1px,transparent calc(100% / 3))}}.cohort-track i{{position:absolute;width:11px;height:11px;border:2px solid #f8f6f1;background:#40577f;border-radius:50%;top:4px;transform:translateX(-50%);box-shadow:0 0 0 1px #40577f}}@media(max-width:720px){{#views{{grid-template-columns:repeat(3,1fr)}}.cohort-point,.cohort-axis{{grid-template-columns:49px minmax(0,1fr) 37px 52px;gap:8px;font-size:12px}}.cohort-axis{{font-size:10px}}}}@media print{{#cohort-visual{{display:none!important}}}}
@media(max-width:720px){{#views{{grid-template-columns:repeat(5,minmax(0,1fr))}}#views button{{font-size:11px;min-width:0;padding:10px 2px;overflow-wrap:anywhere}}#genre-tools,#cohort-tools{{display:grid;grid-template-columns:minmax(90px,auto) minmax(0,1fr);gap:8px;align-items:center}}#genre-tools input,#genre-tools select,#cohort-tools input,#cohort-tools select{{width:100%;min-width:0}}#genre-tools label,#cohort-tools label{{font-size:12px}}#genre-count,#cohort-count{{grid-column:1/-1}}[aria-label="All genre comparisons"] table,[aria-label="Genre by decade"] table{{table-layout:fixed;width:100%}}[aria-label="All genre comparisons"] th,[aria-label="All genre comparisons"] td,[aria-label="Genre by decade"] th,[aria-label="Genre by decade"] td{{white-space:normal;overflow-wrap:anywhere;font-size:11px;padding:9px 3px;vertical-align:top}}[aria-label="All genre comparisons"] th:first-child{{width:22%}}[aria-label="Genre by decade"] th:first-child{{width:24%}}}}@media(max-width:350px){{#views{{grid-template-columns:repeat(3,minmax(0,1fr))}}}}

/* Catalogue index: reference-led composition, not a dashboard skin. */
:root{{--ink:#252a33;--secondary:#565d69;--paper:#fcfcfa;--rule:#d6d9df;--accent:#835b2b;--chart:#536c91;--pale:#e8ecf1}}
body{{background:var(--paper);color:var(--ink);font:15px/1.55 system-ui,sans-serif}}
main{{max-width:1320px;padding:0 40px 32px}}
header{{border:0;border-bottom:1px solid var(--ink);padding:22px 0;align-items:start}}
h1{{font:normal clamp(36px,5.5vw,72px)/.98 Georgia,serif;letter-spacing:-.06em;margin:8px 0 12px;max-width:750px}}
header p{{margin:0;color:var(--secondary);max-width:58ch}}
.eyebrow{{font:600 11px/1.4 ui-monospace,monospace;letter-spacing:.12em;color:var(--accent)}}
.stamp{{font:600 12px/1.5 ui-monospace,monospace;color:var(--secondary);white-space:normal;max-width:240px;text-align:right;padding:5px 0 0}}
#views{{display:flex;flex-wrap:wrap;gap:24px;margin:0;border-bottom:1px solid var(--rule)}}
#views button{{font:500 13px system-ui;color:var(--secondary);padding:13px 0;border-bottom:2px solid transparent;background:transparent}}
#views button[aria-pressed=true]{{color:var(--accent);border-bottom-color:var(--accent);background:transparent;font-weight:700}}
.metrics{{display:flex;flex-wrap:wrap;gap:0;border-bottom:1px solid var(--rule);margin-bottom:24px}}
.metric{{flex:1;min-width:0;padding:18px 18px 16px 0}}.metric+.metric{{border-left:0;padding-left:18px}}
.metric strong{{font:650 clamp(25px,3.3vw,40px)/1.1 system-ui,sans-serif;letter-spacing:-.055em;color:var(--ink)}}
.muted,.stamp,#genre-count,#cohort-count,.cohort-n{{color:var(--secondary)}}
h2{{font:650 20px/1.2 system-ui,sans-serif;letter-spacing:-.035em;margin:0 0 7px}}
section{{border:0;border-top:1px solid var(--rule);padding:19px 0 0;min-width:0}}
.archive-feature{{display:grid;grid-template-columns:minmax(0,2fr) minmax(220px,.9fr);gap:34px;margin:0 0 28px;align-items:start}}
.archive-feature>section:first-child{{border-top:0;padding-top:0}}
.archive-feature>aside{{border-left:1px solid var(--rule);padding-left:28px;min-width:0}}
.archive-feature>aside h2{{font:normal 25px/1.12 Georgia,serif;letter-spacing:-.035em;margin:0 0 12px}}
.archive-feature>aside p{{font-size:14px;color:var(--secondary);margin:10px 0}}
.archive-index{{font:600 11px ui-monospace,monospace;letter-spacing:.05em;color:var(--accent);display:block;margin:0 0 12px}}
.year-chart{{width:100%;margin:14px 0 0}}
.year-chart svg{{display:block;width:100%;height:auto;overflow:visible}}
.year-chart text{{font:11px ui-monospace,monospace;fill:var(--secondary)}}
.year-grid{{stroke:var(--rule);stroke-width:1}}
.year-line{{fill:none;stroke:var(--chart);stroke-width:2.1;stroke-linecap:round;stroke-linejoin:round}}
.year-point{{fill:var(--chart)}}
.layout{{gap:30px;margin:24px 0}}
.track{{height:8px;background:var(--pale)}}.track i,.column-track i{{background:var(--chart)}}
.column-track{{background:repeating-linear-gradient(to top,var(--rule) 0,var(--rule) 1px,transparent 1px,transparent 28px);border-color:var(--rule)}}
.column strong{{font:600 12px ui-monospace,monospace}}.column span{{color:var(--secondary)}}
.bar strong{{font:600 12px ui-monospace,monospace}}.bar{{margin:9px 0}}
thead th{{background:#eef0f3;color:var(--secondary)}}th,td,.table-wrap{{border-color:var(--rule)}}
.cohort-axis{{background:var(--paper);color:var(--secondary)}}.cohort-point>strong{{color:var(--accent)}}
.cohort-track{{background:repeating-linear-gradient(to right,var(--rule) 0,var(--rule) 1px,transparent 1px,transparent calc(100% / 3));border-color:var(--rule)}}
.cohort-track i{{background:var(--accent);border-color:var(--paper);box-shadow:0 0 0 1px var(--accent)}}
.statline strong{{font:650 25px system-ui,sans-serif;color:var(--ink)}}
#genre-search,#genre-sort,#genre-min,#cohort-tools select,#cohort-tools input{{border:1px solid #a9b0bb;background:var(--paper);color:var(--ink)}}
:focus-visible{{outline-color:var(--accent)}}
footer{{border-color:var(--rule);color:var(--secondary)}}
@media(max-width:900px){{main{{padding:0 24px 24px}}.archive-feature{{grid-template-columns:minmax(0,1.6fr) minmax(180px,.8fr);gap:22px}}.archive-feature>aside{{padding-left:18px}}.layout{{gap:22px}}}}
@media(max-width:720px){{main{{padding:0 16px 20px}}header{{padding:18px 0 15px}}header h1{{font-size:41px}}header p{{font-size:13px}}.stamp{{text-align:left;padding:0;font-size:10px}}#views{{gap:0;justify-content:space-between}}#views button{{font-size:11px;padding:11px 0}}.metrics{{margin-bottom:20px}}.metric{{padding:14px 5px 12px 0}}.metric+.metric{{padding-left:8px}}.metric strong{{font-size:24px}}.metric .muted{{font-size:10px}}.archive-feature{{grid-template-columns:1fr;gap:12px;margin-bottom:18px}}.archive-feature>aside{{border-left:0;border-top:1px solid var(--rule);padding:14px 0 0}}.archive-feature>aside h2{{font-size:21px}}.year-chart svg{{min-height:105px}}.year-chart text{{font-size:16px}}.layout{{grid-template-columns:1fr;gap:18px;margin:18px 0}}section{{padding-top:15px}}h2{{font-size:18px}}.column-track{{background:var(--pale)}}}}
@media(max-width:350px){{#views{{flex-wrap:wrap;gap:0 10px}}.metric strong{{font-size:21px}}}}
@media print{{main{{padding:0;max-width:none}}.archive-feature{{grid-template-columns:2fr 1fr}}.year-chart{{break-inside:avoid}}}}

</style></head><body><main>
<header><div><span class="eyebrow">Film archive / Catalogue statistics</span><h1>Film catalogue analysis</h1><p>Release patterns, genre composition and ratings from a local dataset.</p></div><span class="stamp">{stamp} · {threshold:,}+ vote threshold</span></header>
<nav id="views" aria-label="Report views" hidden><button type="button" data-view="overview" aria-pressed="true">Overview</button><button type="button" data-view="genres" aria-pressed="false">Genres</button><button type="button" data-view="cohorts" aria-pressed="false">Cohorts</button><button type="button" data-view="ratings" aria-pressed="false">Ratings</button><button type="button" data-view="quality" aria-pressed="false">Data quality</button></nav>
<div class="metrics"><div class="metric"><span class="muted">Films</span><strong>{total:,}</strong></div><div class="metric"><span class="muted">Rating coverage</span><strong>{percentage(rated,total)}</strong><span class="muted">{rated:,} rated</span></div><div class="metric"><span class="muted">At least {threshold:,} votes</span><strong>{eligible:,}</strong><span class="muted">{percentage(eligible,total)} of all films</span></div></div>

<div data-panel="overview"><div class="archive-feature"><section><span class="archive-index">01 / RELEASE RECORD</span><h2>Films by year of release</h2><p class="muted">Known release years in this local snapshot. Gaps in the record are not interpolated.</p>{annual_release_plot(summary["releases_by_year"].items())}</section><aside><span class="archive-index">READING THE CATALOGUE</span><h2>What the catalogue records</h2><p>Release counts describe the titles included in the local snapshot, not the total output of the film industry.</p><p>Use the genre and ratings views to compare coverage and viewer participation.</p></aside></div><div class="layout"><section><h2>Release history</h2><p class="muted">Known release years grouped by decade. The latest decade may be incomplete.</p>{columns(sorted(decades.items()), "Release counts by decade")}</section><section><h2>Genre composition</h2><p class="muted">A film may belong to more than one genre.</p>{bars(genre_counts[:10])}<p class="muted">Ten most frequent genres; the Genres view contains every entry.</p></section></div><section><h2>Runtime distribution</h2><p class="muted">Minutes; films without a recorded runtime are excluded.</p>{columns(list(summary.get("runtime_bands", {}).items()), "Runtime bands")}</section></div>
<div data-panel="genres"><section><h2>Ratings by genre</h2><p class="muted">Compare every genre. Ratings are title-weighted means for films meeting the vote threshold; sample SD describes dispersion across film-level average ratings. A dash indicates insufficient observations.</p><div id="genre-tools" hidden><label for="genre-search">Find a genre</label> <input id="genre-search" type="search" placeholder="Search by name" autocomplete="off"><label for="genre-sort">Order by</label><select id="genre-sort"><option value="1">Film count</option><option value="2">Rating coverage</option><option value="3">Eligible films</option><option value="4">Mean rating</option><option value="5">Rating dispersion</option><option value="0">Genre name</option></select><label for="genre-min">Minimum eligible films</label><input id="genre-min" type="number" min="0" step="1" value="0"><span id="genre-count" role="status"></span></div>{genre_table}<p id="genre-empty" hidden class="muted">No genres match these filters.</p></section></div><div data-panel="cohorts"><section><h2>Genre ratings across decades</h2><p class="muted">Compare films within the same genre across release decades. Films can appear in multiple genres. Small cohorts are descriptive only; the sample SD is not a confidence interval.</p><div id="cohort-tools" hidden><label for="cohort-genre">Genre</label><select id="cohort-genre"><option value="">All genres</option>{cohort_options}</select><label for="cohort-min">Minimum films</label><input id="cohort-min" type="number" min="1" step="1" value="1"><span id="cohort-count" role="status"></span></div><div id="cohort-visual" hidden><p class="muted">Mean ratings on the full 1–10 scale. Select a genre to see its decade profile.</p>{cohort_chart}</div>{cohort_table}<p id="cohort-empty" hidden class="muted">No cohorts match these filters.</p></section></div>
<div data-panel="ratings"><div class="layout"><section><h2>Coverage by decade</h2><p class="muted">Rated share and threshold eligibility help distinguish catalogue coverage from viewer participation.</p>{decade_table}</section><section><h2>Vote threshold sensitivity</h2><p class="muted">Each row applies a different minimum vote count to the same catalogue. Means weight films equally; a higher cutoff does not remove selection bias.</p>{retention}<p class="muted">Share of rated films retained at each cutoff. The table also reports the title-weighted mean.</p>{sensitivity_table}</section></div><section class="rating-distribution"><h2>Distribution of film ratings</h2><p class="muted">Films meeting the selected vote threshold. Each bar counts film-level average ratings in a one-point interval; 10 is a separate category.</p><div class="statline"><div><span class="muted">Mean rating / 10</span><strong>{mean_label}</strong></div><div><span class="muted">Sample SD</span><strong>{sd_label}</strong></div><div><span class="muted">Eligible films</span><strong>{eligible:,}</strong></div></div><div role="region" aria-label="Eligible film rating distribution">{bars(distribution) if eligible else '<p class="muted">No eligible observations.</p>'}</div></section></div>
<div data-panel="quality"><section><h2>Data completeness</h2>{missing_table}</section></div>
<footer><p>{escape(attribution)}</p><p>Local use only. Ratings reflect participating voters, not all viewers. Do not redistribute IMDb-derived outputs.</p></footer></main><script type="text/javascript">
const nav=document.getElementById("views");
const panels=[...document.querySelectorAll("[data-panel]")];
const buttons=[...nav.querySelectorAll("button")];
function show(view) {{
    panels.forEach(panel=>panel.hidden=panel.dataset.panel!==view);
    buttons.forEach(button=>button.setAttribute("aria-pressed",String(button.dataset.view===view)));
}}
buttons.forEach(button=>button.addEventListener("click",()=>show(button.dataset.view)));
nav.hidden=false;show("overview");
const search=document.getElementById("genre-search");
const rows=[...document.querySelectorAll('[aria-label="All genre comparisons"] tbody tr')].filter(row=>row.querySelector("th"));
const status=document.getElementById("genre-count");
const sort=document.getElementById("genre-sort");
const minimum=document.getElementById("genre-min");
const empty=document.getElementById("genre-empty");
const body=document.querySelector('[aria-label="All genre comparisons"] tbody');
function value(row, col) {{
    const text=row.cells[col].textContent.trim();
    if(col===0)return text.toLowerCase();
    if(text==="—")return null;
    return Number(text.replace(/[,%]/g,""));
}}
function filter() {{
    const query=search.value.trim().toLowerCase();
    const min=Math.max(0,Math.ceil(Number(minimum.value)||0));
    const col=Number(sort.value);
    const ordered=[...rows].sort((a,b)=>{{
        const x=value(a,col),y=value(b,col);
        if(x===null&&y!==null)return 1;
        if(y===null&&x!==null)return -1;
        const result=col===0?x.localeCompare(y):(x===null?0:y-x);
        return result||value(a,0).localeCompare(value(b,0));
    }});
    let count=0;
    ordered.forEach(row=>{{
        row.hidden=!value(row,0).includes(query)||(value(row,3)||0)<min;
        if(!row.hidden)count++;
        body.appendChild(row);
    }});
    empty.hidden=count!==0;
    status.textContent=count+" of "+rows.length+" genres";
    body.closest(".table-wrap").scrollTop=0;
}}
document.getElementById("genre-tools").hidden=false;
search.addEventListener("input",filter);
sort.addEventListener("change",filter);
minimum.addEventListener("input",filter);
filter();
const cohortGenre=document.getElementById("cohort-genre");
const cohortMin=document.getElementById("cohort-min");
const cohortRows=[...document.querySelectorAll('[aria-label="Genre by decade"] tbody tr')].filter(row=>row.querySelector("th"));
const cohortStatus=document.getElementById("cohort-count");
const cohortVisual=document.getElementById("cohort-visual");
const cohortPoints=[...cohortVisual.querySelectorAll(".cohort-point")];
function filterCohorts() {{
    const min=Math.max(1,Math.ceil(Number(cohortMin.value)||1));
    let count=0;
    cohortRows.forEach(row=>{{
        row.hidden=(cohortGenre.value!==""&&row.cells[0].textContent!==cohortGenre.value)||value(row,2)<min;
        if(!row.hidden)count++;
    }});
    cohortStatus.textContent=count+" of "+cohortRows.length+" cohorts";
    cohortVisual.hidden=cohortGenre.value===""||count===0;
    cohortPoints.forEach(point=>point.hidden=point.dataset.genre!==cohortGenre.value||Number(point.dataset.count)<min);
    document.getElementById("cohort-empty").hidden=count!==0;
    document.querySelector('[aria-label="Genre by decade"]').scrollTop=0;
}}
document.getElementById("cohort-tools").hidden=false;
cohortGenre.addEventListener("change",filterCohorts);
cohortMin.addEventListener("input",filterCohorts);
filterCohorts();
</script></body></html>"""
    with Path(path).open("x", encoding="utf-8") as stream:
        stream.write(document)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("movies", type=Path)
    parser.add_argument("--min-votes", type=int, default=100)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    create_report(summarise(args.movies, args.min_votes), args.output)
