# Files: PC3S devices and workbooks

## PC3S device files

PC3S saves a device with its Save button as a text file of `Group.Name=value` lines. picaflor-s reads and writes the same
format ({mod}`picaflor_s.devicefile`), so devices move both ways between picaflor-s and PC3S v1.0 in Excel:

```python
dev.to_file("topcon_front.txt")                       # inputs only (output cells blank)
dev.to_file("topcon_front.txt", results=dict(          # with results in PC3S's output cells
    J01=rec["J01"], J02=rec["J02"], Gsh=rec["Gsh"], iv=rec["iv"],
    sheet_rho=rho["sheet_rho"], sheet_rho_voltage=rho["voltage"], sheet_rho_current=rho["current"],
    spectral_rows=spec["rows"]))
dev = PC3SDevice.from_file("topcon_front.txt")        # written by picaflor-s or by PC3S
```

```text
Program.Name=PC3S
Program.Version=Version 1.0  Dec 2020
Dashboard.ContactVoltage=0.5
Dashboard.ContactMode=Bipolar
...
Device.TextureType=Pyramids
Device.DiffusionPeak=1.5E+19
...
Illumination.CoatingData=5,75,0,1.76...,2.1,0,...      (a sheet range, row by row)
picaflor_s.Resolution=40
```

- The groups are PC3S's: Dashboard, Device, Illumination, Data. PC3S ignores names it does not know, so the extra
  `picaflor-s` group (resolution, convergence, iteration limit, damping, spectral wavelengths) does not disturb it.
- Reading a PC3S file without a `picaflor-s` group keeps the `PC3SDevice` defaults for those inputs.
- Values round-trip exactly (floats written with `repr`). Files saved by PC3S are read as Excel wrote them; a cell
  holding a formula cannot be evaluated outside Excel and is an error.
- `picaflor_s.devicefile.read_results(path)` returns the output cells; `same_device(a, b)` lists the fields that differ.

Tutorials 06–09 save their devices with results in `examples/output/` (`topcon_front.txt`, `shj_front.txt`,
`topcon_rear.txt`, `example_device.txt`).

## PC3S workbooks

```python
dev = PC3SDevice.from_workbook("PC3S v1.0.xlsm")
```

reads the saved state of the Device, Dashboard and Optics sheets of a PC3S workbook (cell values as last saved by
Excel; no Excel needed). `python -m picaflor_s.xlsm book.xlsm Sheet!A1:C5` prints cells from the command line.

## Node data

`picaflor_s.devicefile.save_3d(s, path)` writes the solved state as PC3S's "Save 3D" button does: a CSV with x, y, z (µm),
φ_p, φ_n, ψ (V) for every node, x fastest.

## From picaflor

Code written for picaflor 1.0.0's PC3S module runs unchanged against `picaflor_s.pc3s`, which re-exports the same names (the old PC3S module of picaflor was removed on 13 November 2026). picaflor-s's results go into a picaflor device with {mod}`picaflor_s.coupling` ({doc}`coupling`).
