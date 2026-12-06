import duckdb, time, os, sys, resource

sf = float(sys.argv[1])
db = f"probe_sf{sf}.duckdb"
if os.path.exists(db):
    os.remove(db)

con = duckdb.connect(db)
con.execute("SET temp_directory='./duck_tmp'")
con.execute("INSTALL tpcds; LOAD tpcds;")

t = time.time()
con.execute(f"CALL dsdgen(sf={sf})")
gen = time.time() - t

rows = con.execute("SELECT count(*) FROM store_sales").fetchone()[0]
con.close()
size = os.path.getsize(db) / 1024**3

print(f"SF={sf}  gen_time={gen:.1f}s  store_sales={rows:,}  db_size={size:.2f} GB  "
      f"peak_RSS={resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024**2:.2f} GB")