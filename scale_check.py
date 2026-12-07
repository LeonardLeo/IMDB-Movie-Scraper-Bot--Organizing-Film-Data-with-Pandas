"""Synthetic scale check; no real film data or derived results are published."""
import csv,gzip,json,time,tempfile,tracemalloc
from pathlib import Path
from movie_data import BASICS,RATINGS,process
from movie_summary import summarise
from movie_report import create_report

def run(n=100000):
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp); basics=root/"basics.tsv.gz";ratings=root/"ratings.tsv.gz";out=root/"results"
        with gzip.open(basics,"wt",encoding="utf-8",newline="") as f:
            w=csv.writer(f,delimiter="\t",quoting=csv.QUOTE_NONE);w.writerow(BASICS)
            for i in range(n):
                w.writerow([f"tt{900000000+i}","movie",f"Invented title {i}",f"Invented title {i}","0",str(1980+i%45),"\\N",str(70+i%90),"Drama,Comedy" if i%2 else "Drama"])
        with gzip.open(ratings,"wt",encoding="utf-8",newline="") as f:
            w=csv.writer(f,delimiter="\t",quoting=csv.QUOTE_NONE);w.writerow(RATINGS)
            for i in range(0,n,2):w.writerow([f"tt{900000000+i}","7.0","100"])
        start=time.perf_counter();tracemalloc.start()
        audit=process(basics,ratings,out)
        summary=summarise(out/"movies.csv")
        create_report(summary,out/"report.html")
        _,peak=tracemalloc.get_traced_memory();tracemalloc.stop()
        assert audit["movie_rows"]==n and summary["rated_movies"]==(n+1)//2
        assert summary["genre_counts"]["Drama"]==n and summary["movies_meeting_threshold"]==(n+1)//2
        assert sum(summary["rating_distribution"].values()) == (n+1)//2
        assert summary["eligible_rating_statistics"]["mean"] == 7.0
        assert summary["eligible_rating_statistics"]["sample_sd"] == 0.0
        assert audit["matched_movie_ratings"] == (n+1)//2 and audit["rating_rows_not_joined"] == 0
        return {"synthetic_title_rows":n,"synthetic_rating_rows":(n+1)//2,"pipeline":"pass",
                "elapsed_seconds":round(time.perf_counter()-start,2),"peak_traced_python_mib":round(peak/1024**2,2),
                "note":"Invented records, not empirical movie data; traced Python allocations exclude SQLite native memory."}
if __name__=="__main__":print(json.dumps(run(),indent=2))
