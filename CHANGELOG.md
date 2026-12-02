# Changelog

## Unreleased

- **Org Compare: Across orgs.** A third tab compares the samples of several
  orgs on one plot: the open org with any org kept beside it or opened
  before. Each sample is listed as `<org> ▸ <sample>` (with its folder where
  one org has it in two), then its curves are picked as on *Pick curves per
  sample*. The detector is the one the frame names say, so `maxs` frames in a
  `WAXSData/` folder and in a `maxs/` folder are compared as one. The tabs now
  sit above the folder and detector choice, which only the first two use.
- **Org reads folders of copied product files** (layout `files`, *Product
  files*). `Cir_Avg_<frame>.csv` (and `qimg_`, `qphi_`, `qc_` files) sitting
  right in a folder — copied out of `analysis/` into
  `<project>/SAXSData/<group>/` and `WAXSData/<group>/`, say — were read by no
  layout ("No layout recognises this folder by itself"). A folder named after
  a detector (`SAXSData`, `saxs` …) is the detector, the way without it the
  folder, so a group's SAXS and WAXS frames pair up; names are read as CMS
  names, flow runs included. Any folder of a proposal now keeps its org in
  `<proposal>/Org/` by default, not only an experiment.
- **File Selection opens a whole proposal.** Pointed at a proposal or an
  experiment (`…/pass-316987`) rather than at one `…/analysis` folder, it
  stopped with "No reduction product folders were found here". It now lists
  the reduction folders up to six levels below it (never in Bluesky's
  `assets/`), the one written to last first. Its new **Compare samples** tab
  works on the frames scanned: choose samples, then any curves of each.
- **Org Compare: Pick curves per sample.** A second tab beside *One curve per
  sample*: choose the samples, then any of each one's I(q) curves — or *n*
  evenly spaced ones, first and last included — and see them all on one plot,
  coloured by curve or by sample, with a CSV and the save panel. An in-situ
  frame is labelled by its time since the run started.
- **Org Compare opens on one sample**, the one measured last, instead of the
  first twelve.
- **Settings are remembered — across pages and across sessions.** Tabs now
  remember which one is open (`components/tabs.py`; `st.tabs` reopened on the
  first tab after every page change) on Quick Plot, Data Selection, Data
  Sources, Plotting Studio, Org, Org Compare and File Selection; only the open
  tab is drawn. Every setting is also written per person to
  `<config dir>/memory/<name>.json` and read back when they sign in to a new
  session (`app/memory.py`); the Org pages reopen the org or folder that was
  open, File Selection re-scans the folder it had scanned. A remembered value
  that is no longer one of a picker's options is dropped (a number outside its
  box's range is clamped) instead of failing the page. `PYSCATTVIZ_MEMORY=off`
  turns the memory off.
- **A CMS frame's scan id is read from a product's stem too.** `Cir_Avg_<name>.tiff.csv`
  gives the stem without `.tiff`, and the scan id and detector were read only
  from a name ending in `.tiff`: File Selection and the `products` layout had
  no scan ids, so "newest" meant nothing.
- **No more Plotly deprecation box** above the Org pages' figures on
  Streamlit 1.50 (`width="stretch"` passed to `st.plotly_chart`), and the Org
  and Ask AI pages are wide when opened directly (a reload).
