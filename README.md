# TPC-DS Benchmark on DuckDB (Part I)

This project implements the TPC-DS decision-support benchmark on **DuckDB**
using DuckDB's built-in `tpcds` extension (data generator `dsdgen` and the 99
queries `tpcds_queries()`). A Python harness loads four scale factors, runs
all 99 queries several times on each, and produces tables and figures.

The report (PDF) explains the design and results. This README explains how to
replicate everything.

## 1. Project structure

```
tpcds-project/
├── README.md
├── requirements.txt
├── scripts/
│   ├── benchmark.py   # MAIN harness: load + run 99 queries x 4 runs per scale factor
│   ├── analyze.py     # reads results/*.csv, writes summary CSVs and figures
│   ├── probe.py       # (optional) scale-factor limit probe: generate one SF
│   └── trial.py       # (optional) scale-factor limit probe: run all 99 queries once
├── data/              # created by benchmark.py; DuckDB databases (about 25 GB, NOT in the zip)
└── results/           # created by benchmark.py / analyze.py
    ├── load_times.csv        # load time and DB size per scale factor
    ├── query_times.csv       # one row per (sf, query, run)
    ├── run_meta.json         # DuckDB version, threads, memory limit, platform
    ├── summary_*.csv         # produced by analyze.py
    └── figures/*.png         # produced by analyze.py
```

## 2. Scale factors used

The reference scale factor is the largest one at which all 99 queries complete
on our laptop (TPC-DS SF 50). Three smaller ones are fractions of it.

| Course scale | TPC-DS SF | Database size |
|---|---|---|
| 0.1 | 5  | about 1.4 GB |
| 0.2 | 10 | about 2.9 GB |
| 0.5 | 25 | about 7.1 GB |
| 1.0 | 50 | about 13.7 GB |

At SF 100 the database loads (27 GB) but Q78 fails with an out-of-memory error
(see report, Appendix A).

## 3. Requirements

| Item | Used for the reported results | Minimum to replicate |
|---|---|---|
| OS | Ubuntu 24.04 on WSL2 | Linux, macOS or Windows (Linux recommended) |
| Python | 3.12.3 | 3.9 or newer |
| DuckDB | 2.0.1 | 2.0.1 (exact version recommended, see `requirements.txt`) |
| CPU | Intel i5-10300H, 4 cores / 8 threads | any multi-core CPU |
| RAM | about 19.8 GiB (14 GB given to WSL2, DuckDB limit 11 GB) | 16 GB for the full run (SF 50); 8 GB for SF up to 10 |
| Free disk | | about 30 GB for SF 5, 10, 25, 50 |
| Network | | required once: `INSTALL tpcds` downloads the extension |
| Time | about 30 to 45 minutes | |

Notes:
- Use a **local disk, ideally an SSD**. On WSL2 work inside the Linux
  filesystem (for example `~/tpcds-project`), not under `/mnt/c/...`, which is
  much slower and distorts timings.
- The `tpcds` extension is downloaded from DuckDB's extension repository on the
  first `INSTALL tpcds`. On a machine without internet access, install it
  beforehand on a machine with access, or copy the `~/.duckdb/extensions`
  folder.

## 4. Setup

