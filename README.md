# Seed finder for SCP: Containment Breach Ultimate Edition Reborn v2.2 Beta

Predicts where the fixed rooms (SCP-914, keycard rooms, checkpoints, gates...) end up for
a seed, and searches for seeds where a route is as short as possible. Python 3 only, no
packages needed.

```
python3 seedfinder.py search --route silverkey --tries 5000000     # uses every core
python3 seedfinder.py search --route silverkey --workers 64         # choose the core count
python3 seedfinder.py search --route silverkey --words              # easy word seeds like 'bigfrogpizza'
python3 seedfinder.py search --route myroute.txt --words            # your own route file
python3 seedfinder.py show "SEED" --route silverkey                 # map + route for one seed
python3 seedfinder.py routes                                        # list the routes in routes/
python3 seedfinder.py rooms                                         # room names for routes and --to
```

Seeds are case-sensitive.

## Making your own route

Routes are plain text files in `routes/`. Copy `routes/silverkey.txt`, rename it, and edit it.
A file you put in `routes/` can be used by name (`--route myroute`); anywhere else, give the path.

```
# notes start with #
never = room3_storage                  # rooms the route may never walk through

White key      = white_key             # Label = room
Info center    = room4_ic
SCP-914        = 914 tesla             # part of a name is fine; tesla = want a tesla gate near it
Elevator room  = room2_shaft teleport  # teleport = you are moved there, costs 0 rooms
Exit           = gate_a_entrance, gate_b  # several rooms = whichever is closest
```

Steps are done in order, starting from the 173 chamber. Mistakes (unknown room, a name
that matches several rooms) are reported with the file's line number.

Check a seed in game by setting `Debug Mode = 1` under `[Global]` in
`%AppData%\scpcb-ue\Data\options.ini`: a new game then shows the generated map.

Not predicted: random filler rooms, items, and a rare
fix-up at the end of generation that can swap two rooms of the same shape.
