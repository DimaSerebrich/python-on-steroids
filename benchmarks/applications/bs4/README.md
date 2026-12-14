# Beautiful Soup on two CPython 3.15.3 builds

## Tree construction

[BS4 on Steroids](https://github.com/DimaSerebrich/bs4-on-steroids) is pinned to [9d07d65](https://github.com/DimaSerebrich/bs4-on-steroids/commit/9d07d65381ab7ad5524d89bb436ee49e51930d22). The [parser changes](https://github.com/DimaSerebrich/bs4-on-steroids/commit/8fbd165a8ce0c81bf6cd8a5a6547851b449d0155) initialize ordinary text nodes once, reuse the data buffer and avoid temporary collections for common attributes. The lxml builder reuses the first mutable dictionary when attribute names need no namespace conversion.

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

The last row varied across runs. Most of the full job is tree construction. The next candidates are attribute normalization and text node initialization in the builder. Per-build tests passed for the release (898) and the prototype (902), with seven upstream skips each. The differential check matched 2,216 observations on each build.

[Full comparison, inputs and raw measurements](https://github.com/DimaSerebrich/bs4-on-steroids/blob/8478b86018a7570b91b11d8eb4dea03348c7b1dd/benchmarks/README.md) · [Stock call stacks](https://github.com/DimaSerebrich/bs4-on-steroids/blob/8478b86018a7570b91b11d8eb4dea03348c7b1dd/benchmarks/results/classic-upstream.txt) · [Modified call stacks](https://github.com/DimaSerebrich/bs4-on-steroids/blob/8478b86018a7570b91b11d8eb4dea03348c7b1dd/benchmarks/results/modified-upstream.txt)

## Reproduce the tree comparison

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
"$CLASSIC" -I -S benchmarks/compare.py report benchmarks/trees/{samples,repeat}.json
```

The last command summarizes the recorded data. To collect new samples and allocator counts, run the [tree benchmark commands](https://github.com/DimaSerebrich/bs4-on-steroids/blob/9d07d65381ab7ad5524d89bb436ee49e51930d22/benchmarks/trees/README.md#reproduce) in the same shell.