```bash
cd tpcds-project
python3 -m venv .venv
source .venv/bin/activate          # Windows PowerShell: .venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

If `python3 -m venv` is missing on Ubuntu: `sudo apt install -y python3-venv python3-pip`.

Check the installation:

```bash
python - <<'EOF'
import duckdb
con = duckdb.connect()
con.execute("INSTALL tpcds; LOAD tpcds;")
print(duckdb.__version__, con.execute("SELECT count(*) FROM tpcds_queries()").fetchone()[0], "queries")
EOF
```

Expected output: `2.0.1 99 queries`.

### Memory configuration (WSL2 only)

By default WSL2 gives itself about half of the machine's RAM, which was not
enough for the largest queries. Create `C:\Users\<user>\.wslconfig` in Windows:

```
[wsl2]
memory=14GB
swap=8GB
processors=8
```

Then run `wsl --shutdown` in PowerShell and reopen Ubuntu. `free -h` should
show about 13 GiB. Adjust the numbers to your machine, leaving at least 4 to
6 GB for Windows. On native Linux or macOS no change is needed.

## 5. Running the benchmark

Always run from the project root (the paths `data/` and `results/` are
relative to the current directory).

```bash
cd tpcds-project
source .venv/bin/activate
rm -rf results data duck_tmp          # clean start (the script appends to the CSVs)
mkdir -p data results
nohup python scripts/benchmark.py 5 10 25 50 > bench.log 2>&1 &
```

The arguments are the TPC-DS scale factors to run, in order. For each scale
factor the script:

1. creates a fresh database `data/tpcds_sf<SF>.duckdb`, generates all tables
   with `CALL dsdgen(sf=SF)`, runs `CHECKPOINT`, and records the load time and
   file size in `results/load_times.csv`;
2. closes and reopens the database, so the first query run starts without
   DuckDB's in-memory cache;
3. runs each of the 99 queries 4 times: run 0 (first run after reopening) and
   runs 1 to 3 (warm), with a 600 s timeout per run, appending every run to
   `results/query_times.csv`. A failing query is logged and not repeated.

Fixed settings (constants at the top of `scripts/benchmark.py`):
`THREADS=8`, `MEM="11GB"`, `TIMEOUT=600`, `WARM_RUNS=3`, temp directory
`./duck_tmp`. They are written to `results/run_meta.json` together with the
DuckDB and Python versions. If the machine has less memory, lower `MEM`
(for example `"6GB"`) and `THREADS`, and use smaller scale factors.

### Monitoring progress

Python buffers the log, so use the CSV as the progress indicator:

```bash
wc -l results/query_times.csv            # final value for a clean run: 1585
tail -2 results/query_times.csv          # current scale factor and query
pgrep -f benchmark.py || echo FINISHED   # prints FINISHED when done
```

A clean run has 4 scale factors x 99 queries x 4 runs = 1584 rows plus the
header (1585 lines). Do not run `analyze.py` before the process has finished,
or the totals will cover only part of the queries.

Keep the machine plugged in and idle during the run, since other load distorts
timings.

### Running a smaller replication

For a quick check on a modest machine (a few minutes, about 1 GB of disk):

```bash
rm -rf results data duck_tmp && mkdir -p data results
python scripts/benchmark.py 1 2 5
python scripts/analyze.py
```

## 6. Analysing the results

```bash
python scripts/analyze.py
```

It prints failures, the total workload time per scale factor (first run versus
median of the warm runs), the 10 slowest queries at the largest scale factor
and the per-query scaling exponents. It writes:

- `results/summary_per_query.csv`, `results/summary_totals.csv`,
  `results/summary_exponents.csv`
- `results/figures/load_size.png`, `total_time.png`, `per_query_loglog.png`,
  `top10.png`

Our results (for comparison): all 99 queries succeed at SF 5, 10, 25 and 50;
the warm-run totals are about 18.5 s, 38.5 s, 90.2 s and 175.0 s; the slowest
queries at SF 50 are Q67, Q23, Q78, Q14 and Q51. Absolute times depend on the
machine. The growth with scale factor should be similar.

## 7. Optional: scale-factor limit probe

These two scripts were used to find the reference scale factor. Run them from
the project root. They are not needed to reproduce the main results.

```bash
python scripts/probe.py 50          # generates probe_sf<SF>.duckdb in the current directory
python scripts/trial.py 50.0 300    # runs the 99 queries once, 300 s timeout, writes trial_sf<SF>.csv
```

`probe.py` builds the file name from a float (`probe_sf50.0.duckdb`), and
`trial.py` builds it from its first argument, so pass the same text that
appears in the file name (check with `ls`). Probe databases are large (SF 100
is 27 GB). Delete them afterwards.
