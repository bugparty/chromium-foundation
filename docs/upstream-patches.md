# Upstream patch inventory

Not yet audited. The selected NaïveProxy tree includes downstream modifications to Chromium; no Foundation decision to retain, remove, modify or isolate any individual patch has been made. A complete inventory must compare the pinned release with the corresponding Chromium release, document dependencies and associate decisions with executed validation.

Initial review risks: the upstream build disables file support and two memory-safety options, turns off NSS certificates and transport-security preload generation, and enables proxy-related flags. These are build settings, not yet classified source patches. Do not infer that direct HTTPS, certificate verification, or memory safety are adequate until tested and reviewed.
