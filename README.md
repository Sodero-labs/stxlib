# stxlib

**stxlib** is a robust and lightweight Python communication wrapper and helper library. It is designed to facilitate seamless Remote Procedure Call (RPC) and data streaming communications across various network protocols.

By abstracting complex network interactions, `stxlib` provides developers with a clean, unified interface to build scalable clients and servers effortlessly.

## 🌟 Key Features

* **Multi-Protocol JSON-RPC 2.0:** Built-in support for TCP, UDP, ZeroMQ, WebSockets, and HTTP.
* **Stream Management:** Efficient real-time data streaming over WebSockets and ZMQ.
* **Unified Client/Server Interface:** Simplifies network communication with consistent `call`, `ping`, and `transact` methods.
* **Robust Utilities:** Includes an out-of-the-box configuration manager (YAML) and a thread-safe, colorful logging system.
* **Async & Sync Support:** Flexible communication interfaces tailored for both asynchronous and synchronous execution contexts.

## 📦 Installation

First, clone the repository to your local machine:

```bash
git clone [https://github.com/Sodero-labs/stxlib.git](https://github.com/Sodero-labs/stxlib.git)
cd stxlib
```

Then, install the package using `pip`. For a standard installation, run:

```bash
pip install .
```

If you plan to modify the code or contribute to development, install it in editable mode:

```bash
pip install -e .
```

### Dependencies

`stxlib` relies on the following robust libraries to handle modern network and utility operations:

* `PyYAML` (>=6.0)
* `rich` (>=13.0.0)
* `aiohttp` (>=3.8.0)
* `fastapi` (>=0.100.0)
* `uvicorn` (>=0.23.0)
* `pyzmq` (>=25.0.0)

*(These will be automatically installed when installing `stxlib`.)*

## 📄 License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details. Copyright (c) 2026 Sodero Inc.