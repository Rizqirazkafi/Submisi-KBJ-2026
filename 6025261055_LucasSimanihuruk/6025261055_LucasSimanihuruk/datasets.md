# Datasets

All test images come from the **USC-SIPI Image Database** (grayscale `.tiff` files).

- Database home: https://sipi.usc.edu/database/
- Accessed: Dec. 9, 2026

| Image | File name used in the notebook | Size used in the experiment |
|---|---|---|
| Aerial | `Aerial.tiff` | 256 x 256 |
| Baboon | `Baboon.tiff` | 512 x 512 original, downscaled to 256 x 256 (`cv2.INTER_AREA`) |
| Boat | `Boat.tiff` | 512 x 512 original, downscaled to 256 x 256 (`cv2.INTER_AREA`) |
| Chemical plant | `Chemical plant.tiff` | 256 x 256 |
| Clock | `Clock.tiff` | 256 x 256 |
| Moon Surface | `Moon Surface.tiff` | 256 x 256 |
| Pepper | `Pepper.tiff` | 512 x 512 original, downscaled to 256 x 256 (`cv2.INTER_AREA`) |
| Resolution Chart | `Resolution Chart.tiff` | 256 x 256 |

The images themselves are not redistributed in this repository. Download them from the USC-SIPI
database (volumes *Aerials* and *Miscellaneous*), keep the file names above, and upload the eight
files when the notebook asks for them.

Secret messages are random bits generated with a fixed seed (`seed=0`) inside the notebook, so no
message file is needed.
