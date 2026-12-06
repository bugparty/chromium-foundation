# Upstream patch inventory

Not yet audited. The selected NaïveProxy tree includes downstream modifications to Chromium; no Foundation decision to retain, remove, modify or isolate any individual patch has been made. A complete inventory must compare the pinned release with the corresponding Chromium release, document dependencies and associate decisions with executed validation.

Initial review risks: the upstream build disables file support and two memory-safety options, turns off NSS certificates and transport-security preload generation, and enables proxy-related flags. These are build settings, not yet classified source patches. Do not infer that direct HTTPS, certificate verification, or memory safety are adequate until tested and reviewed.

## Initial history leads (not yet audited)

| Commit | Stated purpose | Decision / validation |
| --- | --- | --- |
| 7d192bbd28 | Remove tests and minimize build | Pending; assess test dependency restoration |
| 64d2befbce, 72fb43f890 | Static Unix trust store and builtin verifier on Linux/Android | Pending; validate trust anchors and rejection of invalid certificates |
| 80305a0dcc | Force tunneling for all sockets | Pending; inspect behavior and direct connection tests |
| 0898b860cf | Pad HTTP/2 RST_STREAM frames | Pending; inspect ordinary HTTP/2 behavior |
| 4f502fdb8e, 6296dc59ff | HTTP/2 and HTTP/3 CONNECT fast open | Pending; assess dependencies and isolate if needed |

These are search leads from commit subjects, not a comprehensive patch inventory or completed security audit.

The description of `80305a0dcc` explicitly warns that forcing CONNECT breaks regular HTTP client sockets through HTTP/1 proxies. `e78d109a1d` later modifies the same behavior and `client_socket_pool.cc`; any change must examine both commits and their dependencies. Direct connections and ordinary HTTP proxy behavior both need independent tests.

| Foundation patch | Affected files | Purpose and decision | Validation |
| --- | --- | --- | --- |
| `0001-enable-root-extra-deps.patch` | `src/BUILD.gn` | Connect existing `root_extra_deps` to `gn_all`; retain for independent targets. | Foundation GN generation and smoke in Debug and Release; full graph audit pending. |
| `0002-gate-device-bound-key-dependency.patch` | `src/net/BUILD.gn` | Link `//components/unexportable_keys` only when device-bound sessions are enabled; retain provisionally. This avoids requiring absent crypto implementations when the feature is disabled, without adding an insecure provider. | Debug Foundation and upstream `naive` link; upstream HTTP/HTTPS proxy tests pass with device-bound sessions disabled. Enabled configuration remains untested. |

| `0003-linux-file-path-watcher.patch` | `src/base/BUILD.gn` | Include the shared FilePathWatcher implementation for Linux without turning on Blink; retain provisionally. | Linux inotify path and readable descriptor tests passed in Debug and Release; clean Debug build passed. Other platforms remain unchanged and untested. |

| `0001-restore-http-proxy-tunneling.patch` | `src/net/socket/client_socket_pool.cc` | Revert the final forced-CONNECT behavior from downstream `80305a0dcc` and `e78d109a1d`, restoring the Chromium condition for WebSockets. This intentionally changes NaïveProxy raw-socket behavior and is intended for Foundation. | Before patch, the fixture observed CONNECT and ordinary HTTP request failed with `-111`; after patch the proxy observed absolute-form GET, and direct HTTP, trusted HTTPS, rejected untrusted HTTPS, JSON POST and HTTP/2 smoke tests passed in Debug and Release. HTTPS via proxy, WebSockets and NaïveProxy raw-socket use are not validated. |

The upstream `23953c90e3` eMudhra intermediate blocklist change remains present in the pinned tree. It is security-relevant and has not been reverted. Full certificate-policy and blocklist audits are pending.

| `0002-remove-rst-padding.patch` | `src/net/spdy/spdy_session.cc` | Remove downstream `0898b860cf` padding that inserted a padded END_STREAM DATA frame ahead of HTTP/2 RST_STREAM. It was intended to disguise proxy reset traffic and also affected ordinary client streams. | A local h2 peer observed DATA before RST_STREAM before the patch; after the patch it observed RST_STREAM without that extra DATA. Full Debug and Release integration suites passed incrementally. Other proxy-specific HTTP/2 modifications remain unaudited. |
