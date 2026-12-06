"""Build a private, self-contained HTML report from a local film summary."""
import argparse,json,html,math
from pathlib import Path
from movie_summary import summarise

def escape(value):return html.escape(str(value),quote=True)

def bars(items,maximum=None,fmt=str):
    if not items:return '<p class="muted">No eligible observations.</p>'
    maximum=maximum or max(v for _,v in items) or 1
    return '<div class="bars">'+''.join(
        f'<div class="bar"><span>{escape(k)}</span><div class="track"><i style="width:{max(0,min(100,100*v/maximum)):.2f}%"></i></div><strong>{escape(fmt(v))}</strong></div>'
        for k,v in items)+'</div>'

def create_report(summary,path):
    genres=sorted(summary["genre_counts"].items(),key=lambda a:(-a[1],a[0]))[:12]
    decades={}
    for year,n in summary["releases_by_year"].items():
        d=int(year)//10*10
        decades[d]=decades.get(d,0)+n
    rated=sorted(summary["genre_ratings"].items(),key=lambda a:(-a[1]["movies"],a[0]))[:12]
    total=summary["movies"]; coverage=summary["rated_movies"]/total if total else 0
    rows=''.join(f'<tr><td>{escape(k)}</td><td>{v["movies"]:,}</td><td>{v["mean_rating"]:.3f}</td></tr>' for k,v in rated)
    document=f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Film catalogue analysis</title><style>
    *{{box-sizing:border-box}}body{{margin:0;background:#f5f4ef;color:#223b35;font:15px/1.55 Arial,sans-serif}}main{{max-width:1100px;margin:auto;padding:32px}}header{{background:#213e35;color:white;padding:30px;border-radius:14px;margin-bottom:18px}}h1{{font:normal 38px Georgia,serif;margin:8px 0}}h2{{font-size:20px;margin:0 0 14px}}.eyebrow{{font-size:11px;letter-spacing:.14em;font-weight:bold}}.metrics,.layout{{display:grid;gap:14px;grid-template-columns:repeat(3,minmax(0,1fr))}}.layout{{grid-template-columns:repeat(2,minmax(0,1fr));margin:16px 0}}section,.metric{{background:white;border:1px solid #dde4dc;padding:20px;border-radius:12px;min-width:0}}.metric strong{{font-size:30px;display:block}}.muted{{font-size:13px;color:#60746a}}.bar{{display:grid;grid-template-columns:minmax(90px,1fr) minmax(40px,2fr) 62px;gap:8px;align-items:center;margin:10px 0;font-size:12px}}.bar span{{overflow-wrap:anywhere}}.bar strong{{text-align:right}}.track{{background:#e2e9e1;height:16px;border-radius:3px}}.track i{{display:block;background:#2d7966;height:100%;border-radius:3px}}table{{border-collapse:collapse;width:100%;font-size:14px}}th,td{{padding:10px;text-align:left;border-bottom:1px solid #e2e9e1}}th{{background:#eef2ed}}footer{{margin:20px 0;color:#60746a;font-size:12px}}@media(max-width:700px){{main{{padding:13px}}.metrics,.layout{{grid-template-columns:1fr}}header{{padding:23px}}h1{{font-size:30px}}}}
    </style></head><body><main><header><span class="eyebrow">LOCAL ANALYTICAL REPORT</span><h1>Film catalogue analysis</h1><p>Release patterns, genre coverage and rating comparisons from a locally supplied snapshot.</p></header>
    <div class="metrics"><div class="metric"><span class="muted">Films</span><strong>{total:,}</strong></div><div class="metric"><span class="muted">Rating coverage</span><strong>{coverage:.1%}</strong></div><div class="metric"><span class="muted">At least {summary["minimum_votes"]:,} votes</span><strong>{summary["movies_meeting_threshold"]:,}</strong></div></div>
    <div class="layout"><section><h2>Releases by decade</h2>{bars(sorted(decades.items()),fmt=lambda v:f'{v:,}')}<p class="muted">Unknown release years are excluded.</p></section><section><h2>Most common genres</h2>{bars(genres,fmt=lambda v:f'{v:,}')}<p class="muted">A title may belong to several genres.</p></section></div>
    <section><h2>Ratings by genre</h2><p class="muted">Up to twelve genres ordered by eligible film count. Means weight each title equally.</p><table><thead><tr><th>Genre</th><th>Eligible films</th><th>Mean rating / 10</th></tr></thead><tbody>{rows or '<tr><td colspan="3">No eligible observations.</td></tr>'}</tbody></table></section>
    <footer>Private, local use only. Ratings represent participating voters, not all viewers. Do not redistribute IMDb-derived outputs.</footer></main></body></html>"""
    with Path(path).open("x",encoding="utf-8") as f:f.write(document)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("movies",type=Path);p.add_argument("--min-votes",type=int,default=100);p.add_argument("--output",type=Path,required=True);a=p.parse_args()
    create_report(summarise(a.movies,a.min_votes),a.output)
