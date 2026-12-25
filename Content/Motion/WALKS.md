# Walks.afs

Twelve ways of walking in one network of 14,529 numbers: Neutral, Drunk, Old, Depressed, Proud, Angry,
Zombie, Rushed, Heavyset, Strutting, HandsInPockets, LimpLeft. `AFStyle.h` loads and runs it.

It is trained on the forward walks of the 100STYLE dataset by Ian Mason, Sebastian Starke and Taku Komura,
https://zenodo.org/records/8127870, licensed CC BY 4.0. The recordings were converted to body directions per step
and are not included. Keep this credit if you ship the file or a network trained from it.

To train your own, download `100STYLE.zip` and run, with NumPy, SciPy and PyTorch:

    WALKS_ZIP=/path/to/100STYLE.zip python Tools/Motion/train_walks.py
    python Tools/Motion/export_walks.py

Edit the list `S` in `train_walks.py` to choose other styles from the dataset.
