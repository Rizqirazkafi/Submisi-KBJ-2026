# Datasets

All three datasets are public. They are not redistributed in this folder. The experiments ran on Kaggle with the
Kaggle mirrors below attached as inputs; `src/notebooks/00_data_inventory.ipynb` checks the files before a run.

| Dataset | Used for | Original source | Kaggle mirror used | Reference (`paper/references.bib`) |
|---|---|---|---|---|
| WUSTL-IIoT-2021 | Baseline, attack and defence experiments | https://www.cse.wustl.edu/~jain/iiot2/index.html | https://www.kaggle.com/datasets/mskrcnis/wustl-iiot-2021-updated | `wustl`: Zolanvari, Ghubaish and Jain, ICNSC 2021, doi:10.1109/ICNSC52481.2021.9702157 |
| UNSW-NB15 | Baseline, attack and defence experiments | https://research.unsw.edu.au/projects/unsw-nb15-dataset | https://www.kaggle.com/datasets/dhoogla/unswnb15 | `unsw`: Moustafa and Slay, MilCIS 2015, doi:10.1109/MilCIS.2015.7348942 |
| CIC-IDS-2017 | Baseline realism check only | https://www.unb.ca/cic/datasets/ids-2017.html | https://www.kaggle.com/datasets/dhoogla/cicids2017 | `cicids2017`: Sharafaldin, Habibi Lashkari and Ghorbani, ICISSP 2018, doi:10.5220/0006639801080116 |

To run locally, download the mirrors into `src/data/` with the sub-folders
`datasets/mskrcnis/wustl-iiot-2021-updated`, `datasets/dhoogla/unswnb15` and `datasets/dhoogla/cicids2017`, or set
`B0_INPUT_ROOT` to another folder (see `src/README.md`).
