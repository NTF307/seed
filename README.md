# Seed finder for SCP: Containment Breach Ultimate Edition Reborn v2.2 Beta

Predicts where the fixed rooms (SCP-914, keycard rooms, checkpoints, gates...) end up for
a seed, and searches for seeds where a route is as short as possible. Python 3 only, no
packages needed.

```
python3 seedfinder.py search --route keycards --tries 5000000      # uses every core
python3 seedfinder.py search --route keycards --workers 64          # choose the core count
python3 seedfinder.py search --route keycards --words              # easy word seeds like 'bigfrogpizza'
python3 seedfinder.py search --route silverkey --words            # white key + info center + 914 route
python3 seedfinder.py show "SEED" --route keycards                  # map + route for one seed
python3 seedfinder.py rooms                                         # room names for --to
```

Routes are defined in `ROUTES` in `seedfinder.py`. Seeds are case-sensitive.

Check a seed in game by setting `Debug Mode = 1` under `[Global]` in
`%AppData%\scpcb-ue\Data\options.ini`: a new game then shows the generated map.

Not predicted: random filler rooms, items, where the pocket dimension exits, and a rare
fix-up at the end of generation that can swap two rooms of the same shape.
