# Third-party notices and distribution checklist

The [MIT license](../LICENSE) covers original MOM TV code. Third-party software, trademarks, logos and artwork retain their own terms. MOM TV is independent of the services shown in the launcher.

## Dependency review

- Aethvyr 2.10.6 includes an MIT notice. Preserve it and inspect bundled playback libraries and notices separately.
- Local package metadata identifies aiortc, PyAV, websockets and qrcode as BSD-family, windows-capture as MIT, Pillow as MIT-CMU and cryptography as Apache-2.0 or BSD. Verify the exact versions and native libraries in each final binary.
- Review pystray's LGPLv3 obligations, PyInstaller's GPL bootloader exception and FFmpeg libraries shipped with PyAV or OpenCV. Check source availability, relinking requirements, modifications and notices before distribution.
- Review redistribution rights for the service artwork under `web/brand-*`, icons and other third-party assets. Public availability does not confer redistribution rights. Replace or exclude anything without adequate permission.
- Historical model notices are archived. They do not license MOM TV. No voice model is needed for the current builds.

This is a preliminary inventory, not legal clearance. Recheck [SignPath Foundation's requirements](https://signpath.org/terms) before applying.
