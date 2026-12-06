import duckdb, time, sys, threading, csv

sf = sys.argv[1]
timeout = int(sys.argv[2]) if len(sys.argv) > 2 else 300
con = duckdb.connect(f"probe_sf{sf}.0.duckdb", read_only=True)
con.execute("SET temp_directory='./duck_tmp'")
con.execute("INSTALL tpcds; LOAD tpcds;")

queries = con.execute("SELECT query_nr, query FROM tpcds_queries() ORDER BY query_nr").fetchall()
out = open(f"trial_sf{sf}.csv", "w", newline="")
w = csv.writer(out)
w.writerow(["query", "seconds", "status"])

for nr, sql in queries:
    timer = threading.Timer(timeout, con.interrupt)
    timer.start()
    t = time.time()
    try:
        con.execute(sql).fetchall()
        status = "ok"
    except Exception as e:
        status = "fail: " + str(e).split("\n")[0][:80]
    timer.cancel()
    dt = time.time() - t
    w.writerow([nr, f"{dt:.2f}", status])
    out.flush()
    print(f"Q{nr}: {dt:.2f}s {status}")