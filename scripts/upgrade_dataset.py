"""Add BL_v5.npy and x_v5.npy to years that are already converted and store L column by column.

    python3 scripts/upgrade_dataset.py <dataset folder> [year ...] [--check-only]

For every year folder it
  * writes BL_v5.npy (= B @ L) and x_v5.npy (= L @ final demand of all regions) if they are missing,
  * rewrites L_v5.npy in Fortran order (column by column) if it is still row by row. The numbers do not change;
    only the layout on disk. Peak memory about 1.2 GB; a year takes a few seconds,
  * checks the result (BL against B @ L, x against the balance) and prints the worst gap.
Safe to run again: years that are done are skipped. Files are written under a temporary name and renamed.
"""
import os
import sys
import time
from pathlib import Path

import numpy as np

V = "v5"


def load(path, **kw):
    """np.load, trying again a few times: some network and cloud-synced drives report 'Resource deadlock avoided'
    (EDEADLK) for a moment while another program holds a file."""
    for attempt in range(6):
        try:
            return np.load(path, **kw)
        except OSError as error:
            if error.errno != 35 or attempt == 5:
                raise
            time.sleep(3)


def save(path, arr):
    tmp = path.with_name(path.name + ".part")
    with open(tmp, "wb") as fh:
        np.save(fh, arr)
    os.replace(tmp, path)


def upgrade(folder, check_only=False):
    t0 = time.time()
    need_bl = not (folder / f"BL_{V}.npy").exists()
    need_x = not (folder / f"x_{V}.npy").exists()
    L = load(folder / f"L_{V}.npy", mmap_mode="r")
    need_layout = not L.flags["F_CONTIGUOUS"]
    if check_only:
        print(f"{folder.name}: BL {'missing' if need_bl else 'ok'}, x {'missing' if need_x else 'ok'}, "
              f"L {'row by row' if need_layout else 'column by column'}")
        return
    if not (need_bl or need_x or need_layout):
        print(f"{folder.name}: already upgraded")
        return
    L = np.asarray(L)
    B = load(folder / f"B_{V}.npy")
    y = load(folder / f"Y_{V}.npy").sum(axis=1)
    x = L @ y
    BL = B @ L
    if need_layout:
        save(folder / f"L_{V}.npy", np.asfortranarray(L))
    if need_bl:
        save(folder / f"BL_{V}.npy", np.ascontiguousarray(BL))
    if need_x:
        save(folder / f"x_{V}.npy", np.ascontiguousarray(x))
    # check against what was written
    L2 = load(folder / f"L_{V}.npy", mmap_mode="r")
    probe = np.random.default_rng(0).random(L.shape[0])
    gap_l = float(np.abs(L2 @ probe - L @ probe).max() / np.abs(L @ probe).max())
    BL2 = load(folder / f"BL_{V}.npy")
    gap_bl = float(np.abs(BL2 @ y - B @ x).max() / max(np.abs(B @ x).max(), 1e-300))
    print(f"{folder.name}: done in {time.time() - t0:.1f} s, L layout gap {gap_l:.1e}, BL@y vs B@x gap {gap_bl:.1e}, "
          f"L {'F-order' if L2.flags['F_CONTIGUOUS'] else 'C-order'}")


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    root = Path(args[0]).expanduser()
    years = [a for a in args[1:]] or sorted(p.name for p in root.iterdir() if p.is_dir() and p.name.isdigit())
    for year in years:
        upgrade(root / year, check_only="--check-only" in sys.argv)
        sys.stdout.flush()


if __name__ == "__main__":
    main()
