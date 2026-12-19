# picaflor.spectra

The ASTM G173-03 reference spectra (global AM1.5G, direct AM1.5D, extraterrestrial), the global and direct ones at their
nominal powers (`spectrum`, `NOMINAL`), and their integrals over the bins of any wavelength grid: a device spectrum table
(`standard_table`, also through {meth}`~picaflor.device.PC3DDevice.with_spectrum`), the photon flux of each bin
(`photon_flux`), the power between two wavelengths (`power`) and the power to which a device's efficiency is referred
(`incident_power`) ({doc}`../modelling/spectra`).

```{eval-rst}
.. automodule:: picaflor.spectra
   :members: astm_g173, spectrum, standard_table, photon_flux, power, incident_power, bin_edges, grid, is_name, SPECTRA,
             NOMINAL
```
