# Beautiful Soup on two CPython 3.15.3 builds

[BS4 on Steroids](https://github.com/DimaSerebrich/bs4-on-steroids) is pinned at [8478b86](https://github.com/DimaSerebrich/bs4-on-steroids/commit/8478b86018a7570b91b11d8eb4dea03348c7b1dd). Its default branch contains the unmodified 4.15.0 package, measurements and profiles. The separate [search prototype](https://github.com/DimaSerebrich/bs4-on-steroids/commit/651a91858d0bb574267e686a4c63b66e961b56a0) scans local tag names directly for searches with a positive limit and skips temporary lists and nested helpers for scalar attributes.

## Results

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
        rev=035e3e46f5fe2c3fbde2387cc60723c5cc1d8b60
    fi
    dir="$lab/$kind"
    mkdir -p "$dir/src" "$dir/out"
    git rev-parse "$rev^{commit}" > "$dir/rev"
    git archive "$rev" | tar -xf - -C "$dir/src"
    (cd "$dir/out" && ../src/configure --with-openssl="$(brew --prefix openssl@3)" && make -j5)
done
export CLASSIC="$lab/classic/out/python.exe" MODIFIED="$lab/modified/out/python.exe"
cd libraries/bs4
git fetch origin codex/bs4-search
"$CLASSIC" -I -S benchmarks/compare.py report benchmarks/results/*.json
```

The last command summarizes the recorded data. To collect new samples, run the [BS4 reproduction commands](https://github.com/DimaSerebrich/bs4-on-steroids/blob/8478b86018a7570b91b11d8eb4dea03348c7b1dd/benchmarks/README.md#reproduce) in the same shell. They export both library versions without switching branches, compare outputs, run the tests, capture the call trees and measure all four combinations.
