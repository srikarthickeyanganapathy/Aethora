# Third-party notices and distribution checklist

The [MIT license](../LICENSE) covers original MOM TV code. Third-party software, trademarks, logos and artwork retain their own terms. MOM TV is independent of the services shown in the launcher.

## Build evidence

The Windows build validates all 34 pins in requirements-build.lock. It embeds NOTICE.txt with the MOM TV license, Python notices, licenses from installed packages, the PyPNG source header, Aethvyr, Shaka Player (Apache 2.0) and Anime4K (MIT). The report includes build-only tools and is available separately in the review workflow. The website uses local DM Sans and Manrope fonts with their respective OFL notices in site/.

The reviewed Windows PyAV 19.1.0 build reports LGPL version 3 or later for libavcodec. Check all native dependencies in the final package, preserve applicable notices and document corresponding source and relinking options before any signed distribution.

## Dependency review

- Aethvyr 2.10.6 includes an MIT notice. Preserve it and inspect bundled playback libraries and notices separately.
- Local package metadata identifies aiortc, PyAV, websockets and qrcode as BSD-family, windows-capture as MIT, Pillow as MIT-CMU and cryptography as Apache-2.0 or BSD. Verify the exact versions and native libraries in each final binary.
- Review pystray's LGPLv3 obligations, PyInstaller's GPL bootloader exception and FFmpeg libraries shipped with PyAV or OpenCV. Check source availability, relinking requirements, modifications and notices before distribution.
- Review redistribution rights for the service artwork under `web/brand-*`, icons and other third-party assets. Public availability does not confer redistribution rights. Replace or exclude anything without adequate permission.
- Historical model notices are archived. They do not license MOM TV. No voice model is needed for the current builds.

This is a preliminary inventory, not legal clearance. Recheck [SignPath Foundation's requirements](https://signpath.org/terms) before applying.
