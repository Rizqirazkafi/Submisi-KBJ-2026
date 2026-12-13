# Datasets

## Cover images

| Image(s) | Folder | Source | License |
|---|---|---|---|
| Baboon, Peppers, Barbara, Goldhill (grayscale, 512×512) | `src/Images/` | USC-SIPI Image Database: <https://sipi.usc.edu/database/> (copy from the IRJT-Secure repository) | terms of the USC-SIPI database |
| CT-Chest, XRay-Chest | `src/Images-dicom/` | TCIA LIDC-IDRI: <https://doi.org/10.7937/K9/TCIA.2015.LO9QL9SX> | CC BY 3.0 |
| CT-Abdomen | `src/Images-dicom/` | TCIA Pancreas-CT: <https://doi.org/10.7937/K9/TCIA.2016.tNB1kqBU> | CC BY 3.0 |
| MRI-Brain | `src/Images-dicom/` | TCIA UPENN-GBM: <https://doi.org/10.7937/TCIA.709X-DN49> | CC BY 4.0 |

The Cancer Imaging Archive (TCIA): <https://www.cancerimagingarchive.net/>.
One slice was taken from each TCIA collection. The DICOM pixel values were scaled to 8 bits
(min–max) and resized to 512×512, then saved as TIFF.

## Payloads (secret data)

| Folder | Source |
|---|---|
| `src/Payloads/` | random binary payloads of 1–100 kb from the IRJT-Secure repository: <https://github.com/IrsyadFikriansyah/IRJT-Secure> |
| `src/Payloads-variasi/` | made for this work: 5 binary messages (random bits) and 5 text messages (lorem ipsum words) of 1, 10, 50, and 100 kb |
