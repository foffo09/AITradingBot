# Componenti di terze parti

Inventario generato da `scripts/third_party_notices.py` dai metadati dei pacchetti. **Non è una verifica legale**: licenze, NOTICE e obblighi di redistribuzione vanno controllati prima della distribuzione. Componenti con licenza non dichiarata nei metadati: nessuno.

Inventario della piattaforma di build. Il sidecar Windows x64 include anche `MetaTrader5` 5.0.6231 (MetaQuotes Ltd., modulo binario nativo `_core.cp311-win_amd64.pyd`). Licenza MIT: testo verificato il 27/11/2026 nel wheel `metatrader5-5.0.6231-cp311-cp311-win_amd64.whl` (sha256 1e0fb5e4…918f918d), riportato sotto e copiato anche nel sidecar (`--copy-metadata`). Il proprietario ha deciso di includerlo nell'installer (25/11/2026); rigenerare questo file su Windows prima di pubblicare l'installer.

> Copyright 2000-2025 MetaQuotes Ltd.
>
> Permission is hereby granted, free of charge, to any person obtaining a copy of this software and associated documentation files (the "Software"), to deal in the Software without restriction, including without limitation the rights to use, copy, modify, merge, publish, distribute, sublicense, and/or sell copies of the Software, and to permit persons to whom the Software is furnished to do so, subject to the following conditions:
>
> The above copyright notice and this permission notice shall be included in all copies or substantial portions of the Software.
>
> THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM, OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.

## Interfaccia (npm, produzione) (5)

| Componente | Versione | Licenza dichiarata | Scopo |
|---|---|---|---|
| fancy-canvas | 2.1.0 | MIT | disegno del grafico (dipendenza di lightweight-charts) |
| lightweight-charts | 5.3.0 | Apache-2.0 | grafico a candele e indicatori |
| react | 19.3.1 | MIT | interfaccia |
| react-dom | 19.3.1 | MIT | interfaccia nel browser/WebView |
| scheduler | 0.28.0 | MIT | aggiornamenti di React (dipendenza) |

## Servizio locale (Python, moduli inclusi dal sidecar) (44)

| Componente | Versione | Licenza dichiarata | Scopo |
|---|---|---|---|
| alpaca-py | 0.44.0 | Apache Software License | contesto Alpaca Paper, sola lettura |
| annotated-doc | 0.0.7 | MIT | dipendenza di FastAPI |
| annotated-types | 0.8.0 | MIT | dipendenza di pydantic |
| anyio | 4.16.0 | MIT | I/O asincrono di FastAPI |
| attrs | 26.1.0 | MIT | dipendenza indiretta; non usata direttamente dalla V1 |
| beautifulsoup4 | 4.15.0 | MIT License | dipendenza del codice legacy (yfinance); non usata dalla V1 |
| certifi | 2026.11.20 | Mozilla Public License 2.0 (MPL 2.0) | certificati TLS per le richieste HTTPS |
| cffi | 2.0.0 | MIT | dipendenza di cryptography |
| charset-normalizer | 3.4.7 | MIT | dipendenza di requests |
| click | 8.5.1 | BSD-3-Clause | riga di comando di uvicorn |
| cryptography | 50.0.2 | Apache-2.0 OR BSD-3-Clause | dipendenza indiretta (TLS e codice legacy); non usata direttamente dalla V1 |
| exchange_calendars | 4.13.3 | Apache-2.0 | calendari di borsa (dipendenza) |
| fastapi | 0.162.0 | MIT | API locale su 127.0.0.1 |
| h11 | 0.16.0 | MIT License | protocollo HTTP di uvicorn |
| idna | 3.18 | BSD-3-Clause | nomi di dominio (dipendenza) |
| korean_lunar_calendar | 0.4.0 | MIT | dipendenza di exchange_calendars |
| lxml | 6.1.3 | BSD-3-Clause | dipendenza del codice legacy (yfinance); non usata dalla V1 |
| markdown-it-py | 4.3.0 | MIT License | dipendenza di rich |
| mdurl | 0.1.2 | MIT License | dipendenza di markdown-it-py |
| numpy | 2.4.6 | BSD-3-Clause AND 0BSD AND MIT AND Zlib AND CC0-1.0 | calcolo numerico di pandas e indicatori |
| opentelemetry-api | 1.45.2 | Apache-2.0 | dipendenza dichiarata da FastAPI; solo API, nessun esportatore configurato |
| pandas | 3.0.6 | BSD License | candele, indicatori e backtest |
| pandas_market_calendars | 5.5.0 | MIT License | orari di borsa per le barre azionarie (Paper) |
| portalocker | 3.2.0 | BSD-3-Clause | blocco dei file dei registri locali (una sola scrittura alla volta) |
| pydantic | 2.14.1 | MIT | validazione di richieste e risposte |
| pydantic_core | 2.50.1 | MIT | motore di pydantic |
| Pygments | 2.21.0 | BSD-2-Clause | dipendenza di rich |
| pyluach | 2.3.0 | MIT License | dipendenza di exchange_calendars |
| python-dateutil | 4.0.0 | BSD-3-Clause | date di pandas |
| python-dotenv | 1.2.4 | BSD-3-Clause | lettura facoltativa del file .env di configurazione |
| pytz | 2026.6 | MIT License | fusi orari (dipendenza di pandas/alpaca-py) |
| requests | 2.34.2 | Apache Software License | HTTP verso Alpaca Paper |
| rich | 15.0.0 | MIT License | dipendenza indiretta (testo in console); non usata dalla V1 |
| sniffio | 1.3.1 | MIT License | dipendenza di anyio |
| soupsieve | 4.1.3 | MIT | dipendenza di beautifulsoup4 |
| starlette | 1.10.0 | BSD-3-Clause | base di FastAPI |
| tomli | 2.5.0 | MIT | dipendenza indiretta |
| toolz | 1.2.0 | BSD-3-Clause | dipendenza di exchange_calendars |
| typing-inspection | 0.4.5 | MIT | dipendenza di pydantic |
| typing_extensions | 4.16.0 | PSF-2.0 | compatibilità dei tipi (dipendenza) |
| urllib3 | 2.8.0 | MIT | dipendenza di requests |
| uvicorn | 0.54.0 | BSD-3-Clause | server HTTP locale |
| uvloop | 0.22.1 | Apache Software License | ciclo eventi di uvicorn (macOS) |
| websockets | 17.3 | BSD-3-Clause | dipendenza di uvicorn e alpaca-py |

