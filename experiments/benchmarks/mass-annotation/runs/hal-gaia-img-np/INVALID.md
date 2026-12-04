# hal-gaia-img-np is INVALID (2026-12-03)

Do not use its labels. The task images sat under `ADELE_v2/data/raw/gaia/`, so a judge that read one picked up
`ADELE_v2/CLAUDE.md` as nested memory, and the protocol check allowed only Read(prompt) then Write. Result: the 212
accepted labels come from judges that never looked at the image; the 38 that did were rejected. Replaced by
`hal-gaia-img-np2` (images in `~/Developer/ADELE/judge-io/gaia-images/`, `relay.image_reads = true`).
