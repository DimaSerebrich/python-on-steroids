![A cobalt-blue python curves around a metal processor on a yellow background.](.github/assets/python-on-steroids.jpg)

# Python on Steroids

An independent fork of **CPython 3.15.3** that experiments with the C implementations of Python’s built-in types. You can inspect each patch, repeat its benchmarks, or use the interpreter in a project virtual environment.

[Results](#results) · [Install the interpreter](#install-the-interpreter) · [Use it in your project](#use-it-in-your-project) · [Repeat the benchmarks](#repeat-the-benchmarks)

## Results

The latest run compared 40 operations on an **Apple M4** using Clang 21 and release builds with `-O3` and PGO disabled. Each time below is the median of 12 fresh processes per build. The speedup applies to the input in its row. [Collection timings](benchmarks/core-types/2026-12-11-dict-copy/dict-copy.txt) · [Integer, tuple and string timings](benchmarks/core-types/2026-12-11-dict-copy/core-types.txt)

| Operation | What changed | Before | Patched | Speedup |
| --- | --- | ---: | ---: | ---: |
| `dict(src)`, one key | Reuse a released dictionary object for the destination | 37.25 ns | 28.68 ns | **1.30×** |
| Build a dictionary from 64 tuple pairs | Insert exact two-item tuples directly | 936.25 ns | 854.30 ns | **1.10×** |
| `d == {}` after deleting all 4,096 keys | Check the live entry count and skip the old table | 2,255.90 ns | 8.53 ns | **264.41×** |
| `a == b`, two names for the same 1,024-item list | Recognize the identical list before walking its items | 449.28 ns | 7.36 ns | **61.04×** |
| `[x].sort()`, timing the sort only | Skip sort setup for a singleton with no key function | 11.86 ns | 9.59 ns | **1.24×** |
| 4,096-bit integer modulo 256 | Read the remainder from the low bits | 388.43 ns | 9.97 ns | **38.97×** |
| Compare tuples with 128 shared items | Skip the leading references to identical objects | 171.29 ns | 47.10 ns | **3.64×** |
| Count spaces in short Ukrainian text | Read the search character directly | 19.33 ns | 13.73 ns | **1.41×** |

**Baselines.** The one-key copy compares against the immediately preceding fork revision, `55ec8cd`. The other collection rows use the revision before the list and dictionary patches, `7818e18`. Integer, tuple and string rows use upstream `v3.15.3`. All patched times use `81aeae1`. [Dictionary copy investigation](benchmarks/core-types/2026-12-11-dict-copy/diagnosis.md)

**Controls.** Two distinct, equal 64-item lists took 34.58 ns before and 34.57 ns after. Tuples that differed at the first item took 11.88 ns before and 12.89 ns after. For space counting, the four two-byte language samples gained 1.41–1.44×. The English, Spanish and French samples measured 1.00–1.01×.

<details>
<summary><strong>View benchmark screenshots and experiment history</strong></summary>

![Three-build comparison of dictionary construction, list sorting and collection equality.](benchmarks/core-types/2026-12-11-dict-copy/dict-copy.png)

![Three-build comparison of integers, tuples and character counts in seven languages.](benchmarks/core-types/2026-12-11-dict-copy/core-types.png)

[First core-type experiments](benchmarks/core-types/2026-12-11/) · [Seven-language comparison](benchmarks/core-types/2026-12-11-multilingual/) · [List and dictionary experiments](benchmarks/core-types/2026-12-11-list-dict/) · [Latest raw samples](benchmarks/core-types/2026-12-11-dict-copy/)

</details>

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
