# Interface font assets

Unmodified original font binaries served from TaoHub, without a font CDN.
Noto Sans TC / JP are the upstream regional variable TTF subsets (not local
subsetting); LXGW WenKai Regular is the original v1.530 release TTF.
See SOURCE.json for pinned source URLs, revision, byte sizes and SHA256.
Noto-OFL.txt and LXGW-OFL.txt retain the complete upstream copyright and OFL.
Fonts may be bundled under their OFL conditions; they are copyrighted open
fonts, not public-domain or copyright-free fonts. No macOS font is redistributed.
Local macOS / Linux choices only reference installed fonts, with fallbacks.

CSS uses unicode-range aliases of these same files to separate Latin, Han and
kana. An explicit Japanese language tag (or Japanese interface language) selects
the Japanese Han face. Untagged kanji cannot reliably be identified as Chinese
or Japanese. Font files themselves are unchanged, with no renamed/subset build.
Only the selected faces load; font-display: swap keeps text visible while loading.
Captions and BML/MHEG retain their independent fonts and layout.

Interface display converts fullwidth Latin letters and digits (Ａ–Ｚ, ａ–ｚ,
０–９) to their ASCII forms, including dynamically inserted programme/channel
labels. This lets the English/Latin font handle them without modifying fonts.
Chinese/Japanese characters, fullwidth punctuation, upstream stored text, form
values/editable text, captions and embedded broadcast documents remain intact.

## English choices

Arial and Times New Roman reference the visitor's installed original fonts.
If unavailable they load bundled Liberation Sans / Serif respectively.
Liberation choices always load the bundled face, for consistent cross-device
font selection. They are metric-compatible alternatives, not identical copies
of Arial / Times New Roman. All four choices are English / Latin only.
Liberation 2.1.5 binaries (all four styles for Sans and Serif) and full package
copyright / OFL are copied unchanged from Ubuntu fonts-liberation
1:2.1.5-3build1; SOURCE.json records upstream / distribution origin and hashes.
Site defaults apply to inheriting users of that same TaoHub instance, not other
instances or accounts with overrides. No proprietary font binary is included.
