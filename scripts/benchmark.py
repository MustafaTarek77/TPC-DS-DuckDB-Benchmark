import duckdb, time, os, sys, csv, json, threading, platform, shutil

SFS = [float(x) for x in sys.argv[1:]] or [5, 10, 25, 50]
THREADS, MEM, TIMEOUT, WARM_RUNS = 8, "11GB", 600, 3

# Create required folders automatically
for folder in ["data", "results", "duck_tmp"]:
    os.makedirs(folder, exist_ok=True)


def sf_name(sf):
    return f"{sf:g}"


def settings(con):
    con.execute(f"SET threads={THREADS}")
    con.execute(f"SET memory_limit='{MEM}'")
    con.execute("SET temp_directory='./duck_tmp'")
    con.execute("INSTALL tpcds; LOAD tpcds;")


out = open("results/query_times.csv", "a", newline="")
w = csv.writer(out)
if out.tell() == 0:
    w.writerow(["sf", "query", "run", "seconds", "rows", "status"])

load = open("results/load_times.csv", "a", newline="")
lw = csv.writer(load)
if load.tell() == 0:
    lw.writerow(["sf", "load_seconds", "db_gb"])


for sf in SFS:
    db = f"data/tpcds_sf{sf_name(sf)}.duckdb"

    if os.path.exists(db):
        os.remove(db)

    # 1) Load (generation + storage)
    con = duckdb.connect(db)
    settings(con)

    t = time.time()
    con.execute(f"CALL dsdgen(sf={sf})")
    con.execute("CHECKPOINT")
    lt = time.time() - t

    con.close()

    lw.writerow([
        sf,
        f"{lt:.1f}",
        f"{os.path.getsize(db)/1024**3:.2f}"
    ])
    load.flush()

    print(f"SF {sf}: load {lt:.1f}s")

    # 2) Queries: reopen the database
    # Run 0 starts with no DuckDB buffer cache
    con = duckdb.connect(db)
    settings(con)

    if sf == SFS[0]:
        meta = {
            "duckdb": duckdb.__version__,
            "python": platform.python_version(),
            "threads": THREADS,
            "memory_limit": con.execute(
                "select current_setting('memory_limit')"
            ).fetchone()[0],
            "platform": platform.platform(),
            "timeout_s": TIMEOUT,
            "warm_runs": WARM_RUNS,
        }

        with open("results/run_meta.json", "w") as f:
            json.dump(meta, f, indent=2)

    queries = con.execute(
        "SELECT query_nr, query FROM tpcds_queries() ORDER BY query_nr"
    ).fetchall()

    for nr, sql in queries:
        for run in range(WARM_RUNS + 1):
            timer = threading.Timer(TIMEOUT, con.interrupt)
            timer.start()

            t = time.time()
            rows = -1

            try:
                rows = len(con.execute(sql).fetchall())
                status = "ok"
            except Exception as e:
                status = "fail: " + str(e).split("\n")[0][:80]

            timer.cancel()

            w.writerow([
                sf, nr, run,
                f"{time.time()-t:.3f}",
                rows, status
            ])
            out.flush()

            if status != "ok":
                break

        print(f"SF {sf} Q{nr} done")

    con.close()


out.close()
load.close()