- **Signing in says who you are, and the sidebar shows who else is on.** The
  sign-in asks for your name and the password (your name only when the server
  has no password). Every page's sidebar lists the people on this server,
  **👥 On now**, refreshed every minute, with a **Sign out** button; a reload
  keeps the sign-in (a cookie tied to the password, so a new password signs
  everyone out). The list is also written to `$GUIHUB_PRESENCE/<port>.json`
  for a GUI hub (`app/gui_presence.py`, a copy of the hub's module).
- **A CMS flow (sequential-growth) experiment is read as one.** Its detector
  folders sit right in the experiment (`experiments/<run>/{saxs,maxs}`, no
  `1_…` folder), so the `cms` layout did not recognise it and `products`
  read every frame as a sample of its own, with no raw frames or scans.
  Such an experiment is now its own one folder. A frame named by
  CMS_SeqGrowth — `<batch>_R<k>[_label][_T<set>][_Tm<T>|_TmNA]_p<nn>_<YYYY_MM_DD_HH_MM_SS>_…`
  — is an in-situ frame of the run `<batch>_R<k>[_label]` (one per reactor):
  its time is the wall clock in the name (the run's axis starts at its first
  frame; a picker shows the clock), its T the measured one, else the set
  point. The spot `_p<nn>` does not split the run. A static frame without a
  stage position (`AgBH_10.00s_<scan>_000000_saxs`) is now the sample `AgBH`,
  not the whole name.
- **XEUSS2 / XENOCS EDF and DAT files open directly.** Quick Plot discovers
  paired detector images and curves in an ordinary folder. EDF decoding uses
  FabIO, preserves stored pixel values and orientation, and reports incomplete
  files. The DAT reader recognizes `q(A-1)`, `I(q)` and `Sig(q)` after the
  instrument header; Studio uploads now use the same readers and refresh
  remembered columns and arrays when the data source changes. File search
  includes every supported extension by default. Images stay in pixel
  coordinates and supplied q values are unchanged.
- **A proposal path works on every computer that reaches the proposal.** The
  same folder is `/nsls2/data/cms/proposals/2026-3/pass-…` on a beamline
  machine, `/mnt/…/nsls2_romote/cms_remote/2026-3/pass-…` on my server and
  `Z:\cms\…` on Windows, and a path saved on one was not found on the
  others: a mapping translated only a path starting with its `/nsls2/…` root,
  never back again. `data_sources.resolve_path` recognises a proposal path by
  its cycle, `pass-` folder and beamline, and finds the same folder here — as
  typed, under `/nsls2/data`, or under a registered mount (one mapping of
  `/nsls2/data` now covers every beamline, including the `<beamline>_remote`
  folders of an SSHFS mount). Every place that took a path uses it: the
  folder boxes, File and Data Selection, pasted paths and collections, the
  terminal, an org's data folder, *Open an org*, recent orgs and `--org`.
  File Selection no longer stops a `/nsls2/…` path on a beamline machine,
  where it is simply there, as "not mounted".
- **A spot is where the stage was, in x and in y.** OGang's transmission spots
  are named `_x4.800_y-0.100_`, and the `cms` reader read x only, so three
  spots in a line along y at one x were taken for one spot measured three
  times: *Org Sample* offered the second and third as repeats. A CMS name's y
  is now read (after x only, so a `_y2_` in a sample's name stays in the
  name), spots are told apart by `pos`, x and y in the sample table and in the
  spot picker, and a spot's label shows its y. SMI frames had y already; a
  3 × 3 grid of spots now reads as 9 spots, not 3 spots × 3 repeats.
- **Org Sample cleans its maps and cuts them, as the explorers do.** The
  hot-pixel removal, the vote for the pixels that recur (over the folder's
  frames on that detector), the exclusion mask and drawing a region on a panel
  apply to the q-image and the q–φ map, and the I(q) re-integrated from the
  cleaned q–φ map is drawn beside the reduction's. Line cuts on either map
  draw their bands on it, plot the profiles and download them as CSV.
- **The Org pages save their figures.** *Org Sample*, *Org Compare* and *Org
  In-situ* have the explorers' *Save a panel to disk*: any panel as a figure,
  or its table or arrays, written to `<output root>/Org_Sample/<experiment>/`
  (`Org_Compare`, `Org_In-situ`), so one beamtime's figures stay together.
- **Line cuts are taken in one place.** `components/linecuts.py` holds the
  cut, the bands drawn on the map, the table and the figure, for both
  explorers and *Org Sample*. The GISAXS/GIWAXS explorer now cuts the map its
  panel shows, as the transmission explorer does since the entry below: its
  q–φ cuts were taken on the raw map, so hot pixels and excluded regions
  blanked on panel C came back in the cut, and its q-image cuts ignored the
  exclusion mask whenever hot-pixel removal was off.
- **A saved file is named after the frame on screen.** The save panel kept
  the file name and subfolder of the first frame it was drawn for, so a figure
  of the next frame was saved under the first frame's name. Both now follow
  the frame and the panel, and a name typed by hand is kept while the frame
  stays the same.
- **The Org pages no longer stop on a choice that has gone.** A value kept
  from another folder, sample or run — *last* on Compare after an in-situ
  folder, five frames along a run of three on In-situ, an angle whose sample
  count grew while it was measured — raised in Streamlit. Each picker now
  drops a kept value that is no longer one of its choices.
- Tests: one fixture in `tests/conftest.py` keeps every test out of
  `~/.pyscattviz` (and away from `PYSCATTVIZ_ORG`, a password and Ask AI's
  configuration); the 17 per-file copies are gone. `pytest` passes with no
  environment variable set and a home folder that cannot be written.
- Transmission SAXS/WAXS q–φ line cuts now use the same reduction mask,
  hot-pixel cleaning, recurring-defect vote, and user exclusion regions as the
  displayed q–φ map. Previously those pixels disappeared from panel C but
  could still create false peaks in a selected φ-band I(q) curve.

## 0.22.0

- **An SMI project is read as one, and its org keeps how it was measured.**
  The new `smi` layout recognises an SMI project's `Results/` and reads the
  full SMI name: the group (the name's first field, `QYu`), the sample
  (`SR_2025S4`, underscores kept), the incident angle, x, y and z, a series'
  index and time, T, the potential, the exposure, the energy, the WAXS arc
  (`waxsSTITCH` for a frame stitched over its arcs), the distance, the scan
  and the detector. Before, each angle of a GI sample was a sample of its own
  (`QYu_JL5_0.1000deg`). Each reduced frame is tied to the raw frames of
  `user_data/` it was made of (its arcs and scans), so *still to reduce*
  counts raw spots not reduced yet. The org records, under
  `extensions.pyscattviz.beamline`, the beamline, cycle, proposal and project;
  each raw folder's frames, scans, dates, energies, arcs, distances and
  exposures, and the beamline's alignment scans and snapshots; the strategy
  the samples were measured with (geometry, angles, each detector's arcs,
  spots and their offsets, exposure, calibrants); every reduction config
  (`configs/*.yaml`) as written; and the acquisition's logbook and
  alignments where they are kept beside the data. Each sample keeps its
  group, positions, energy, distance, arcs and raw scans, and each linked
  file its scan id. **Org** shows it all under *Beamline, acquisition and
  reduction*; **Link new frames and save** reads it again.
- **An SMI project's org is offered beside it**, at
  `<proposal>/projects/<project>/Org/<project>.json`, named
  `<project> · <cycle> · <proposal>` — not `~/.pyscattviz/orgs/Results.json`.
- **The Org plot pages have the explorers' controls.** *Org Sample*, *Org
  Compare* and *Org In-situ* open with the explorers' display row — log I of
  the maps, log q and log I of the curves, the colour map, the q-image's
  aspect (Equal, Auto, Custom) and its qx–qz or qr–qz axis, the panel height —
  and their *Ranges & colour scaling* panel: a min and a max box for every
  axis and intensity of every panel, with *Fit to this frame* and *Clear back
  to auto*. Blank is auto: an axis frames the data, not the blank around a
  remeshed image, and an intensity scale spans what lies inside the window
  shown, so narrowing q rescales I. Curves get a line width, markers, a
  legend switch and, on *Org Sample*, the explorers' curve style. One shared
  intensity range for every map is gone: each map has its own.
- **A path pasted under *Known folders* is kept.** The menu put the folder
  it showed back over whatever was typed below it on the next rerun, on every
  page with a folder picker, so another folder could only be reached through
  the menu. Only choosing in the menu moves the box now.
- **A proposal folder can be given to *Make an org*.** Its experiments
  (`<proposal>/experiments/<name>`) are offered to choose from, and the org's
  name and file follow the one chosen.
- **An org being measured is updated, not made again.** Opening it links the
  frames written since, as before; the Org page and the sidebar now say how
  many are not in the file yet, and *Link new frames and save* re-reads the
  folders, links and saves in one click.
- **A heated or humid run whose names carry the cell's reading before `_x`**
  (`AS_5-5_1023.6s_T37.136C_x+0.001_y-0.000_1.00s_…`) is one in-situ run, not
  a sample per frame.

## 0.21.0

- **Org pages: a whole experiment, followed while it is measured.** *Org*
  makes an org of a data folder — read by a layout, `cms` (a CMS experiment,
  names parsed for sample, spot, angle, scan, time, RH and T) or `products`
  (any product folders, names read by a regular expression) — or opens one.
  *Org Overview*, *Org Sample*, *Org Compare* and *Org In-situ* show raw
  against reduced, one sample's frames, samples side by side, and a run as a
  waterfall against time, RH or T, with a peak's area, position and width
  followed along it. Folders are re-read every 15 s and a page can go *Live*.
- **An org is a pyDataOrg organiser kept as one JSON file**, with its paths
  relative to itself when it is kept beside the data (`<proposal>/Org/`), so
  it opens wherever the proposal is mounted; opened again, it links the
  frames written since. pyDataOrg is the new optional extra
  `pyScattViz[org]`; without it a folder can still be looked at, and nothing
  else changes. A pyDataOrg clone beside a pyScattViz clone is used as is.
- **Ask AI**: questions about the open org answered by the user's own
  command-line AI tool (codex, claude, gemini, ollama), from the org's names
  and counts only — never the data, never where it is, and the model writes
  nothing. On *Org* a model can propose how to read a new folder; the
  proposal is checked and shown, and the user builds the org. Models and the
  environment variables they need are listed in
  `~/.config/pyScattViz/ask.json`. Off behind a password unless started with
  `--ask`: a model bills the account running the server.
- **`pyscattviz --org PATH`** opens an org when the GUI starts; `./run`
  passes options after its positional ones through to `pyscattviz`.

## 0.20.0

- **`./run PORT [PASSWORD] [ADDRESS]` starts pyScattViz on a shared Linux
  workstation** from an existing conda environment (Droplet by default,
  `PYSCATTVIZ_PYTHON` to override) instead of a `.venv`, listening on every
  interface unless an address is given. `start_linux.sh` is unchanged.
- **An optional password in front of every page.** `pyscattviz --password ...`
  or `PYSCATTVIZ_PASSWORD` turns it on; one sign-in covers every page for that
  browser session. It travels to the server in the environment, so it never
  shows in `ps`, and is compared in constant time. With no password set nothing
  changes. The login widgets are registered as action keys so
  `keep_widget_state` neither trips over the submit button nor keeps the typed
  password.

## 0.19.1

- **A CMS `analysis/GISAXS` folder now shows its q-image.** `Qimage` is the same
  product as `q_image`, but the underscore made it a different name, so the
  folder opened with its raw plot alone and nothing to plot in q. Product
  folders are matched ignoring case *and* word separators now, which is the only
  thing that varies between the reductions — one rule instead of a list of
  spellings to keep extending.
- **`Qimage` holds the map the way `Stitch_Data` does**, a float TIFF with its
  qx and qz axes in sibling `Qimage_qx_*` / `Qimage_qz_*` CSVs, so it is drawn
  on real q axes. The rendered PNG the reduction leaves in the same folder is
  not mistaken for the map, nor indexed as a frame of its own. Row 0 is the
  lowest qz — checked against that rendering — so no flip is applied.

## 0.19.0

- **An SMI stitched result folder now shows all five of its products, not one.**
  `Check_Stitch`, `Cir_Avg`, `Raw_Plot`, `Stitch_Data` and `Stitch_Image` sit
  next to each other in a GIWAXS folder, but product folders were matched
  against hard-coded lower-case names, so on a case-sensitive mount only
  `Cir_Avg` — the one name that happened to be spelled the same — was found.
  Folder matching is case-insensitive now, and the SMI names are recognised
  alongside the CMS ones, so each product is discovered, listed under the name
  it carries on disk, and can be selected and plotted on its own.
- **`Stitch_Data` is read as the q-map it is.** It is a float32 TIFF with its qx
  and qz axes in sibling `Stitch_Data_qx_*` / `Stitch_Data_qz_*` CSVs, so the
  map is drawn on real q axes rather than pixel indices. Row 0 is the lowest qz,
  matching the reduction's own `Stitch_Image`, so no flip is applied. An axis
  whose length disagrees with the map is dropped rather than mis-drawn.
- **The raw detector plot is a product of its own.** `Raw_Plot` gets its own
  panel, checkbox, catalogue column, batch export entry and code export, instead
  of being folded into the stitched image.
- **A rendered figure is shown as a figure.** `Stitch_Image`, `Raw_Plot` and
  `Check_Stitch` hold PNGs the reduction already drew; they are displayed as
  images, and an unreadable one is reported rather than raised. Only detector
  and q-space arrays go through the interactive heatmap.

## 0.18.0

- **Naming a folder now opens nothing, on every viewing page.** The explorers
  used to pick the first frame for you and read its four products the moment a
  path was registered; Quick Plot opened eight curves, thirty stacked curves and
  an image on arrival — and because `st.tabs` renders every tab body, it did all
  three at once. Publication Plot opened five CSVs, Plotting Studio one npz.
  Over a mounted proposal that is a wait before anything has been asked for, and
  it is not what the folder was named for. All of them now open on an empty
  picker with the catalogue of what was found beside it, and read the first byte
  only when a frame or file is chosen.
- **A single-frame folder is no exception.** Auto-picking "because there is only
  one" is what makes a rule like this impossible to trust, so it does not
  happen.
- **The frame arrows appear with the frame.** With nothing open there is nothing
  to step through, and a queued step left over from another folder is dropped
  rather than opening a frame nobody asked for.

## 0.17.1

- **Fixed `StreamlitValueAssignmentNotAllowedError` on the per-curve style
  editor.** `st.data_editor` rejects assignment through `st.session_state`, and
  rejects it at widget creation, so `keep_widget_state` re-asserting the key
  killed Quick Plot on its second render. Publication Plot had the same latent
  fault. Components now register their own excluded key suffix at import time,
  which is always before a page calls `keep_widget_state`, so the rule cannot
  arrive too late.
- **y limits, legend size and legend position on the interactive 1D plot**, next
  to the x limits where they belong — the earlier controls only reached the
  static publication figure. Plot height is adjustable too. A y range typed on a
  log axis is converted to log10 units, so 0.1–1 is drawn as 0.1–1 rather than
  10^0.1–10^1.

## 0.17.0

- **The QC image panel works on the transmission pages.** It was offered as a
  product checkbox but had no panel behind it, so ticking it did nothing and the
  layout looked as though the selection had been ignored. It is now drawn as the
  PNG it is, rather than false-coloured through the heatmap renderer.
- **Panel B has limits on the transmission pages.** There were none — colour
  scaling, qx and qz windows — because transmission never used to carry a
  q-image. It does now.
- **Arrows under the panels** step through the filtered frames: ⏮ ◀ ▶ ⏭ with the
  position between them. An angle series or a flow-cell run is browsed, not
  picked out of a dropdown one label at a time.
- **Quick Plot's 1D figure gained every control Publication Plot has** — y
  limits, per-curve line and marker style, legend placement and size, fonts,
  ticks, frame width, figure size. Both pages now share one control block, so
  the two cannot drift apart again.

## 0.16.2

- **Confirmed and pinned the masking contract**: a masked pixel is *not used*,
  it never contributes a zero. Verified on a uniform map through every path —
  user mask, hot-pixel removal, both together, and the reduction's own no-data
  zeros — each comes back at exactly the original level rather than a fraction
  of it, and the gaps reach the CSV as empty cells and the NPZ as NaN.
- The cleaning path now shares `apply_mask` with the panels rather than keeping
  its own copy. That matters beyond tidiness: `apply_mask` *infers* which way
  round a boolean mask is written from its overlap with the positive pixels, and
  some products use True for *valid*. The private copy assumed True meant
  masked, which on such a file would have blanked the data and kept the gaps.

## 0.16.1

- **Fixed the re-integrated I(q) reading low.** A reduced q–φ map marks the
  (q, φ) bins the detector never reached with **0**, not NaN — 64% of a real CMS
  GIWAXS map — and those zeros were being averaged in as real intensity. The
  curve came out at **0.43×** the reduction's own circular average. Zeros are now
  treated as no data, which is the reduction's own convention (pySAXSAI defines
  `qimg_mask = (qimg == 0)`, and on a q-image the two agree pixel for pixel).
  The two traces in panel D now sit on each other to **0.3%**.
- **The qr–qz remesh is easier to find.** A reduction run with
  `qimg_x_axis = ['Qx', 'Qr']` puts both remeshes in one npz, but nothing said
  so. Panel B's title now names the remesh on screen — *B · q-image (qx–qz)* —
  and a note beside the **B x-axis** control says when the file carries both.

## 0.16.0

- **Batch process in all four explorers.** Set the cleaning up on one frame —
  hot pixels, an exclusion mask — then apply exactly that to every frame that
  passed the filter and write what you tick: **I(q)** (q–φ averaged over φ),
  **I(φ)** (averaged over q), **panels**, **cleaned arrays**, and a **manifest**
  recording what was done to what. Band centres turn either reduction into a
  series of sector cuts.
- **One cleaning, used everywhere.** The hot-pixel settings, the across-frames
  defect vote and the exclusion mask now live in a single `Cleaning` object that
  the 2D panels, the line cuts, the 1D curve and the batch all share — so a
  batch cannot quietly stop matching what was on screen when it was set up.
- **Transmission SAXS and WAXS gained the exclusion mask**, the defect vote and
  the re-integrated curve, which until now only the grazing pages had.
- Verified on 756 real CMS frames: a ring masked at q 1.9–2.05 comes out as 19
  of 19 NaN bins in every written I(q), with the manifest naming the mask.

## 0.15.0

- **The mask now reaches the 1D curve.** Panel D's re-integrated trace was gated
  on the hot-pixel toggle, so with hot-pixel removal off a mask changed the 2D
  panels and left I(q) exactly as it was. It is now built whenever the frame has
  a q–φ map, and it answers to everything: the reduction's own mask, the
  detector defects, and every region excluded by hand. Verified on CMS data —
  a ring masked at q 1.9–2.05 turns all 19 bins inside it to NaN and leaves
  every bin outside bit-identical, and a polygon drawn in (qx, qz) changes
  exactly the 91 q bins it geometrically covers, q 1.134…1.836.
- **A masked region is a gap, not a zero.** Every stage writes NaN, and the
  average is a `nanmean` down each q column, so an excluded pixel drops out of
  its bin rather than dragging the bin towards zero. A q column with nothing
  left comes back NaN.
- **Sector averages.** *Re-integrate φ min/max* under panel D narrows the
  azimuth the curve is averaged over; blank means the whole map, which is what
  keeps it comparable with the circular average on disk. The trace names what it
  carries and a caption reports how many q–φ pixels were excluded and how many
  q bins were left empty.
- A line cut over a map whose shape matches neither axis now skips quietly
  instead of taking the page down with an `IndexError` out of numpy.

## 0.14.2

- **Fixed `StreamlitValueAssignmentNotAllowedError` on the GIWAXS explorer.** A
  chart created with `on_select` is a widget like a button: it refuses
  assignment through `st.session_state`, and it refuses it at *widget creation*,
  so `keep_widget_state` re-asserting the key killed the page on its second
  render. `action_key` could not help — the chart registers itself far too late
  in the script — so keys ending `_chart` are now skipped by rule, which is
  order-independent and covers the next selection chart somebody adds.
- Drawing a mask region is now an explicit **✏️ Draw on the panels** toggle
  rather than a hidden modebar tool; it swaps the two 2D panels from
  drag-to-zoom to drag-to-select and lays an invisible point grid over the
  heatmap for the selection to latch onto. Note the numeric ring/wedge/box form
  is the reliable route — see the note in the panel.

## 0.14.1

- **The qr–qz view uses its own qz.** A q_image NPZ can now carry two remeshes
  of the same frame — pySAXSAI's `qimg_x_axis` takes a list, so `['Qx', 'Qr']`
  writes `qimg`/`qx` alongside `qrimg`/`qr`. The two do not land on the same
  grid (on a CMS GIWAXS frame the qz axes start at −2.77582 and −2.77829 Å⁻¹),
  so the **B x-axis** control now reads `qrimg_qz` when the reduction wrote one
  and only falls back to the shared `qz` when it did not.

## 0.14.0

- **Exclusion masks.** A substrate Bragg peak or a specular rod is real signal,
  not a defect, and often still needs to be out of an average — so masks are now
  authored rather than detected. Add a **ring** (|q| band), a **wedge** (φ band)
  or a **box** by number, or **box/lasso-select straight on the q-image or the
  q–φ map** and press *Add to mask*: Streamlit hands the selection back in data
  coordinates, so the shape is stored in q and survives a change of frame or
  zoom.
- **One definition, every product.** A polygon drawn in (qx, qz) is converted
  for the (q, φ) map, so the same region excludes the spot on the picture, in
  the line cuts, in the re-integrated 1D curve and in the batch export.
- Masks are JSON in `~/.pyscattviz/masks/`, so they reload next session and
  apply across a batch. Regions can be suspended without being deleted, and
  *Keep only these regions* inverts the set.

## 0.13.0

- **Finding hot pixels now does something to the 1-D curve.** The toggle blanked
  them in the 2D panels and the line cuts, but panel D showed the reduction's
  own `Cir_Avg` CSV read from disk — computed before anyone looked at the data,
  with every hot pixel baked in — so removal appeared to do nothing. The panel
  now overlays **I(q) with the hot pixels removed**, re-integrated from the q–φ
  map over the full azimuth so it is comparable with the curve on disk, and the
  despiked table is offered in the save panel. On one CMS MAXS frame the real
  defects move I(q) by up to **19%** at q = 3.87.
- **Vote across frames, from the explorer.** The persistence test was only in
  batch export. "Blank only pixels that recur across the selection" builds a
  defect mask from an evenly spread sample of the filtered frames and uses it
  for the 2D panels, the line cuts and the re-integrated curve. It matters: on
  `ACDM_SiWafer_100nm_s3 th0.080` the single-frame test flags 36 pixels and only
  4 recur. The brightest six are a contiguous 8×6 Bragg peak rising smoothly
  from 300 to 38,035 counts — blanking those deletes the measurement.
- A fully masked q column no longer prints a *Mean of empty slice* warning into
  the page; it was always NaN by construction.

## 0.12.1

- **The q-image opens on what the frame actually covers.** The CMS GIWAXS
  preset pinned qx to 0–3 Å⁻¹ and switched auto-fit off with it. On a
  Pilatus800 whose active area starts about 300 px left of the beam centre the
  remesh covers qx −2.18 … +1.23, so that window drew a band of blank above
  1.23 and hid the whole negative side, where most of the data is. Auto q
  limits now win on arrival even where a beamline preset exists — coverage is
  the detector's business, not a preference — and the preset still fills the
  boxes, so unticking gives it back in one click.
- **Every frame says what it covers**, measured from the frame and shown under
  the limit boxes: *This frame covers qx −2.18 … +1.23 · qz +0.16 … +2.78 · …*.
  A hand-typed window that misses the data now says so rather than drawing an
  empty panel.

## 0.12.0

- **The folders you use are remembered between sessions**, in
  `~/.pyscattviz/data_folders.md`. Open a folder once and it is already in the
  box the next time you start the application; every folder you have opened is
  in the menu. It is markdown rather than JSON on purpose — a list of data
  folders is something you want to read, annotate and paste into an email, so
  each line carries an optional note of your own and the date it was last used.
  Edit the file by hand and pyScattViz reads the change; the parser accepts what
  a person would actually type, with or without backticks, notes and dates.
- Folders can be **pinned** (offered first, never aged out), **annotated**, or
  **forgotten**, from the "Remembered folders" panel under the folder box. A
  remembered folder whose mount has gone is kept in the file but is not opened.
- The file lives in the per-user configuration folder, never inside a
  repository, so a path to an embargoed proposal cannot be committed by
  accident.

## 0.11.1

- **Auto-fit is two switches, not one.** "Auto q limits" and "Auto intensity
  limits" are now independent, because the useful combination is the mixed one:
  pick a q range by hand and let the intensity follow it. The intensity limits
  are measured from the points *inside the q window actually on screen*, so
  zooming into 0.05–0.15 Å⁻¹ on a CMS SAXS frame rescales I from 0.0013–3246 to
  1.3–95 instead of leaving the part you asked for as a flat line along the top
  of a panel scaled to the full four decades.
- **The hot-pixel thresholds are on screen.** A hot pixel is not a well-defined
  object — whether a pixel is a detector defect or the brightest point of a
  sharp reflection depends on a threshold, and that is the user's call. The
  neighbourhood size, the significance in σ, the multiple of the local median
  and an optional counts floor are all adjustable, with Default / Strict /
  Loose presets, and the panel reports how many pixels the present settings
  would blank on the frame on display and how bright the worst of them was. On
  Jiaen's GIWAXS frame the same frame gives 57, 25 or 7 removed pixels as the
  thresholds tighten; the count is the only honest way to judge a setting.
- **Batch export can build one defect mask from the whole selection.** A first
  pass over an evenly spread sample of the frames keeps only the pixels that
  recur, and that single mask is then applied to every frame. This is the test
  that separates a detector defect from a Bragg spot, so it is the honest way
  to despike a batch. On 756 q–φ maps from one CMS beamtime it converges on the
  same 16 pixels whether the sample is 6 frames or 24.
- The stack finder streams its frames instead of materializing them, so a
  thousand-frame mask costs one vote array rather than gigabytes.

## 0.11.0

- **Fixed the blank q–φ panel.** Plotly wants a log axis's range in log10 units,
  and the heatmap builder was passing raw q. A window of 0.001–0.5 Å⁻¹ was drawn
  at 10^0.001–10^0.5, i.e. 1–3 Å⁻¹, past the end of any SAXS dataset — so the
  panel came out empty on every log-q geometry (transmission SAXS and GISAXS)
  while GIWAXS, which is linear in q, looked fine.
- **The transmission layout packs itself.** Only the panels that are selected
  *and* present for the frame are drawn, two to a row. The old fixed A/B/C/D
  grid always reserved four slots, so transmission data — which has no stitched
  raw image — opened with an empty first cell. Products that are selected but
  absent are named in a caption instead of leaving a hole.
- **Smart 1D limits.** The q and intensity limits for I(q) are measured from
  where there is signal. A CMS SAXS file runs to q = 0.31 Å⁻¹ but the intensity
  has fallen from 1600 to 0.01 by q = 0.25, and it starts at 0.0056, not the
  0.001 the fixed window assumed — so most of the panel was empty decades.
- **Hot-pixel removal on the 2D products.** Every CMS/SMI detector has a few
  pixels that read absurdly high whatever the sample, and since the azimuthal
  average is a mean, one 500,000-count pixel moves a whole q bin. `despike.py`
  blanks them, on the q-image and q–φ maps, in the line cuts, and in the batch
  export. On by default.
- **Batch export of despiked 1D curves.** The explorers can now re-integrate
  every filtered frame's q–φ map over an azimuthal window with the hot pixels
  removed, writing one CSV per frame — the reduced curve without the spikes.
  The reduction's own circular average is computed before anyone has looked at
  the data, so a hot pixel is baked into it.

## 0.10.0

- **Settings survive switching tabs.** Streamlit discards a widget as soon as
  its page stops being rendered, so leaving the explorer and coming back threw
  away the colour map, the q limits, the filters — everything just set. Every
  page now keeps its state, sixty previously unkeyed widgets have stable keys,
  and a remembered choice whose options have changed is snapped back to a real
  one. Verified in a browser: set a filter, a colour map and a q limit, navigate
  away, come back, all three still there.
- CMS GIWAXS opens on qx and qz over 0–3 Å⁻¹, q–φ over q 0.5–3.5 and φ 0–180°.
  The preset follows the data: point the explorer at a CMS folder and it
  applies, point it at SMI and that one does.
- **Auto-fit for the blank q-image.** A remeshed q-image covers only part of the
  qx–qz plane and the rest is NaN, so a fixed window left SMI GISAXS stranded in
  a field of blank. The limits are now measured from the pixels that actually
  hold data — SMI GISAXS frames on ±0.21 in qx and −0.31…0.16 in qz instead of
  ±0.5 and 0…0.5, which also recovers the negative qz a 0-based minimum hid.
  On by default wherever there is no explicit beamline preset; φ is left alone.
- A φ line-cut profile opens on 0–180° again, matching the q–φ panel above it.
- **Publication Plot has the whole of matplotlib.** Per curve: colour, line
  style, width, marker, marker size, marker spacing, opacity and label, edited
  in a table. For the axes: x and y limits, labels, a stacking multiplier, base
  font size, major and minor grids with opacity, minor ticks, tick direction,
  length and width, ticks on the top and right, frame width, and legend
  position, columns, font size and box.

## 0.9.0

- Every plotting page can now hand over **the Python behind the figure on
  screen** — Quick Plot's 1D overlay, stacked map and 2D image, the Publication
  Plot, and the explorer panels. The script uses only the public API, writes out
  the file paths, and runs unchanged in a notebook or a terminal. Each generator
  is executed in the test suite, because a snippet that raises on the first line
  is worse than no snippet.
- Added a **Python Console** page. Write and run your own code against the data
  the session already has: `basket` is the current file list, `folder` the
  active data folder, and the readers, plotting API, and save helpers are
  already imported. A trailing expression is echoed as in a notebook, printed
  output is captured, matplotlib and Plotly figures and DataFrames are rendered,
  and names persist between runs. Four worked examples are built in.
- Generated code can be downloaded, saved beside the figures, or opened straight
  in the console with one button.
- The console refuses to run anything when the server has been bound to an
  address other people can reach. pyScattViz listens on 127.0.0.1 by default;
  running code typed into a browser is only reasonable when the browser is
  yours.

## 0.8.0

- Added a **Terminal** page. `ls`, `cd`, `cat`, `head`, `tail`, `find`, `wc` and
  `du` over any mounted or local folder, all parsed here and implemented with
  `pathlib` — nothing is handed to a system shell, so there is no way to spell
  `rm`. `select *UV_20* *UV_30*` builds a list, `unselect *AgBH*` trims it, and
  `save <name>` keeps it. That list *is* the dataset basket, so it appears
  straight away in Quick Plot, Publication Plot, and the explorers.
- Fixed choosing a data folder in the explorers. One mounted drive normally
  holds many proposals, beamlines, and projects; the old single box cleared
  whatever was typed as soon as the path was not yet available, so a typo could
  not be corrected, and it never translated an original `/nsls2/...` path
  through the registered mounts. Every explorer and Publication Plot now share
  one picker: a menu of the folders the session knows, a box that keeps what you
  type, and mount translation.
- Replaced the AND-only keyword box with **must contain / may contain / must not
  contain**, on all four explorers and on Publication Plot. Asking for two
  samples at once — `UV_20, UV_30` in the *may contain* box — had no answer
  before.
- The **QC image** panel now starts unchecked. It is the reduction's own
  diagnostic picture rather than the data under review, and drawing it slowed
  every frame change on a mounted folder.
- GIWAXS opens on the window actually reviewed: q-image qx and qz over 0–5 Å⁻¹,
  I(q) over 0–5 Å⁻¹, and φ over 0–180°. **Fit to this frame** still opens the
  limits to whatever the frame really covers, and **Clear back to auto** now
  genuinely blanks them.

## 0.7.2

- Fixed the startup crash after upgrading in place. Renaming the pages in 0.7.0
  left the old names in the repository's `build/lib` folder, setuptools folded
  them back into the new wheel, and Streamlit then refused to start at all:
  *Multiple Pages specified with URL pathname Data_Sources_and_Mounts*. That
  happens inside Streamlit before any of our code runs, so the 0.7.1 warning was
  no help. The launcher now removes the stale files itself, by exact name, and
  a `setup.py` shim clears `build/lib` before packaging so it cannot recur.
- Replaced the real beamline, proposal number, project name, and BNL username in
  every example with placeholders — `xxx`, `xxxxxx`, `myproject`, `username` —
  and added a table explaining them. The documentation named one real
  experiment throughout, which it had no need to do.

## 0.7.1

Everything here came from pointing the application at the real CMS and SMI
reduction output on my own machine rather than at the layout I had assumed.

- Axis limits now start blank so each panel scales to the frame it is showing.
  The fixed defaults were clipping real data badly: a CMS GIWAXS q–φ map reaches
  3 Å⁻¹ and an SMI one reaches 7, against a 3.0 default; SMI transmission WAXS
  reaches 9 Å⁻¹ against a 3.5 default; every q-image carries negative qz that a
  0-based minimum hid; and φ runs −179 … +179, so the 0 … 180 default was hiding
  half of every q–φ map.
- Added **Fit to this frame**, which fills the limit boxes from the frame's own
  arrays, alongside the geometry preset (the previous fixed values) and a
  **Clear back to auto** button.
- Fixed CMS QC images never joining their frame. CMS writes several QC layouts
  per frame — `qc_`, `qc_1panel_` … `qc_4panel_autoelevate_` — and each layout
  tag was becoming a frame of its own with no other product attached. On one
  real CMS SAXS folder this turned 5 frames into 10, half of them showing
  "No circular average for this frame". The plain `qc_<name>` image is now the
  one kept, deterministically.
- Fixed `st.plotly_chart(..., width="stretch")`. That parameter does not exist
  in Streamlit 1.50: it fell through to a deprecated Plotly-config path, warned
  on every chart, and never expressed the intended width. Replaced with the
  supported `use_container_width=True`.
- An unreadable QC image no longer raises out of `st.image` on the transmission
  pages; it reports the file like every other product.
- A folder holding only calibration scans now says so, instead of the bare
  "Nothing matches the filter" that sends people looking for a fault that is not
  there.

## 0.7.0

- Added a **Data Selection** page: the GUI form of my `ls_dir` helper. Search one
  or more roots for folders or files with *must contain* / *may contain* /
  *must not contain* term lists, match on the folder name or the whole path,
  bound the depth and the result count, and paste a list of full paths directly.
- Added the **dataset basket** and named collections. A selection is an ordered
  list of full paths that Quick Plot and the explorers read directly, saved as
  plain JSON under `~/.pyscattviz/collections/` and holding nothing but paths.
- Added a **Quick Plot** page that plots any list of paths without a reduction
  layout: 1D overlays with normalization and offsets, a stacked intensity map or
  waterfall built by interpolating every curve onto one grid, and 2D images.
- Added `pyscattviz.dataio`, which reads the one-dimensional conventions that
  actually arrive — comment blocks, missing headers, Fit2D `.chi` header blocks,
  and comma/tab/semicolon/whitespace delimiters — and recognizes `q_ca`/`iq_ca`
  and `q`/`I` automatically.
- Added **save to disk** everywhere something is drawn. One output root, one
  subfolder per page (`GIWAXS_Explorer/`, `Quick_Plot/`, `Publication_Plot/`, …),
  an optional sample subfolder and date subfolder, and no silent overwriting.
  Figures save as PNG/SVG/PDF/HTML/JSON, tables as CSV/TXT, arrays as NPZ/NPY.
- Added an **Output Folder** page to set that root, create folders, and list what
  has been written. Preferences persist in `~/.pyscattviz/settings.json`.
- Added **batch export** to the four explorers: render one panel for every frame
  that passes the current filters and write the set into its own subfolder, with
  a progress bar, a frame cap, and skipped frames reported rather than silently
  dropped.
- Added a dataset-basket folder picker to each explorer sidebar, so moving
  between samples no longer means retyping a long mounted path.
- Added a *Report products* toggle to the folder search. The report costs one
  extra directory listing per match, which is free locally and noticeable over
  SFTP.
- A folder search matched on the path now lists the result folder rather than
  the result folder plus each of its own product subfolders. Searching for
  `cir_avg` on its own still returns the product folders.
- Added free access routes beyond RaiDrive, which is Windows-only: rclone with
  the same commands on all three platforms, GNOME *Files → Connect to Server* on
  Linux with nothing to install, and `sftp -r` / `rclone copy` / FileZilla /
  Cyberduck for copying a subset to the local disk. Data already on a local disk
  is now a first-class registered source.
- Rewrote **Data Sources & Mounts** around a platform-plus-method chooser that
  generates the exact command for the selected combination, and added guidance on
  when to mount, when to copy, and what the application stores.
- Added `pyscattviz.discovery`, `pyscattviz.datasets`, and `pyscattviz.exporting`
  as Streamlit-free modules usable from notebooks and scripts.
- Renumbered the pages with zero-padded prefixes so the sidebar order stays
  correct past nine pages.
- Kaleido is now installed with pyScattViz so static Plotly export works out of
  the box; HTML export continues to need nothing.
- Made the loaders survive the files a real proposal folder actually contains.
  A zero-byte CSV, a single-column CSV, a truncated npz, an npz that is not an
  archive, and a PNG that is not an image each used to take the whole page down;
  they now raise one catchable error, and the panel or curve reports itself
  while the rest of the review continues.

## 0.6.0

- Replaced the Windows mount recommendation with the free RaiDrive SFTP client,
  verified against the NSLS-II server with BNL password, Duo Push, and a mounted
  Windows drive.
- Added proposal, beamline-proposals, `/nsls2/data`, and validated custom mount
  scopes while retaining proposal scope as the safest default.
- Split GISAXS, GIWAXS, transmission SAXS, and transmission WAXS into independent
  pages with geometry-specific q ranges, detector paths, cut widths, and log-axis
  defaults.
- Added a Plotting Studio exposing the consolidated 1D, 2D, 3D, and multi-axes
  plotting tools with safe uploads, selected q-images, interactive controls, and
  data/figure export.
- Improved interactive 2D percentile clipping, log-color labeling, and physical
  coordinate handling.

## 0.5.0

- Removed the Globus browser, transfer workflow, CLI dependency, and remote
  selection state from the web GUI.
- Added a cross-platform **Data Sources & Mounts** page for building proposal
  paths, generating SFTP mount commands, validating mounts, and registering
  remote-to-mounted path mappings.
- Documented native Windows on-demand mounting with Mountain Duck and direct
  SSHFS mounting on Linux and macOS, including BNL password and Duo behavior.
- Kept filename scans and array loading on normal local/mounted filesystem
  paths; the viewer continues to open only the selected frame.

## 0.4.3

- Preserved the Globus path, collection ID, product choices, filename filters,
  remote scan table, and cache settings across Streamlit page navigation.
- Added the saved remote frame count to scattering-viewer guidance while a
  selective transfer is still pending.

## 0.4.2

- Ignored saved remote-to-drive mappings when their translated folder is not
  currently available, allowing the Globus remote workflow to continue.
- Cleared stale local selections during a remote-folder handoff and added a
  viewer message when a selective transfer is still required.

## 0.4.1

- Fixed the Globus-to-File-Selection handoff so it no longer rewrites an
  already-instantiated Streamlit collection-ID widget.

## 0.4.0

- Added direct handoff of the current or selected Globus folder to File
  Selection.
- Added remote filename indexing and the existing boolean/exact-name filters
  without downloading scattering arrays.
- Added Globus Connect Personal collection discovery and selective batch
  transfer of only the matching frame products into a local cache.
- Added transfer-task status checks and one-click activation of a completed
  local cache for the scattering viewers.

## 0.3.1

- Added in-place Globus consent retry without restarting the GUI.
- Preserved every required Globus scope and generated platform-specific consent
  commands for Windows, macOS, and Linux.
- Added refresh/edit controls so a future NSLS2 collection UUID replacement does
  not break remote browsing.
- Clarified Windows update/start commands in the README.

## 0.3.0

- Added browse-only Globus proposal links without starting a transfer.
- Added a cross-platform mounted/local folder navigator with safe `pwd`, `ls`,
  `cd`, and bounded `du` commands on the File Selection page.
- Added an authenticated Globus CLI browser using the active NSLS2 collection,
  with login detection and remote parent/subfolder navigation without transfer.
- Retained path mappings only as an advanced option for genuine existing mounts;
  BNL Duo-authenticated proposal access now uses Globus rather than SSHFS-Win.
- Added project issue-reporting and scientific-contact links to Home.

## 0.2.1

- Added named startup files for Windows, macOS, and Linux.
- Added the cross-platform `python -m pyscattviz` entry point.
- Clarified the Windows `Scripts` and macOS/Linux `bin` environment paths.

## 0.2.0

- Consolidated Yugang Zhang's earlier pyViz plotting library under
  `pyscattviz.plotting`.
- Added 1D, 2D, 3D, and N-D plotting, themes, custom colormaps, layouts,
  overlays, transforms, label cleanup, and figure export.
- Added the Publication Plot GUI page for selected circular-average curves.
- Preserved the lazy filename and selected-frame data-loading model.

## 0.1.0

- Added the initial Globus/local data-source workflow.
- Added lazy boolean and exact-list filename selection.
- Added GISAXS/GIWAXS and transmission SAXS/WAXS viewers.