## Shell desktop (Rust, piattaforma host) (238)

| Componente | Versione | Licenza dichiarata | Scopo |
|---|---|---|---|
| adler2 | 2.0.1 | 0BSD OR MIT OR Apache-2.0 | dipendenza della shell desktop Tauri 2 |
| aho-corasick | 1.1.5 | Unlicense OR MIT | dipendenza della shell desktop Tauri 2 |
| alloc-no-stdlib | 3.0.0 | BSD-3-Clause | dipendenza della shell desktop Tauri 2 |
| alloc-stdlib | 0.3.0 | BSD-3-Clause | dipendenza della shell desktop Tauri 2 |
| anyhow | 1.0.104 | MIT OR Apache-2.0 | dipendenza della shell desktop Tauri 2 |
| autocfg | 1.5.1 | Apache-2.0 OR MIT | dipendenza della shell desktop Tauri 2 |
| base64 | 0.21.7 | MIT OR Apache-2.0 | dipendenza della shell desktop Tauri 2 |
| base64 | 0.22.1 | MIT OR Apache-2.0 | dipendenza della shell desktop Tauri 2 |
| base64 | 0.23.1 | MIT OR Apache-2.0 | dipendenza della shell desktop Tauri 2 |
| bit-set | 0.8.0 | Apache-2.0 OR MIT | dipendenza della shell desktop Tauri 2 |
| bit-vec | 0.8.0 | Apache-2.0 OR MIT | dipendenza della shell desktop Tauri 2 |
| bitflags | 2.13.2 | MIT OR Apache-2.0 | dipendenza della shell desktop Tauri 2 |
| block-buffer | 0.12.1 | MIT OR Apache-2.0 | dipendenza della shell desktop Tauri 2 |
| block2 | 0.6.2 | MIT | dipendenza della shell desktop Tauri 2 |
| brotli | 9.1.3 | BSD-3-Clause AND MIT | dipendenza della shell desktop Tauri 2 |
| brotli-decompressor | 6.3.2 | BSD-3-Clause/MIT | dipendenza della shell desktop Tauri 2 |
| bs58 | 0.5.1 | MIT/Apache-2.0 | dipendenza della shell desktop Tauri 2 |
| byteorder | 1.5.0 | Unlicense OR MIT | dipendenza della shell desktop Tauri 2 |
| bytes | 1.12.1 | MIT | dipendenza della shell desktop Tauri 2 |
| camino | 1.2.6 | MIT OR Apache-2.0 | dipendenza della shell desktop Tauri 2 |
| cargo-platform | 0.1.9 | MIT OR Apache-2.0 | dipendenza della shell desktop Tauri 2 |
| cargo_metadata | 0.19.2 | MIT | dipendenza della shell desktop Tauri 2 |
| cargo_toml | 1.0.1 | Apache-2.0 OR MIT | dipendenza della shell desktop Tauri 2 |
| cc | 1.11.2 | MIT OR Apache-2.0 | dipendenza della shell desktop Tauri 2 |
| cfb | 0.14.0 | MIT | dipendenza della shell desktop Tauri 2 |
| cfg-if | 1.0.5 | MIT OR Apache-2.0 | dipendenza della shell desktop Tauri 2 |
| chrono | 0.4.45 | MIT OR Apache-2.0 | dipendenza della shell desktop Tauri 2 |
| const-oid | 0.10.3 | Apache-2.0 OR MIT | dipendenza della shell desktop Tauri 2 |
| cookie | 0.18.3 | MIT OR Apache-2.0 | dipendenza della shell desktop Tauri 2 |
| core-foundation | 0.10.1 | MIT OR Apache-2.0 | dipendenza della shell desktop Tauri 2 |
| core-foundation-sys | 0.8.7 | MIT OR Apache-2.0 | dipendenza della shell desktop Tauri 2 |
| core-graphics | 0.25.0 | MIT OR Apache-2.0 | dipendenza della shell desktop Tauri 2 |
| core-graphics-types | 0.2.0 | MIT OR Apache-2.0 | dipendenza della shell desktop Tauri 2 |
| cpufeatures | 0.3.1 | MIT OR Apache-2.0 | dipendenza della shell desktop Tauri 2 |
| crc32fast | 1.5.5 | MIT OR Apache-2.0 | dipendenza della shell desktop Tauri 2 |
| crossbeam-channel | 0.5.17 | MIT OR Apache-2.0 | dipendenza della shell desktop Tauri 2 |
| crossbeam-utils | 0.8.23 | MIT OR Apache-2.0 | dipendenza della shell desktop Tauri 2 |
| crypto-common | 0.2.2 | MIT OR Apache-2.0 | dipendenza della shell desktop Tauri 2 |
| cssparser | 0.37.0 | MPL-2.0 | dipendenza della shell desktop Tauri 2 |
| cssparser-macros | 0.7.1 | MPL-2.0 | dipendenza della shell desktop Tauri 2 |
| ctor | 1.0.14 | Apache-2.0 OR MIT | dipendenza della shell desktop Tauri 2 |
| darling | 0.23.0 | MIT | dipendenza della shell desktop Tauri 2 |
| darling_core | 0.23.0 | MIT | dipendenza della shell desktop Tauri 2 |
| darling_macro | 0.23.0 | MIT | dipendenza della shell desktop Tauri 2 |
| deranged | 0.5.9 | MIT OR Apache-2.0 | dipendenza della shell desktop Tauri 2 |
| derive_more | 2.1.1 | MIT | dipendenza della shell desktop Tauri 2 |
| derive_more-impl | 2.1.1 | MIT | dipendenza della shell desktop Tauri 2 |
| digest | 0.11.3 | MIT OR Apache-2.0 | dipendenza della shell desktop Tauri 2 |
| dirs | 7.0.0 | MIT OR Apache-2.0 | dipendenza della shell desktop Tauri 2 |
| dirs-sys | 0.5.0 | MIT OR Apache-2.0 | dipendenza della shell desktop Tauri 2 |
| dispatch2 | 0.3.1 | Zlib OR Apache-2.0 OR MIT | dipendenza della shell desktop Tauri 2 |
| displaydoc | 0.2.7 | MIT OR Apache-2.0 | dipendenza della shell desktop Tauri 2 |
| dom_query | 0.28.0 | MIT | dipendenza della shell desktop Tauri 2 |
| dpi | 0.1.2 | Apache-2.0 AND MIT | dipendenza della shell desktop Tauri 2 |
| dtoa | 1.0.11 | MIT OR Apache-2.0 | dipendenza della shell desktop Tauri 2 |
| dtoa-short | 0.3.5 | MPL-2.0 | dipendenza della shell desktop Tauri 2 |
| dunce | 1.0.5 | CC0-1.0 OR MIT-0 OR Apache-2.0 | dipendenza della shell desktop Tauri 2 |
| dyn-clone | 1.0.20 | MIT OR Apache-2.0 | dipendenza della shell desktop Tauri 2 |
| embed-resource | 3.0.12 | MIT | dipendenza della shell desktop Tauri 2 |
| embed_plist | 1.2.2 | MIT OR Apache-2.0 | dipendenza della shell desktop Tauri 2 |
| equivalent | 1.0.3 | Apache-2.0 OR MIT | dipendenza della shell desktop Tauri 2 |
| erased-serde | 0.4.11 | MIT OR Apache-2.0 | dipendenza della shell desktop Tauri 2 |
| fastrand | 2.5.0 | Apache-2.0 OR MIT | dipendenza della shell desktop Tauri 2 |
| fdeflate | 0.3.7 | MIT OR Apache-2.0 | dipendenza della shell desktop Tauri 2 |
| find-msvc-tools | 0.1.15 | MIT OR Apache-2.0 | dipendenza della shell desktop Tauri 2 |
| flate2 | 1.1.11 | MIT OR Apache-2.0 | dipendenza della shell desktop Tauri 2 |
| fnv | 1.0.7 | Apache-2.0 / MIT | dipendenza della shell desktop Tauri 2 |
| foldhash | 0.2.0 | Zlib | dipendenza della shell desktop Tauri 2 |
| foreign-types | 0.5.0 | MIT/Apache-2.0 | dipendenza della shell desktop Tauri 2 |
| foreign-types-macros | 0.2.4 | MIT/Apache-2.0 | dipendenza della shell desktop Tauri 2 |
| foreign-types-shared | 0.3.1 | MIT/Apache-2.0 | dipendenza della shell desktop Tauri 2 |
| form_urlencoded | 1.2.3 | MIT OR Apache-2.0 | dipendenza della shell desktop Tauri 2 |
| getrandom | 0.3.4 | MIT OR Apache-2.0 | dipendenza della shell desktop Tauri 2 |
| getrandom | 0.4.3 | MIT OR Apache-2.0 | dipendenza della shell desktop Tauri 2 |
| glob | 0.3.4 | MIT OR Apache-2.0 | dipendenza della shell desktop Tauri 2 |
| hashbrown | 0.12.3 | MIT OR Apache-2.0 | dipendenza della shell desktop Tauri 2 |
| hashbrown | 0.17.1 | MIT OR Apache-2.0 | dipendenza della shell desktop Tauri 2 |
| heck | 0.5.0 | MIT OR Apache-2.0 | dipendenza della shell desktop Tauri 2 |
| hex | 0.4.3 | MIT OR Apache-2.0 | dipendenza della shell desktop Tauri 2 |
| html5ever | 0.39.0 | MIT OR Apache-2.0 | dipendenza della shell desktop Tauri 2 |
| http | 1.5.0 | MIT OR Apache-2.0 | dipendenza della shell desktop Tauri 2 |
| hybrid-array | 0.4.15 | MIT OR Apache-2.0 | dipendenza della shell desktop Tauri 2 |
| iana-time-zone | 0.1.65 | MIT OR Apache-2.0 | dipendenza della shell desktop Tauri 2 |
| ico | 0.6.0 | MIT | dipendenza della shell desktop Tauri 2 |
| icu_collections | 2.4.0 | Unicode-3.0 | dipendenza della shell desktop Tauri 2 |
| icu_locale_core | 2.4.0 | Unicode-3.0 | dipendenza della shell desktop Tauri 2 |
| icu_normalizer | 2.4.0 | Unicode-3.0 | dipendenza della shell desktop Tauri 2 |
| icu_normalizer_data | 2.4.0 | Unicode-3.0 | dipendenza della shell desktop Tauri 2 |
| icu_properties | 2.4.0 | Unicode-3.0 | dipendenza della shell desktop Tauri 2 |
| icu_properties_data | 2.4.0 | Unicode-3.0 | dipendenza della shell desktop Tauri 2 |
| icu_provider | 2.4.0 | Unicode-3.0 | dipendenza della shell desktop Tauri 2 |
| ident_case | 1.0.1 | MIT/Apache-2.0 | dipendenza della shell desktop Tauri 2 |
| idna | 1.1.0 | MIT OR Apache-2.0 | nomi di dominio (dipendenza) |
| idna_adapter | 1.2.2 | Apache-2.0 OR MIT | dipendenza della shell desktop Tauri 2 |
| indexmap | 1.9.3 | Apache-2.0 OR MIT | dipendenza della shell desktop Tauri 2 |
| indexmap | 2.14.2 | Apache-2.0 OR MIT | dipendenza della shell desktop Tauri 2 |
| infer | 0.22.0 | MIT | dipendenza della shell desktop Tauri 2 |
| itoa | 1.0.19 | MIT OR Apache-2.0 | dipendenza della shell desktop Tauri 2 |
| jiff | 0.2.46 | Unlicense OR MIT | dipendenza della shell desktop Tauri 2 |
| jiff-core | 0.1.8 | Unlicense OR MIT | dipendenza della shell desktop Tauri 2 |
| json-patch | 4.2.0 | MIT/Apache-2.0 | dipendenza della shell desktop Tauri 2 |
| jsonptr | 0.7.1 | MIT OR Apache-2.0 | dipendenza della shell desktop Tauri 2 |
| keyboard-types | 0.8.3 | MIT OR Apache-2.0 | dipendenza della shell desktop Tauri 2 |
| libc | 0.2.191 | MIT OR Apache-2.0 | dipendenza della shell desktop Tauri 2 |
| litemap | 0.8.3 | Unicode-3.0 | dipendenza della shell desktop Tauri 2 |
| lock_api | 0.4.14 | MIT OR Apache-2.0 | dipendenza della shell desktop Tauri 2 |
| log | 0.4.35 | MIT OR Apache-2.0 | dipendenza della shell desktop Tauri 2 |
| markup5ever | 0.39.0 | MIT OR Apache-2.0 | dipendenza della shell desktop Tauri 2 |
| memchr | 2.8.3 | Unlicense OR MIT | dipendenza della shell desktop Tauri 2 |
| mime | 0.3.18 | MIT OR Apache-2.0 | dipendenza della shell desktop Tauri 2 |
| miniz_oxide | 0.8.9 | MIT OR Zlib OR Apache-2.0 | dipendenza della shell desktop Tauri 2 |
| miniz_oxide | 0.9.1 | MIT OR Zlib OR Apache-2.0 | dipendenza della shell desktop Tauri 2 |
| mio | 1.2.5 | MIT | dipendenza della shell desktop Tauri 2 |
| muda | 0.20.0 | Apache-2.0 OR MIT | dipendenza della shell desktop Tauri 2 |
| new_debug_unreachable | 1.0.6 | MIT | dipendenza della shell desktop Tauri 2 |
| num-conv | 0.2.2 | MIT OR Apache-2.0 | dipendenza della shell desktop Tauri 2 |
| num-traits | 0.2.19 | MIT OR Apache-2.0 | dipendenza della shell desktop Tauri 2 |
| objc2 | 0.6.5 | MIT | dipendenza della shell desktop Tauri 2 |
| objc2-app-kit | 0.3.2 | Zlib OR Apache-2.0 OR MIT | dipendenza della shell desktop Tauri 2 |
| objc2-core-foundation | 0.3.2 | Zlib OR Apache-2.0 OR MIT | dipendenza della shell desktop Tauri 2 |
| objc2-core-graphics | 0.3.2 | Zlib OR Apache-2.0 OR MIT | dipendenza della shell desktop Tauri 2 |
| objc2-encode | 4.1.0 | MIT | dipendenza della shell desktop Tauri 2 |
| objc2-exception-helper | 0.1.1 | Zlib OR Apache-2.0 OR MIT | dipendenza della shell desktop Tauri 2 |
| objc2-foundation | 0.3.2 | MIT | dipendenza della shell desktop Tauri 2 |
| objc2-io-surface | 0.3.2 | Zlib OR Apache-2.0 OR MIT | dipendenza della shell desktop Tauri 2 |
| objc2-quartz-core | 0.3.2 | Zlib OR Apache-2.0 OR MIT | dipendenza della shell desktop Tauri 2 |
| objc2-web-kit | 0.3.2 | Zlib OR Apache-2.0 OR MIT | dipendenza della shell desktop Tauri 2 |
| once_cell | 1.21.4 | MIT OR Apache-2.0 | dipendenza della shell desktop Tauri 2 |
| option-ext | 0.2.0 | MPL-2.0 | dipendenza della shell desktop Tauri 2 |
| parking_lot | 0.12.5 | MIT OR Apache-2.0 | dipendenza della shell desktop Tauri 2 |
| parking_lot_core | 0.9.12 | MIT OR Apache-2.0 | dipendenza della shell desktop Tauri 2 |
| percent-encoding | 2.3.2 | MIT OR Apache-2.0 | dipendenza della shell desktop Tauri 2 |
| phf | 0.13.1 | MIT | dipendenza della shell desktop Tauri 2 |
| phf_codegen | 0.13.1 | MIT | dipendenza della shell desktop Tauri 2 |
| phf_generator | 0.13.1 | MIT | dipendenza della shell desktop Tauri 2 |
| phf_macros | 0.13.1 | MIT | dipendenza della shell desktop Tauri 2 |
| phf_shared | 0.13.1 | MIT | dipendenza della shell desktop Tauri 2 |
| pin-project-lite | 0.2.17 | Apache-2.0 OR MIT | dipendenza della shell desktop Tauri 2 |
| plist | 1.10.3 | MIT | dipendenza della shell desktop Tauri 2 |
| png | 0.18.1 | MIT OR Apache-2.0 | dipendenza della shell desktop Tauri 2 |
| potential_utf | 0.1.6 | Unicode-3.0 | dipendenza della shell desktop Tauri 2 |
| powerfmt | 0.2.1 | MIT OR Apache-2.0 | dipendenza della shell desktop Tauri 2 |
| precomputed-hash | 0.1.1 | MIT | dipendenza della shell desktop Tauri 2 |
| proc-macro2 | 1.0.107 | MIT OR Apache-2.0 | dipendenza della shell desktop Tauri 2 |
| quick-xml | 0.42.0 | MIT | dipendenza della shell desktop Tauri 2 |
| quote | 1.0.47 | MIT OR Apache-2.0 | dipendenza della shell desktop Tauri 2 |
| raw-window-handle | 0.6.2 | MIT OR Apache-2.0 OR Zlib | dipendenza della shell desktop Tauri 2 |
| ref-cast | 1.0.27 | MIT OR Apache-2.0 | dipendenza della shell desktop Tauri 2 |
| ref-cast-impl | 1.0.27 | MIT OR Apache-2.0 | dipendenza della shell desktop Tauri 2 |
| regex | 1.13.1 | MIT OR Apache-2.0 | dipendenza della shell desktop Tauri 2 |
| regex-automata | 0.4.18 | MIT OR Apache-2.0 | dipendenza della shell desktop Tauri 2 |
| regex-syntax | 0.8.11 | MIT OR Apache-2.0 | dipendenza della shell desktop Tauri 2 |
| rustc-hash | 2.1.3 | Apache-2.0 OR MIT | dipendenza della shell desktop Tauri 2 |
| rustc_version | 0.4.1 | MIT OR Apache-2.0 | dipendenza della shell desktop Tauri 2 |
| same-file | 1.0.6 | Unlicense/MIT | dipendenza della shell desktop Tauri 2 |
| schemars | 0.8.22 | MIT | dipendenza della shell desktop Tauri 2 |
| schemars | 0.9.0 | MIT | dipendenza della shell desktop Tauri 2 |
| schemars | 1.2.3 | MIT | dipendenza della shell desktop Tauri 2 |
| schemars_derive | 0.8.22 | MIT | dipendenza della shell desktop Tauri 2 |
| scopeguard | 1.2.0 | MIT OR Apache-2.0 | dipendenza della shell desktop Tauri 2 |
| selectors | 0.38.0 | MPL-2.0 | dipendenza della shell desktop Tauri 2 |
| semver | 1.0.28 | MIT OR Apache-2.0 | dipendenza della shell desktop Tauri 2 |
| serde | 1.0.229 | MIT OR Apache-2.0 | dipendenza della shell desktop Tauri 2 |
| serde-untagged | 0.1.9 | MIT OR Apache-2.0 | dipendenza della shell desktop Tauri 2 |
| serde_core | 1.0.229 | MIT OR Apache-2.0 | dipendenza della shell desktop Tauri 2 |
| serde_derive | 1.0.229 | MIT OR Apache-2.0 | dipendenza della shell desktop Tauri 2 |
| serde_derive_internals | 0.29.1 | MIT OR Apache-2.0 | dipendenza della shell desktop Tauri 2 |
| serde_json | 1.0.157 | MIT OR Apache-2.0 | JSON nella shell desktop |
| serde_repr | 0.1.21 | MIT OR Apache-2.0 | dipendenza della shell desktop Tauri 2 |
| serde_spanned | 1.1.3 | MIT OR Apache-2.0 | dipendenza della shell desktop Tauri 2 |
| serde_with | 3.22.0 | MIT OR Apache-2.0 | dipendenza della shell desktop Tauri 2 |
| serde_with_macros | 3.22.0 | MIT OR Apache-2.0 | dipendenza della shell desktop Tauri 2 |
| serialize-to-javascript | 0.1.2 | MIT OR Apache-2.0 | dipendenza della shell desktop Tauri 2 |
| serialize-to-javascript-impl | 0.1.2 | MIT OR Apache-2.0 | dipendenza della shell desktop Tauri 2 |
| servo_arc | 0.4.3 | MIT OR Apache-2.0 | dipendenza della shell desktop Tauri 2 |
| sha2 | 0.11.1 | MIT OR Apache-2.0 | dipendenza della shell desktop Tauri 2 |
| shlex | 2.0.1 | MIT OR Apache-2.0 | dipendenza della shell desktop Tauri 2 |
| simd-adler32 | 0.3.10 | MIT | dipendenza della shell desktop Tauri 2 |
| siphasher | 1.0.4 | MIT OR Apache-2.0 | dipendenza della shell desktop Tauri 2 |
| smallvec | 1.16.5 | MIT OR Apache-2.0 | dipendenza della shell desktop Tauri 2 |
| socket2 | 0.6.5 | MIT OR Apache-2.0 | dipendenza della shell desktop Tauri 2 |
| stable_deref_trait | 1.2.1 | MIT OR Apache-2.0 | dipendenza della shell desktop Tauri 2 |
| static_vcruntime | 3.0.0 | MIT OR Apache-2.0 OR Zlib | dipendenza della shell desktop Tauri 2 |
| string_cache | 0.9.0 | MIT OR Apache-2.0 | dipendenza della shell desktop Tauri 2 |
| string_cache_codegen | 0.6.1 | MIT OR Apache-2.0 | dipendenza della shell desktop Tauri 2 |
| strsim | 0.11.1 | MIT | dipendenza della shell desktop Tauri 2 |
| swift-rs | 1.0.9 | MIT OR Apache-2.0 | dipendenza della shell desktop Tauri 2 |
| syn | 2.0.119 | MIT OR Apache-2.0 | dipendenza della shell desktop Tauri 2 |
| syn | 3.0.10 | MIT OR Apache-2.0 | dipendenza della shell desktop Tauri 2 |
| synstructure | 0.14.0 | MIT | dipendenza della shell desktop Tauri 2 |
| tao | 0.37.2 | Apache-2.0 | dipendenza della shell desktop Tauri 2 |
| tauri | 2.12.6 | Apache-2.0 OR MIT | shell desktop |
| tauri-build | 2.7.5 | Apache-2.0 OR MIT | dipendenza della shell desktop Tauri 2 |
| tauri-codegen | 2.7.5 | Apache-2.0 OR MIT | dipendenza della shell desktop Tauri 2 |
| tauri-macros | 2.7.5 | Apache-2.0 OR MIT | dipendenza della shell desktop Tauri 2 |
| tauri-runtime | 2.12.3 | Apache-2.0 OR MIT | dipendenza della shell desktop Tauri 2 |
| tauri-runtime-wry | 2.12.4 | Apache-2.0 OR MIT | dipendenza della shell desktop Tauri 2 |
| tauri-utils | 2.10.3 | Apache-2.0 OR MIT | dipendenza della shell desktop Tauri 2 |
| tauri-winres | 0.3.7 | MIT | dipendenza della shell desktop Tauri 2 |
| tendril | 0.5.1 | MIT OR Apache-2.0 | dipendenza della shell desktop Tauri 2 |
| thiserror | 2.0.21 | MIT OR Apache-2.0 | dipendenza della shell desktop Tauri 2 |
| thiserror-impl | 2.0.21 | MIT OR Apache-2.0 | dipendenza della shell desktop Tauri 2 |
| time | 0.3.55 | MIT OR Apache-2.0 | dipendenza della shell desktop Tauri 2 |
| time-core | 0.1.9 | MIT OR Apache-2.0 | dipendenza della shell desktop Tauri 2 |
| time-macros | 0.2.32 | MIT OR Apache-2.0 | dipendenza della shell desktop Tauri 2 |
| tinystr | 0.8.5 | Unicode-3.0 | dipendenza della shell desktop Tauri 2 |
| tinyvec | 1.13.3 | Zlib OR Apache-2.0 OR MIT | dipendenza della shell desktop Tauri 2 |
| tokio | 1.54.1 | MIT | dipendenza della shell desktop Tauri 2 |
| toml | 1.2.1+spec-1.1.0 | MIT OR Apache-2.0 | dipendenza della shell desktop Tauri 2 |
| toml_datetime | 1.1.3+spec-1.1.0 | MIT OR Apache-2.0 | dipendenza della shell desktop Tauri 2 |
| toml_parser | 1.1.5+spec-1.1.0 | MIT OR Apache-2.0 | dipendenza della shell desktop Tauri 2 |
| toml_writer | 1.2.0+spec-1.1.0 | MIT OR Apache-2.0 | dipendenza della shell desktop Tauri 2 |
| tray-icon | 0.25.1 | MIT OR Apache-2.0 | dipendenza della shell desktop Tauri 2 |
| typeid | 1.0.3 | MIT OR Apache-2.0 | dipendenza della shell desktop Tauri 2 |
| typenum | 1.20.1 | MIT OR Apache-2.0 | dipendenza della shell desktop Tauri 2 |
| unicode-ident | 1.0.27 | (MIT OR Apache-2.0) AND Unicode-3.0 | dipendenza della shell desktop Tauri 2 |
| url | 2.5.9 | MIT OR Apache-2.0 | dipendenza della shell desktop Tauri 2 |
| urlpattern | 0.6.0 | MIT | dipendenza della shell desktop Tauri 2 |
| utf8_iter | 1.1.0 | Apache-2.0 OR MIT | dipendenza della shell desktop Tauri 2 |
| utf_types | 1.0.0 | Apache-2.0 OR MIT | dipendenza della shell desktop Tauri 2 |
| uuid | 1.29.2 | Apache-2.0 OR MIT | dipendenza della shell desktop Tauri 2 |
| version_check | 0.9.5 | MIT/Apache-2.0 | dipendenza della shell desktop Tauri 2 |
| walkdir | 2.5.0 | Unlicense/MIT | dipendenza della shell desktop Tauri 2 |
| web-time | 1.1.0 | MIT OR Apache-2.0 | dipendenza della shell desktop Tauri 2 |
| web_atoms | 0.2.6 | MIT OR Apache-2.0 | dipendenza della shell desktop Tauri 2 |
| window-vibrancy | 0.8.1 | Apache-2.0 OR MIT | dipendenza della shell desktop Tauri 2 |
| winnow | 1.0.5 | MIT | dipendenza della shell desktop Tauri 2 |
| writeable | 0.6.4 | Unicode-3.0 | dipendenza della shell desktop Tauri 2 |
| wry | 0.57.2 | Apache-2.0 OR MIT | dipendenza della shell desktop Tauri 2 |
| yoke | 0.8.4 | Unicode-3.0 | dipendenza della shell desktop Tauri 2 |
| yoke-derive | 0.8.4 | Unicode-3.0 | dipendenza della shell desktop Tauri 2 |
| zerofrom | 0.1.8 | Unicode-3.0 | dipendenza della shell desktop Tauri 2 |
| zerofrom-derive | 0.1.8 | Unicode-3.0 | dipendenza della shell desktop Tauri 2 |
| zerotrie | 0.2.5 | Unicode-3.0 | dipendenza della shell desktop Tauri 2 |
| zerovec | 0.11.9 | Unicode-3.0 | dipendenza della shell desktop Tauri 2 |
| zerovec-derive | 0.11.7 | Unicode-3.0 | dipendenza della shell desktop Tauri 2 |
| zlib-rs | 0.6.8 | Zlib | dipendenza della shell desktop Tauri 2 |
| zmij | 1.0.23 | MIT | dipendenza della shell desktop Tauri 2 |


