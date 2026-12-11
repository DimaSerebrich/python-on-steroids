![A cobalt-blue python curves around a metal processor on a yellow background.](.github/assets/python-on-steroids.jpg)

# Python on Steroids

Python on Steroids brings an optimized **CPython 3.15.3** interpreter and independently installable Python library forks into one checkout. You can use the libraries on standard CPython, build the interpreter, or run both together.

[Libraries](#libraries) · [Interpreter results](#results) · [Application example](#application-example) · [Install the interpreter](#install-the-interpreter) · [Use it in your project](#use-it-in-your-project)

## Libraries

| Library | Changes in the fork | Repository |
| --- | --- | --- |
| Requests 2.34.2 | Reduces work when preparing cookies, query parameters and session settings. Reads long lines from streamed responses in segments. | [requests-on-steroids](https://github.com/DimaSerebrich/requests-on-steroids) |
| Jinja2 3.1.6 | Resolves template expressions such as `order.id` on plain dictionaries without raising an exception for each ordinary key. | [jinja2-on-steroids](https://github.com/DimaSerebrich/jinja2-on-steroids) |

Clone the workspace with its pinned library revisions. If you already have this checkout, run `git submodule update --init --recursive` after pulling.

```sh
git clone --depth 1 --recurse-submodules --shallow-submodules https://github.com/DimaSerebrich/python-on-steroids.git
cd python-on-steroids
python3 -m venv .venv
. .venv/bin/activate
python -m pip install ./libraries/requests ./libraries/jinja2
```

Use Python 3.10 or newer to install both libraries together. On Windows, activate the environment with `.\.venv\Scripts\Activate.ps1`. To install just one library, pass its directory to pip. Applications keep using `import requests` and `import jinja2`. [Library benchmarks and workflow](libraries/README.md)

## Results

| Data type | Measured improvement |
| --- | --- |
| [`int`](benchmarks/core-types/README.md#int) | Taking a 4,096-bit integer modulo 256 was **38.97× faster**. Converting the 201 compact integers in the order report to decimal strings took **36% less time**. |
| [`str`](benchmarks/core-types/README.md#str) | Counting spaces in short Ukrainian, Arabic, Hindi and Chinese strings was **1.41–1.44× faster**. |
| [`bytes`](benchmarks/core-types/README.md#bytes) | Counting one byte in a 64 KiB buffer was **4.40–4.42× faster**. Finding one byte in a 12-byte buffer was **1.22–1.24× faster**. |
| [`list`](benchmarks/core-types/README.md#list) | Comparing a 1,024-item list with itself was **61.04× faster**. Sorting a one-item list without a key was **1.24× faster**. |
| [`tuple`](benchmarks/core-types/README.md#tuple) | Comparing two tuples that share the same 128 item objects was **3.64× faster**. |
| [`dict`](benchmarks/core-types/README.md#dict) | Copying a one-key dictionary was **1.28× faster**. Comparing a dictionary with `{}` after deleting all 4,096 keys was **264.41× faster**. |
| [`set` and `frozenset`](benchmarks/core-types/README.md#set) | For 64 distinct integers, building a set from a list was **1.18× faster**, building one from a tuple was **1.24× faster**, and building a frozenset from that tuple was **1.20× faster**. |
| [`range`](benchmarks/core-types/README.md#range) | Checking `5432 in range(10000)` was **4.83× faster**. Looking up an item by positive index in a zero-based range was **2.18× faster**. |

These figures compare each operation before and after its corresponding CPython change on an Apple M4. The benchmark reports include the reference builds, input sizes, comparison screenshots and controls. [Built-in type benchmarks](benchmarks/core-types/README.md)

## Application example

Jinja2 is a third-party template engine. Rendering the same 100-order HTML report from a compiled template took **8.81% less time** on this fork than on stock CPython 3.15.3. Creating the environment, compiling the template and rendering it in one call took **2.49% less time**. Both interpreters used the same Jinja2 and MarkupSafe packages and produced identical HTML. [Jinja2 benchmark](benchmarks/applications/jinja2/README.md#upstream-comparison)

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
