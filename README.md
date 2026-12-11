![A cobalt-blue python curves around a metal processor on a yellow background.](.github/assets/python-on-steroids.jpg)

# Python on Steroids

An independent fork of **CPython 3.15.3** that experiments with the C implementations of Python’s built-in types. You can inspect each patch, repeat its benchmarks, or use the interpreter in a project virtual environment.

[Results](#results) · [Install the interpreter](#install-the-interpreter) · [Use it in your project](#use-it-in-your-project) · [Repeat the benchmarks](#repeat-the-benchmarks)

## Results

[int](#int) · [tuple](#tuple) · [str](#str) · [list](#list) · [dict](#dict) · [Full comparison](#full-comparison)

Each screenshot below shows the original experiment. The tables give the latest measurements on an **Apple M4** with Clang 21, release builds, `-O3` and PGO disabled. Times are medians across 12 fresh processes per build. A speedup above 1× means the patched build took less time for that input.

### int

![Original before-and-after timings for 64-bit and 4,096-bit integers modulo 256 and 251.](benchmarks/core-types/2026-12-11/int.png)

For a power-of-two divisor such as 256, the remainder fits in the low bits. The shortcut saves the most work on large integers.

| Operation | CPython 3.15.3 | Patched | Speedup |
| --- | ---: | ---: | ---: |
| 4,096-bit integer % 256 | 388.43 ns | 9.97 ns | **38.97×** |
| 4,096-bit integer % 251 | 445.48 ns | 444.68 ns | 1.00× |

### tuple

![Original tuple comparison timings for shared objects, equal but distinct objects, and a mismatch at the first item.](benchmarks/core-types/2026-12-11/tuple.png)

Tuple comparison skips leading pairs that point to the same object. When the very first items differ, the latest run shows a small slowdown.

| Operation | CPython 3.15.3 | Patched | Speedup |
| --- | ---: | ---: | ---: |
| Compare tuples with 128 shared items | 171.29 ns | 47.10 ns | **3.64×** |
| Compare tuples that differ at the first item | 11.88 ns | 12.89 ns | 0.92× |

### str

![Original str.count timings for Ukrainian text, emoji and ASCII, with a two-character control.](benchmarks/core-types/2026-12-11/str.png)

**Space counting in seven languages**

![Space-counting timings for English, Spanish, French, Ukrainian, Arabic, Hindi and Chinese.](benchmarks/core-types/2026-12-11-multilingual/languages.png)

`str.count(" ")` reads the search character directly. The Ukrainian, Arabic, Hindi and Chinese samples use two bytes per character in CPython and gained 1.41–1.44×. The English, Spanish and French samples measured 1.00–1.01×.

| Operation | CPython 3.15.3 | Patched | Speedup |
| --- | ---: | ---: | ---: |
| Count spaces in short Ukrainian text | 19.33 ns | 13.73 ns | **1.41×** |
| Count spaces in short Chinese text | 19.36 ns | 13.49 ns | **1.44×** |
| Count spaces in short English text | 15.46 ns | 15.38 ns | 1.01× |

### list

![Original list timings for sorting short lists and comparing aliased or distinct lists.](benchmarks/core-types/2026-12-11-list-dict/list.png)

Equality returns immediately when both names refer to the same list. Sorting an empty or one-item list without a key function also skips sort setup.

| Operation | Before list patch (`7818e18`) | Patched | Speedup |
| --- | ---: | ---: | ---: |
| Compare a 1,024-item list with itself | 449.28 ns | 7.36 ns | **61.04×** |
| Sort a one-item list without a key | 11.86 ns | 9.59 ns | **1.24×** |
| Compare two distinct, equal 64-item lists | 34.58 ns | 34.57 ns | 1.00× |

### dict

![Original dictionary timings showing gains for tuple pairs and a slowdown when copying a mapping.](benchmarks/core-types/2026-12-11-list-dict/dict.png)

Dictionary construction inserts two-item tuples directly. Equality checks the live entry count, so a dictionary emptied by deletions can skip scanning its old table. The first run also caught a slowdown in `dict(src)` (37.28 → 41.33 ns). The follow-up patch lets the destination reuse a released dictionary object. [Dictionary copy investigation](benchmarks/core-types/2026-12-11-dict-copy/diagnosis.md)

| Operation | Before dict patches (`7818e18`) | Before copy fix (`55ec8cd`) | Patched | Speedup vs. first build |
| --- | ---: | ---: | ---: | ---: |
| Copy a one-key dictionary with `dict(src)` | 36.76 ns | 37.25 ns | 28.68 ns | **1.28×** |
| Build a dictionary from 64 tuple pairs | 936.25 ns | 868.91 ns | 854.30 ns | **1.10×** |
| Compare with `{}` after deleting all 4,096 keys | 2,255.90 ns | 8.57 ns | 8.53 ns | **264.41×** |

The copy fix alone improved the one-key case by **1.30×** (37.25 → 28.68 ns).

### Full comparison

The final run covers 40 operations on patched revision `81aeae1`. Each screenshot includes both baselines and the control cases.

**Lists and dictionaries, including the copy fix** · [Timings as text](benchmarks/core-types/2026-12-11-dict-copy/dict-copy.txt)

![Three-build comparison of dictionary construction, list sorting and collection equality.](benchmarks/core-types/2026-12-11-dict-copy/dict-copy.png)

**Integers, tuples and strings** · [Timings as text](benchmarks/core-types/2026-12-11-dict-copy/core-types.txt)

![Three-build comparison of integers, tuples and character counts in seven languages.](benchmarks/core-types/2026-12-11-dict-copy/core-types.png)

[Original core-type samples](benchmarks/core-types/2026-12-11/) · [Seven-language samples](benchmarks/core-types/2026-12-11-multilingual/) · [List and dictionary samples](benchmarks/core-types/2026-12-11-list-dict/) · [Latest raw samples](benchmarks/core-types/2026-12-11-dict-copy/)

## Install the interpreter

Build the fork once, then use that installation to create an environment for each project. Start in a directory where you keep source checkouts.

```sh
git clone --depth 1 --branch codex/cpython-3.15.3 https://github.com/DimaSerebrich/python-on-steroids.git
cd python-on-steroids
```

### macOS and Linux

You need Git, a C compiler, Make and CPython’s build dependencies. On macOS, install the Xcode Command Line Tools and Homebrew’s `openssl@3`. On Linux, install the development headers for your distribution, including OpenSSL and zlib. [CPython build dependencies by platform](https://devguide.python.org/getting-started/setup-building/#build-dependencies)

Choose a user-owned installation directory and run the configure command for your OS.

```sh
prefix="$HOME/.local/opt/python-on-steroids/3.15.3"
```

**macOS**

```sh
./configure --prefix="$prefix" --with-openssl="$(brew --prefix openssl@3)"
```

**Linux**

```sh
./configure --prefix="$prefix"
```

Then build and install. The versioned executable lives under the prefix you chose.

```sh
make -j4
make altinstall COMPILEALL_OPTS=-j4
"$prefix/bin/python3.15" -VV
```

The macOS walkthrough was tested from a clean clone through virtual environment creation, including pip, SSL and SQLite. Check the optional-module summary at the end of `make` if your project uses extensions such as `dbm.gnu`, which needs GDBM headers and libraries.

<details>
<summary><strong>Windows x64 build</strong></summary>

Install the Visual Studio C++ build tools and the Windows SDK. From PowerShell in the cloned repository, build the release interpreter and save its absolute path for the project step. Keep this checkout in place while using environments created from it. [CPython Windows build guide](PCbuild/readme.txt)

```powershell
.\PCbuild\build.bat -p x64 -c Release
$forkPython = (Resolve-Path .\PCbuild\amd64\python.exe).Path
& $forkPython -VV
```

</details>

## Use it in your project

Open your project directory. Create a dedicated environment named `.venv-steroids` with the fork’s executable. On Windows, use the same PowerShell session where you set `$forkPython`.

**macOS and Linux**

```sh
"$HOME/.local/opt/python-on-steroids/3.15.3/bin/python3.15" -m venv .venv-steroids
. .venv-steroids/bin/activate
python -c "import sys; print(sys.executable); print(sys.base_prefix)"
python -m pip --version
```

**Windows PowerShell**

```powershell
& $forkPython -m venv .venv-steroids
.\.venv-steroids\Scripts\python.exe -c "import sys; print(sys.executable); print(sys.base_prefix)"
.\.venv-steroids\Scripts\python.exe -m pip --version
```

The first path should point inside your project’s `.venv-steroids`. The second identifies the fork installation that supplies the interpreter. In your IDE’s interpreter picker, choose `.venv-steroids/bin/python` on macOS or Linux, or `.venv-steroids\Scripts\python.exe` on Windows. Use that environment to install your project’s dependencies and run its tests.

## Repeat the benchmarks

Build the baseline and patched revisions with the same compiler and options. From the repository root, pass their executable paths to the runner in that order.

```sh
python3 benchmarks/core-types/compare.py --suite list-dict /path/to/baseline/python /path/to/patched/python
```

The runner prints median times and writes `samples.json` in the current directory. Use the three-build procedure to reproduce the tables above. [Exact inputs](benchmarks/core-types/compare.py) · [Three-build procedure](benchmarks/core-types/2026-12-11-dict-copy/diagnosis.md#repeating-the-timings) · [Upstream CPython README](README.rst) · [License](LICENSE)
