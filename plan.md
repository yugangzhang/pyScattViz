# pyScattViz plan

What is still to do, most urgent first. [record.md](record.md) holds what has
been done, decided and verified — read it first. When an item here is done,
move its evidence into `record.md` and delete it from this file.

Last updated: 2026-10-23, after `0.22.0` (the *Unreleased* work in the changelog
not yet committed).
Commit messages are written in my own voice with no assistant co-author
trailer.

## 1. After 0.22.0

1. **Commit and push the *Unreleased* work**, then **restart the server**
   (`./run PORT PASSWORD`) so the running GUI picks it up.
2. **Build the OGang org on the live GUI.** *Org → Make an org*, Data folder
   `.../2026-3/pass-321639` (or its `experiments/OGang`), experiment *OGang*.
   Done when *Name* reads `OGang · 2026-3 · pass-321639`, the file is
   `<proposal>/Org/OGang.json`, and the summary shows 313 samples and 44 runs
   from about 3,089 frames. The development sandbox can read the proposal but
   not write `<proposal>/Org/`, so this step has to be done in the GUI. The
   empty `experiments/Org` folder made by hand can then be deleted.
3. **Rebuild the SMI QYu org with the `smi` layout.** The org made on
   2026-10-21, `.../pass-321337/projects/QYu/Org/Results.json`, was read
   with `products`: 56 samples, one per sample *and angle*
   (`QYu_JL5_0.1000deg`), and no beamline record. After the restart,
   *Make an org*, Data folder `.../projects/QYu/Results`. Done when the
   layout reads *SMI project (recognised)*, the file offered is
   `.../projects/QYu/Org/QYu.json`, the name `QYu · 2026-3 · pass-321337`,
   the summary 8 samples and 336 frames, and *Beamline, acquisition and
   reduction* shows 7 angles, WAXS arcs 0, 20, 40, SAXS at 40, 3 spots at
   −1000, 0, +1000 µm and the three `configs/*.yaml`. `Results.json` can then
   be deleted. The sandbox cannot write `projects/QYu/Org/`. The other
   projects of `pass-321337` (HZheng, PGuo, `TSAXS384/Results/<group>`) are
   read the same way, if orgs are wanted for them.
4. **Update the CMS QYu org while it is measured.** *Open an org → QYu*, then *Link new
   frames and save*. Done when the "not in the file yet" notice is gone and
   reopening the org shows the new frames.
5. **Check the wheel at `0.22.0`.** `python -m pip wheel . --no-deps` on a
   machine with network access (offline, the build here produced
   `UNKNOWN-0.0.0`). Done when the wheel is `pyscattviz-0.22.0` and holds
   `org/` (with `smi.py`), `products.py`, `components/org/`,
   `components/linecuts.py` and pages 14–19,
   and its `[org]` extra asks for PyYAML.
6. **Untrack `.ipynb_checkpoints/`.** `417a658` committed
   `.ipynb_checkpoints/README-checkpoint.md`. `git rm -r --cached
   .ipynb_checkpoints` and add `.ipynb_checkpoints/` to `.gitignore`. The
   sandbox's 0-byte mount points (`record.md`, *Repository state*) could go
   in `.git/info/exclude`, which is never committed, so `git status` stops
   listing them. Done when `git ls-files .ipynb_checkpoints` is empty.

## 2. Org pages

1. **To decide: an exposure series is not a repeat.** OGang measured most
   static spots at 1, 10 and 20 s (`GL_76_1_x-0.300_y+0.900_{1,10,20}.00s_…`);
   the sample table and *Org Sample* count those as three repeats of one
   spot, and *Compare*'s "newest" takes the 20 s frame. Either tell repeats
   apart by exposure too and let the user pick the exposure, or keep them as
   repeats and show the exposure in the repeat picker. 252 of OGang's 269
   static samples are affected.
2. **To decide: save the org on its own while *Live* is on.** Today a frame
   measured since the last save is linked on screen but written to the file
   only on *Link new frames and save*. Saving by itself means the server
   writes into the proposal folder unattended, so it should stay off by
   default if it is added at all.
3. **Later, on request: the run metadata of an SMI org's scans, from Tiled.** The org keeps
   what the names, `user_data/` listings and `configs/*.yaml` say, and the
   scan id of every linked file (`meta.scans`). What only the Bluesky
   records hold is not in it yet: the start document's `user_hints` (every
   piezo and Huber position, the sample's extra fields), `experiment`,
   `user_group`, `geometry` and `YZ['md']` (beam, environment, holder,
   cell), and the baseline (slits, attenuators, XBPMs, energy). Read them
   from `tiled.nsls2.bnl.gov` (`smi` catalog, reachable from the
   workstation; it needs a login — an API key the user sets, never
   stored in the org) by scan id, summarise them per sample and for the
   experiment, and keep them beside `beamline`. Done when the QYu org shows
   *environment vacuum, RT*, *holder Al GI bar* and the slit and
   attenuator settings, and an org opens and works with no Tiled access.


## 3. Needs Windows or macOS and BNL credentials

None of these can be done from the Linux workstation.

1. **Pull and install the current version on Windows** and register the
   verified RaiDrive `Z:` mapping at the chosen remote scope.
2. **Try rclone against BNL Duo on Windows** and record the result in
   `record.md`. If it works, upgrade the "not yet confirmed" wording in
   `01_Data_Sources_and_Mounts.py`, the README table and `docs/MOUNTS.md`.
   Do not soften that wording without the test.
3. **Try SSHFS on macOS** against the same proposal storage, and record the
   result the same way.
