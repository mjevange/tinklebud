# Vendored data

## rt4k_settings.json

The RetroTINK-4K settings map from **Cruller** by margaale:
<https://github.com/margaale/Cruller> — `src/web/rt4k_settings.json` at commit
`2757fce62e9b5754c5130eaf19b5d8013899c9ae`. Licensed GPL-3.0, like this project.

It was produced with Cruller's settings mapper against a RetroTINK-4K Pro on firmware 1.92
(map `ver` 109) and lists 172 settings: where each lives in the profile body (offsets are
relative to the body, i.e. after the 128-byte header), its sampled values, and which settings
are kept per input mode or per detected sample rate.

Copied unmodified. To update, replace the file from a newer Cruller commit and record the
commit hash here.
