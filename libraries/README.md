# Library forks

Each directory under `libraries/` is a Git submodule pointing to a commit in the library's own GitHub repository. The CPython sources and cross-project benchmarks live in the parent checkout. [Installation and library list](../README.md#libraries)

## Beautiful Soup on CPython 3.15.3

[bs4-on-steroids](https://github.com/DimaSerebrich/bs4-on-steroids) optimizes tree construction, first matches with `find()` and full tree scans with optional attribute filters in `find_all()` on `codex/bs4-4.15.0`. [Compare Beautiful Soup 4.15.0 with the fork on standard CPython](../benchmarks/applications/bs4/README.md) or [try the Books to Scrape example](https://github.com/DimaSerebrich/bs4-on-steroids#scrape-20-books).

## Benchmarks on standard CPython

These runs used the same stock CPython 3.12.9 executable on an Apple M4 for each upstream package and its fork. Times are medians. The last column reports the median of the paired time changes.

| Workload | Upstream | Library fork | Time reduction |
| --- | ---: | ---: | ---: |
| Requests 2.34.2, prepare a GET with query parameters | 34.48 µs | 27.40 µs | 19.75% |
| Requests 2.34.2, prepare a JSON POST | 29.24 µs | 22.26 µs | 24.08% |
| Jinja2 3.1.6, render a compiled 100-order HTML report | 225.09 µs | 134.85 µs | 39.70% |
| Jinja2 3.1.6, compile and render the report | 846.44 µs | 753.90 µs | 10.29% |

Requests prepared the same URL, ordered headers and body in 12 paired runs without sending traffic. Jinja2 produced identical HTML in 20 four-process blocks with MarkupSafe 3.0.4. The Jinja2 workload reads five dictionary fields per order. [Requests samples](../benchmarks/applications/requests/library-fork.json) · [Jinja2 samples](../benchmarks/applications/jinja2/library-fork.json)

For `Response.iter_lines()`, a single 256 KiB line ending in LF took 26.47 ms upstream and 0.17 ms in the fork with 512-byte chunks. For bodies of 16–256 KiB containing 64-byte lines, the fork took 1.81–2.81% longer. The benchmark consumes an in-memory response and checks every emitted line. [Streaming samples](../benchmarks/applications/requests/iter-lines/library-fork.json)

### Reproduce the comparisons

Run from the workspace root with CPython 3.12. Use a fresh environment so that the Requests baseline comes from the upstream wheel.

```sh
lab=build/library-bench
python3.12 -m venv "$lab/venv"
py="$lab/venv/bin/python"
r=benchmarks/applications/requests
j=benchmarks/applications/jinja2
"$py" -m pip install -r "$r/requirements.txt"
"$py" "$r/prepare_request.py" --candidate libraries/requests/src --output "$lab/requests.json"

stock=$("$py" -c 'import sysconfig; print(sysconfig.get_path("purelib"))')
"$py" "$r/iter-lines/measure.py" "$stock" libraries/requests/src --output "$lab/stream.json"

"$py" -m pip install --target "$lab/upstream" -r "$j/requirements.txt"
"$py" -m pip install --target "$lab/fork" ./libraries/jinja2 MarkupSafe==3.0.4
"$py" "$j/compare.py" "$py" "$py" --packages "$lab/upstream" \
    --fork-packages "$lab/fork" --output "$lab/jinja2.json"
```

## Update one library

Push changes to the library's own repository first. From the workspace root, advance the pin to the tip of its configured branch, test it, and commit the updated pin. For example, to take the latest Requests fork revision, run the following commands.

```sh
git submodule update --init --remote -- libraries/requests
git diff --submodule=log -- libraries/requests
git add libraries/requests
git commit -m "Update the Requests fork"
```

Other checkouts can reproduce that combination with `git pull` followed by `git submodule update --init --recursive`.

## Add a library

Create the library's repository on GitHub and push its installable source and tests. From the workspace root, set `repo_url`, `branch` and `name` to its clone URL, published branch and directory name.

```sh
git submodule add -b "$branch" "$repo_url" "libraries/$name"
python -m pip install "./libraries/$name"
```

Add the repository to the [library list](../README.md#libraries) and place its reproducible comparison in `benchmarks/applications/`. Commit the catalog entry, benchmark, `.gitmodules` and the new library pin together.