## Portachiavi di sistema (facoltativo, solo Windows, aggiunto il 14/12/2026)

Installati con `packaging/backend/requirements-mt5.txt` e inclusi nel sidecar solo se presenti. Servono solo a ricordare la password del conto Demo MT5 nella Gestione credenziali di Windows (blocco B2).

| Libreria | Versione | Licenza | Scopo |
|---|---|---|---|
| keyring | 25.7.0 | MIT | accesso al portachiavi di sistema |
| pywin32-ctypes | 0.2.3 | BSD-3-Clause | backend Windows di keyring |
| jaraco.classes | 3.4.0 | MIT | dipendenza di keyring |
| jaraco.context | 6.1.2 | MIT | dipendenza di keyring |
| jaraco.functools | 4.6.0 | MIT | dipendenza di keyring |
| more-itertools | 11.2.1 | MIT | dipendenza di jaraco.functools |
| importlib-metadata | 10.2.0 | Apache-2.0 | ricerca dei backend di keyring |
| zipp | 4.1.2 | MIT | dipendenza di importlib-metadata |
| lazy-importer | 0.1.0 | Apache-2.0 | dipendenza di importlib-metadata |
| backports.tarfile | 1.2.0 | MIT | dipendenza di jaraco.context (Python < 3.12) |
