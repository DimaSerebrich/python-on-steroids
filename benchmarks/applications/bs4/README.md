# Beautiful Soup 4.15.0 vs BS4 on Steroids

The [current charts](https://github.com/DimaSerebrich/bs4-on-steroids/blob/0081f95c215152bbbe5000d44bb86f8e816de8c1/README.md) compare the two libraries on one standard CPython 3.15.3 executable. Each workload ran in 32 pairs. The time columns show medians and the final column gives the median percentage saved within pairs.

| Operation | Beautiful Soup 4.15.0 | BS4 on Steroids | Time saved |
| --- | ---: | ---: | ---: |
| `find("title")` | 3.31 µs | 0.97 µs | 70.85% |
| `find_all(True)` | 48.58 µs | 32.55 µs | 32.59% |
| `find_all("a")` | 54.81 µs | 28.54 µs | 47.43% |
| `find_all("article", class_="sale")` | 250.38 µs | 50.33 µs | 80.00% |
| `find_all("a", href=True)` | 221.16 µs | 41.41 µs | 81.33% |
| Parse and read 100 products, html.parser | 5.523 ms | 4.446 ms | 19.31% |
| Parse and read 100 products, lxml HTML | 4.308 ms | 3.017 ms | 29.95% |
| Read 20 books from a parsed tree | 0.577 ms | 0.196 ms | 66.10% |

[Raw samples and instructions for the standard CPython comparison](https://github.com/DimaSerebrich/bs4-on-steroids/blob/0081f95c215152bbbe5000d44bb86f8e816de8c1/benchmarks/stock/README.md)

## Full tree traversal on both builds

The new `find_all()` loop follows `next_element` through the selected subtree, saving the successor before running attribute callbacks. The table isolates this change by comparing [the previous fork](https://github.com/DimaSerebrich/bs4-on-steroids/commit/9f81a334687b2146fa95fbfe384c97ae1de8f77b) with [the new traversal](https://github.com/DimaSerebrich/bs4-on-steroids/commit/f160303697f52e79662ba9c25f715b453c5a3cfa) in 32 paired blocks. Each column shows the median time saved on one CPython 3.15.3 build.

| Query | Standard CPython | Python on Steroids M06 |
| --- | ---: | ---: |
| `find_all(True)` | 26.68% | 27.96% |
| `find_all("a")` | 43.91% | 43.83% |
| `find_all("aside")`, no match | 37.72% | 37.46% |
| `find_all("article", class_="sale")` | 47.07% | 46.59% |
| `find_all("a", href=True)` | 54.47% | 54.48% |

Both builds passed 929 tests with seven upstream skips. All 96,768 `find_all()` observations matched the release. The limited and direct-child controls showed no clear change between fork revisions. In a separate comparison with 4.15.0, scanning 100 direct children with `recursive=False` took about 11% longer in the fork. [Full results, call stacks and memory measurements](https://github.com/DimaSerebrich/bs4-on-steroids/blob/0081f95c215152bbbe5000d44bb86f8e816de8c1/benchmarks/walk/README.md)

## Earlier attribute search experiment on two builds

[BS4 on Steroids](https://github.com/DimaSerebrich/bs4-on-steroids/tree/c39485ab6941df8d6dc70c882de08d7a02110326) builds trees faster, returns simple first matches directly and collects `find_all()` matches in one `ResultSet`. The [attribute search changes](https://github.com/DimaSerebrich/bs4-on-steroids/commit/8afbfe372e430100f1feb21757e47c2c4df47ab3) narrow the search by local tag name before applying complex attribute rules.

Each row compares two BS4 versions on the same interpreter over 32 paired blocks. Negative changes mean less elapsed time. Modified Python is M06. The [previous fork](https://github.com/DimaSerebrich/bs4-on-steroids/commit/f7cd1b1188541ecf36cec457d67dcfcf8479bbfe) includes the same parser and direct `find()` implementation.

| Workload | Baseline | Stock | Modified |
| --- | --- | ---: | ---: |
| `find_all("article", class_="sale")` | Previous fork | −62.41% | −62.12% |
| `find_all(id="p99")` | Previous fork | −69.88% | −70.01% |
| `find_all("a", href=True)` | Previous fork | −58.70% | −58.39% |
| `find_all("a", class_="title", href=True)` | Previous fork | −43.45% | −42.82% |
| Read 100 products from a parsed tree | Previous fork | −27.86% | −27.77% |
| Read 100 products from a parsed tree | Upstream 4.15.0 | −67.52% | −67.51% |
| Parse and read 100 products, html.parser | Upstream 4.15.0 | −19.14% | −19.89% |
| Parse and read 100 products, lxml HTML | Upstream 4.15.0 | −29.20% | −29.46% |
| Parse and read 20 books, html.parser | Upstream 4.15.0 | −12.38% | −12.58% |
| Parse and read 20 books, lxml HTML | Upstream 4.15.0 | −19.18% | −19.36% |

The ID query used 56 Python allocation requests, down from 3,696. Each build passed 921 tests with seven upstream skips. The new differential check matched 96,768 observations per interpreter. The 20-book example excludes download time. [Charts and example](https://github.com/DimaSerebrich/bs4-on-steroids/blob/c39485ab6941df8d6dc70c882de08d7a02110326/README.md) · [Absolute timings, intervals, allocation counts and call trees](https://github.com/DimaSerebrich/bs4-on-steroids/blob/c39485ab6941df8d6dc70c882de08d7a02110326/benchmarks/find_all/README.md)

## Earlier first-match experiment

[BS4 on Steroids](https://github.com/DimaSerebrich/bs4-on-steroids/tree/f7cd1b1188541ecf36cec457d67dcfcf8479bbfe) includes both tree construction and [first-match search improvements](https://github.com/DimaSerebrich/bs4-on-steroids/commit/85a3f9e05127017dab08d6975225bda6596b1c84). Each change below compares two BS4 versions on the same interpreter over 32 paired blocks. Negative values mean less elapsed time. Modified Python is M06.

| Workload | Baseline | Stock | Modified |
| --- | --- | ---: | ---: |
| `find("title")` | Previous fork | −70.64% | −70.50% |
| `find("footer")` | Previous fork | −56.34% | −56.81% |
| `find(id="p99")` | Previous fork | −70.70% | −70.95% |
| Read 100 products from a parsed tree | Previous fork | −54.97% | −55.28% |
| Parse and read 100 products, html.parser | Upstream 4.15.0 | −16.85% | −16.25% |
| Parse and read 100 products, lxml HTML | Upstream 4.15.0 | −26.07% | −26.36% |
| Parse and read 20 books, html.parser | Upstream 4.15.0 | −10.24% | −10.44% |
| Parse and read 20 books, lxml HTML | Upstream 4.15.0 | −17.59% | −17.56% |

The [previous fork](https://github.com/DimaSerebrich/bs4-on-steroids/commit/9d07d65381ab7ad5524d89bb436ee49e51930d22) uses the same tree builder. Simple `find()` calls skip both `SoupStrainer` and `ResultSet`. Reading 100 products now creates one pair for `find_all()`, down from 201 pairs. The regex control showed no clear timing change. The 20-book example uses a saved copy of [Books to Scrape](https://books.toscrape.com/) and excludes network time.

Both interpreters passed 912 tests with seven upstream skips and matched 16,128 first-match results against the release. [Charts and runnable example](https://github.com/DimaSerebrich/bs4-on-steroids/blob/f7cd1b1188541ecf36cec457d67dcfcf8479bbfe/README.md) · [Timings, intervals, allocation counts and call trees](https://github.com/DimaSerebrich/bs4-on-steroids/blob/f7cd1b1188541ecf36cec457d67dcfcf8479bbfe/benchmarks/find/README.md)

## Earlier tree construction experiment

The [parser changes](https://github.com/DimaSerebrich/bs4-on-steroids/commit/8fbd165a8ce0c81bf6cd8a5a6547851b449d0155) initialize ordinary text nodes once, reuse the data buffer and avoid temporary collections for common attributes. The lxml builder reuses the first mutable dictionary when attribute names need no namespace conversion.

Each percentage compares the fork with upstream Beautiful Soup 4.15.0 on the same interpreter. Negative values mean less time. The 32 paired blocks used stock CPython 3.15.3 and the M06 revision of Python on Steroids.

| Document | Stock | Modified |
| --- | ---: | ---: |
| 100 products, html.parser | −8.15% | −7.50% |
| 100 products, lxml HTML | −16.20% | −16.51% |
| 440 attribute-heavy elements, lxml HTML | −29.57% | −24.59% |
| Namespaced XML, lxml | −10.22% | −8.98% |
| Parse with html.parser and extract 100 products | −4.29% | −5.14% |

The intervals for the complete parse-and-extract job include zero. On the catalogue, calls to `PageElement.setup` fell from 1,613 to 1,111. With lxml, Python MEM and OBJ allocation requests fell by 20.53% and 20.54%, with less than 1% change in peak traced bytes. Both builds passed 905 tests with seven upstream skips and matched 976 differential cases. [All timings, intervals and memory probes](https://github.com/DimaSerebrich/bs4-on-steroids/blob/9d07d65381ab7ad5524d89bb436ee49e51930d22/benchmarks/trees/README.md)

## Separate search experiment

The [search prototype](https://github.com/DimaSerebrich/bs4-on-steroids/commit/651a91858d0bb574267e686a4c63b66e961b56a0) branched from upstream 4.15.0. The original comparison used M05. [Reproduce the search experiment with those builds](https://github.com/DimaSerebrich/python-on-steroids/blob/01793492dcd480c99e50ef688693d7915ebde0b8/benchmarks/applications/bs4/README.md#reproduce).

On 100 product cards, changing only the interpreter showed no clear gain across the 16 workloads. The prototype reduced search time on **both** interpreters. Percentages are medians of changes within 32 matched blocks. Negative values mean less time. Python compares identical upstream BS4 on the two builds. The last two columns isolate the BS4 changes on each build.

| Operation | Python change | BS4 on stock Python | BS4 on modified Python |
| --- | ---: | ---: | ---: |
| `find("footer")` at the end of the document | +3.22% | −53.62% | −54.26% |
| `find(id="p99")` | +1.80% | −31.94% | −33.98% |
| `find_all("a")` | +0.95% | −0.01% | −2.45% |
| `find_all("a", limit=10)` | +2.10% | −50.71% | −49.76% |
| `find_all("article", class_="sale")` | +4.27% | −12.26% | −15.84% |
| Read 100 products from a warm tree | +3.12% | −10.71% | −12.73% |
| Parse with html.parser and read 100 products | +3.64% | −1.58% | −3.72% |

The last row varied across runs. Most of the full job is tree construction. Per-build tests passed for the release (898) and the prototype (902), with seven upstream skips each. The differential check matched 2,216 observations on each build.

[Full comparison, inputs and raw measurements](https://github.com/DimaSerebrich/bs4-on-steroids/blob/8478b86018a7570b91b11d8eb4dea03348c7b1dd/benchmarks/README.md) · [Stock call stacks](https://github.com/DimaSerebrich/bs4-on-steroids/blob/8478b86018a7570b91b11d8eb4dea03348c7b1dd/benchmarks/results/classic-upstream.txt) · [Modified call stacks](https://github.com/DimaSerebrich/bs4-on-steroids/blob/8478b86018a7570b91b11d8eb4dea03348c7b1dd/benchmarks/results/modified-upstream.txt)

## Reproduce

From the Python checkout on macOS with the [build dependencies](../../../README.md#macos-and-linux), run the following in Bash. Both configurations use the same compiler and OpenSSL. A separate source tree for each build ensures that each executable loads the intended standard library.

```bash
set -eu
git submodule update --init -- libraries/bs4
lab=$(mktemp -d)
for kind in classic modified; do
    if [ "$kind" = classic ]; then
        rev=3c3c05ec04b647b404a16fc93ec6ab8bd2e1e2d3
    else
        rev=777ca6524f34fc777c2b362b611124d39671e64a
    fi
    dir="$lab/$kind"
    mkdir -p "$dir/src" "$dir/out"
    git rev-parse "$rev^{commit}" > "$dir/rev"
    git archive "$rev" | tar -xf - -C "$dir/src"
    (cd "$dir/out" && ../src/configure --with-openssl="$(brew --prefix openssl@3)" && make -j5)
done
export CLASSIC="$lab/classic/out/python.exe" MODIFIED="$lab/modified/out/python.exe"
export COUNTER="$PWD/benchmarks/memory/m02/count.c"
cd libraries/bs4
for trial in samples release; do
    "$CLASSIC" -I -S benchmarks/compare.py report "benchmarks/walk/$trial.json"
done
"$CLASSIC" -I -S benchmarks/compare.py report benchmarks/find_all/find_all-{samples,repeat}.json
"$CLASSIC" -I -S benchmarks/compare.py report benchmarks/find_all/combined-{samples,repeat}.json
"$CLASSIC" -I -S benchmarks/compare.py report benchmarks/find/find-{samples,repeat}.json
"$CLASSIC" -I -S benchmarks/compare.py report benchmarks/find/combined-{samples,repeat}.json
"$CLASSIC" -I -S benchmarks/compare.py report benchmarks/trees/{samples,repeat}.json
```

These reports summarize the recorded data. To collect new samples and allocator counts, run the [full traversal benchmarks](https://github.com/DimaSerebrich/bs4-on-steroids/blob/0081f95c215152bbbe5000d44bb86f8e816de8c1/benchmarks/walk/README.md#reproduce), [earlier attribute and combined benchmarks](https://github.com/DimaSerebrich/bs4-on-steroids/blob/c39485ab6941df8d6dc70c882de08d7a02110326/benchmarks/find_all/README.md#reproduce), [first-match benchmarks](https://github.com/DimaSerebrich/bs4-on-steroids/blob/f7cd1b1188541ecf36cec457d67dcfcf8479bbfe/benchmarks/find/README.md#reproduce) or [tree benchmarks](https://github.com/DimaSerebrich/bs4-on-steroids/blob/9d07d65381ab7ad5524d89bb436ee49e51930d22/benchmarks/trees/README.md#reproduce) in the same shell.
