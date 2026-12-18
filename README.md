# Seed finder for SCP: Containment Breach Ultimate Edition Reborn (v2.2 Beta and v1.5.6)

Predicts where the fixed rooms (SCP-914, keycard rooms, checkpoints, gates...) end up for
a seed, and searches for seeds where a route is as short as possible. Python 3 only, no
packages needed.

```
python3 seedfinder.py search --route silverkey --tries 5000000     # uses every core
python3 seedfinder.py search --route silverkey --workers 64         # choose the core count
python3 seedfinder.py search --route silverkey --words              # easy word seeds like 'bigfrogpizza'
python3 seedfinder.py search --route myroute.txt --words            # your own route file
python3 seedfinder.py show "SEED" --route silverkey                 # map + route for one seed
python3 seedfinder.py search --route silverkey --diabolical         # the worst maps instead (see below)
python3 seedfinder.py search --route silverkey --all               # test EVERY possible map (~2.1 million)
python3 seedfinder.py makeseed catdotdesk13                         # other seeds that make the same map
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

## --diabolical

The opposite of a normal search, on the same route. It finds maps where the normal shortest
route walks through the most nasty rooms: 939, 049, 966, the smoky HCZ rooms (096,
room2_test_hcz) and the EZ server room. Then it ranks by the most rooms walked, the most
backtracks and the worst tesla odds. The route's `never` rooms are ignored. The route is
never forced through a room: each leg is still the shortest walk, and nasty rooms only
decide between walks of equal length. Use `--diabolical` with `show` as well to see that route.

## Every map: --all

The game turns a seed into a number, and a 15-character seed can't make a number past 2^21,
so the game can only make 2,097,151 different maps (many seeds share one map:
`catdotdesk13`, `sillybrick95` and `gemclamlog97` are all map #120993). `--all` tests every
one of them, so the result is the true best (or, with `--diabolical`, the true worst) for the
route. It then works backwards from each winning map number to a seed you can type: a word
seed if one exists (about 3 maps in 4), otherwise plain letters and digits.

## SCP-005 and the pocket-dimension labyrinth

`show` also tells you where SCP-005 is for the seed (in its chamber, crystallized in 409's
chamber, or in room2_scientists). Only when it is in its own chamber does walking up to it spring
SCP-106's trap, which drops you into a labyrinth inside the pocket dimension. The labyrinth is
the same in every game; draw it with:

```
python3 tools/pd_labyrinth_map.py --game "PATH\TO\GAME" --out lab.png --seed "LETITRIDE!"   # needs Pillow
```

You land on one of 4 random spots, SCP-106 starts at a fixed spot, 10 doors only open with
SCP-005, and the two openings in the outer wall (east and west) lead back to SCP-005's chamber.

## Game versions

`--version 2` (default) is UER 2.2 Beta, `--version 1` is UER 1.5.6. Works with `show` and
`search`. In 1.5.6, SCP-513 (the sinkhole room) is in HCZ instead of LCZ, 939's room moves
differently, and random LCZ hallways are tesla gates a bit more often (20% vs 19%).
