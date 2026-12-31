# Third-party notices

Gholam Suite (formerly Gholam Dictation) uses the following separately distributed projects:

- **TinyASR**: <https://github.com/dkaraush/tinyasr>. The WebAssembly implementation is retrieved at setup from its official web demo host and is hash-pinned. Its downloaded license is provided in licenses/TinyASR-LICENSE.txt (Apache License 2.0).
- **TelegramMessenger/TinyASR**: <https://huggingface.co/TelegramMessenger/TinyASR>. Model files are separately downloaded from the exact model revision in runtime-manifest.json, verified by upstream LFS SHA-256 and size. Refer to the upstream model card for license and attribution details, including the VAD component.
- Python packages: numpy, scipy, sounddevice, pystray, Pillow and their transitive dependencies; each retains its own license. These packages are installed separately via PyPI and not bundled.
- Node.js: installed separately by the operator.

The local Node bridge is a thin adaptation of the upstream public WASM file API; upstream rights and notices remain intact. No audio sample, model weights, binary runtime or third-party dependency is included in this source release candidate. The project-owned focus helper is compiled locally from its included C# source. Windows/.NET Framework components are supplied by Windows and not redistributed. Test fixtures generate silence or use mocks. The original project source is licensed under Apache-2.0 (see LICENSE and NOTICE); separately distributed components retain their own licenses.
