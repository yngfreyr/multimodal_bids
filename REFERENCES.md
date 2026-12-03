# References and attribution

## BIDS standards

- Gorgolewski, K. J., Auer, T., Calhoun, V. D., et al. (2016). The brain imaging data structure, a format for organizing and describing outputs of neuroimaging experiments. *Scientific Data*, 3, 160044. https://doi.org/10.1038/sdata.2016.44
- Niso, G., Gorgolewski, K. J., Bock, E., et al. (2018). MEG-BIDS, the brain imaging data structure extended to magnetoencephalography. *Scientific Data*, 5, 180110. https://doi.org/10.1038/sdata.2018.110
- Nørgaard, M., Matheson, G. J., Hansen, H. D., et al. (2022). PET-BIDS, an extension to the brain imaging data structure for positron emission tomography. *Scientific Data*, 9, 65. https://doi.org/10.1038/s41597-022-01164-1
- Knudsen, G. M., Ganz, M., Appelhoff, S., et al. (2020). Guidelines for the content and format of PET brain data in publications and archives: A consensus paper. *Journal of Cerebral Blood Flow & Metabolism*, 40(8), 1576–1585. https://doi.org/10.1177/0271678X20905433
- BIDS contributors. *BIDS specification*, version 1.11.0 (the version declared in this notebook). https://bids-specification.readthedocs.io/en/v1.11.0/

## Conversion and validation tools

- Gramfort, A., Luessi, M., Larson, E., et al. (2013). MEG and EEG data analysis with MNE-Python. *Frontiers in Neuroscience*, 7, 267. https://doi.org/10.3389/fnins.2013.00267
- Appelhoff, S., Sanderson, M., Brooks, T. L., et al. (2019). MNE-BIDS: Organizing electrophysiological data into the BIDS format and facilitating their analysis. *Journal of Open Source Software*, 4(44), 1896. https://doi.org/10.21105/joss.01896
- Li, X., Morgan, P. S., Ashburner, J., Smith, J., & Rorden, C. (2016). The first step for neuroimaging data analysis: DICOM to NIfTI conversion. *Journal of Neuroscience Methods*, 264, 47–56. https://doi.org/10.1016/j.jneumeth.2016.03.001
- Galassi, A., Norgaard, M., Thomas, A. G., et al. (2024). PET2BIDS: a library for converting Positron Emission Tomography data to BIDS. *Journal of Open Source Software*, 9(100), 6067. https://doi.org/10.21105/joss.06067
- BIDS Validator contributors. *bids-validator* [software]. https://doi.org/10.5281/zenodo.3688707 ; [citation file](https://github.com/bids-standard/bids-validator/blob/main/CITATION.cff).
- Mason, D. L., et al. *pydicom: An open source DICOM library* [software]. https://github.com/pydicom/pydicom ; [citation guidance](https://pydicom.github.io/pydicom/stable/faq/index.html).
- NiBabel contributors. *NiBabel* [software]. https://doi.org/10.5281/zenodo.591597
- Project Jupyter et al. (2018). Binder 2.0 – Reproducible, interactive, sharable environments for science at scale. *Proceedings of the 17th Python in Science Conference*, 113–120. https://doi.org/10.25080/Majora-4af1f417-011

## Sample data and rights

- López Vilaret, K. M., & Rieger, J. (2026). BIDS Manager teaching sample archives, ANCP Lab, Carl von Ossietzky Universität Oldenburg. [Sample data and source information](https://ancplaboldenburg.github.io/bids_manager_documentation/start/sample-data/); [project repository](https://github.com/ANCPLabOldenburg/BIDS-Manager). The BIDS Manager application itself is not used for conversion here; its teaching data are used.
- MEG: 30-second resting-state FIF recording from the multimodal teaching archive; individual recording attribution and licence should be checked in the upstream archive.
- MRI: T1-weighted DICOM from the Neuroimaging Unit, University of Oldenburg. The provider reports consent to show the face; the archive's original data-use terms should be checked before redistributing this image. This tutorial does not deface the MRI.
- PET: OpenNeuro, *PET brain phantoms* [dataset]. https://doi.org/10.70883/RGN3768. CC BY 4.0 according to the Oldenburg sample page; https://creativecommons.org/licenses/by/4.0/. The sample is converted from DICOM into NIfTI with a PET metadata sidecar and relabelled as a composite teaching subject. The original dataset author list and version could not be independently retrieved from its DOI landing page; consult the upstream dataset and archive for full attribution before redistribution.

Only one acquisition per modality is converted. No claim is made that these unrelated acquisitions originate from one individual. The notebook downloads archives at runtime, does not bundle imaging data, and retains the original archives. The repository and this bibliography do not override the original data-use terms. Review original licence and acknowledgement documents before sharing converted data.

## Documentation

- [MNE-BIDS tutorial](https://mne.tools/mne-bids/stable/auto_examples/convert_mne_sample.html)
- [dcm2niix](https://github.com/rordenlab/dcm2niix)
- [PET2BIDS](https://github.com/openneuropet/PET2BIDS)
- [BIDS Validator CLI](https://bids-validator.readthedocs.io/en/latest/user_guide/command-line.html)
- [Binder usage guidelines](https://mybinder.readthedocs.io/en/latest/about/user-guidelines.html)
- [BIDS citation guidance](https://bids-specification.readthedocs.io/en/stable/introduction.html)
- [BIDS Manager citation guidance](https://ancplaboldenburg.github.io/bids_manager_documentation/help/citing/)
