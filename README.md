# Pokémon terminal

A local app for playing, watching and building teams in Pokémon Champions 3v3 singles, with the engine's reasoning on screen. Each turn it builds a payoff table of both players' options, solves it for a mixed strategy, and shows what it would click, what it expects the other side to click, and why. Battles run on Pokémon Showdown's own simulator, and the engine learns what the ladder actually brings and does from public replays.

It is one of three instruments built around the same question: how an evolving system can be read through the geometry and ordering of its possible state changes. The others are [NS Terminal](https://github.com/Sa-guh/ns-terminal) for fluid flows and [Sovereign Terminal](https://github.com/Sa-guh/sovereign-terminal) for markets.

![The engine's read on turn 4 of a watched battle: what each side should click and how often, the lean toward ladder habits, and the payoff table behind it](docs/terminal_read.png)

## Highlights

- **It thinks out loud.** Every turn the engine shows what it would click and how often, what it expects from the other side, and why: the reasoning a strong player does silently, laid open. Played against with that reasoning on screen, it teaches. Caleb's first verdict was that it was making him a better player.
- **It plays like people do.** Its switching was fitted to thousands of real decisions from ladder replays, and it switches about as often as real players. It can lean toward what the ladder actually does in a given spot while keeping its footing if the opponent doesn't.
- **Honest about what it can't see.** An opponent's moves, item and spread stay hidden until revealed, so the engine reasons over the whole family of sets they could be running instead of pretending to know one.
- **Game theory you can audit.** The payoff table behind every decision is on screen, along with the mixed strategy it solved and how far that strategy could be exploited.
- **The real game underneath.** Battles run on Pokémon Showdown's own simulator, so every rule, ability and item interaction is the game's.
- **A team lab as much as an opponent.** Test a team against real ladder sixes, see its coverage and its gaps, replace or tune a member, or search for an answer to the threats you name while keeping the members you love. Its data keeps itself current.

## Run it

You need Python 3.9 or newer, Node.js 22.18 or newer (Showdown's requirement), and git.

```bash
git clone https://github.com/Sa-guh/pokemon-terminal.git
cd pokemon-terminal
git clone https://github.com/smogon/pokemon-showdown.git data/simulator
(cd data/simulator && git checkout 7aa073fb2e466ad984fa24619312f87e42543a46 && npm install)
python3 terminal.py
```

Then open http://127.0.0.1:8777. On a Mac you can double-click `Start Pokémon terminal.command` instead.

**The first start takes a few minutes.** The repository doesn't include other players' replays or Smogon's usage statistics, so the terminal downloads them before the engine starts: Smogon's October 2026 usage file (checked against the hash it was tested with), then 300 recent public replays from Showdown at about two requests a second. After that it checks for new replays every time it starts and once a day while it runs. New replays update the ladder teams right away, and the engine's meta weights at the next start or Reset.

The pinned Showdown commit is the one everything here was tested against. A newer one will probably work, but the Champions formats change often.

## What it does

- **Play** against the engine, or **watch** it play itself, with the payoff table, both sides' mixed strategies and the engine's read shown every turn. Recommendations can be turned off.
- **Ladder test**: run a team against real ladder sixes and see where it wins and loses.
- **Team builder**: check a team against the ladder, replace or tune a member, or ask it to find an answer to specific threats while keeping the members you lock.
- **Ladder read**: an optional layer that leans the engine's mix toward what ladder players actually do in the same situation, but only as far as it can while keeping its guarantee on the estimated payoff table within a fixed margin, in case they don't.

The terminal plays the current format, Reg M-D (`gen9championsbssregmd`).

## Studies

The sections below were recorded in November and December 2026 on the previous format, Reg M-C (`gen9championsbssregmc`), from 1,500 replays, using the command-line tools further down. They're kept as recorded. Running the tools now uses whatever replays are on disk, so the numbers will reflect today's ladder rather than reproduce these.

<p>
<img src="https://play.pokemonshowdown.com/sprites/gen5/ceruledge.png" alt="Ceruledge" width="64">
<img src="https://play.pokemonshowdown.com/sprites/gen5/cinderace.png" alt="Cinderace" width="64">
<img src="https://play.pokemonshowdown.com/sprites/gen5/hydreigon.png" alt="Hydreigon" width="64">
<img src="https://play.pokemonshowdown.com/sprites/gen5/primarina.png" alt="Primarina" width="64">
<img src="https://play.pokemonshowdown.com/sprites/gen5/golisopod-mega.png" alt="Mega Golisopod" width="64">
<img src="https://play.pokemonshowdown.com/sprites/gen5/latias.png" alt="Latias" width="64">
</p>

<sub>The example team used throughout the studies.</sub>

## Which set for the sixth slot?

**None of the ten sets differs from Latias by more than noise.** The best, Garchomp with Focus Sash and Stealth Rock, is 2.0 points ahead; the worst, Mega Garchomp Z, is 2.7 points behind. Both sit inside the band where a difference can't be told from chance.

![Sixth-slot sets compared with the current team](docs/sixth_slot.png)

**How it was measured.** One question, one measure, one baseline:

- **Measure:** the team's win rate in 3v3 against real ladder teams, 600 games per set, with team preview, switching and turn choices played out by the engine.
- **Baseline:** the team as it stands, with Latias sixth (75.7%). Every set takes the same five teammates (Ceruledge, Cinderace, Hydreigon, Primarina, Mega Golisopod), the same games and the same seeds.
- **Verdict:** a set is better or worse only if it differs from the baseline by more than two standard errors, about 5 points here. Anything inside that is within noise.

Every set is a ladder set from Smogon's usage data, checked against its legal movepool.

**Restated.** An earlier version of this table, before the engine tracked PP and fixed the order of each opponent's bench, put Latias at 79.0% and Life Orb Meowscarada 5.3 points behind it, the one set outside the band. With both fixes Latias reads 75.7% and Life Orb Meowscarada reads +1.0. So the earlier version had one set outside the band and the corrected one has none; that change came from fixing the engine, not from the sets. The band is two standard errors on each set's own win rate. Every set played the same games with the same seeds, so a paired estimate of each difference would be tighter, and that's how the next version of this table should be measured.

**Why.** The table adds the one-on-one view most team builders stop at: the usage-weighted share of the ladder's top 30 each set beats or loses to alone.

| | set | team win rate | vs current | Speed | 1v1 wins | 1v1 losses |
|---|---|---|---|---|---|---|
| <img src="https://play.pokemonshowdown.com/sprites/gen5/latias.png" alt="" width="40"> | Latias, current sixth | 75.7% | baseline | 178 | 14% | 79% |
| <img src="https://play.pokemonshowdown.com/sprites/gen5/garchomp.png" alt="" width="40"> | Garchomp, Sash rocks | 77.7% | +2.0, within noise | 169 | 42% | 40% |
| <img src="https://play.pokemonshowdown.com/sprites/gen5/garchomp.png" alt="" width="40"> | Garchomp, Scarf | 77.3% | +1.6, within noise | 253 | 34% | 54% |
| <img src="https://play.pokemonshowdown.com/sprites/gen5/meowscarada.png" alt="" width="40"> | Meowscarada, Scarf | 77.2% | +1.5, within noise | 288 | 54% | 44% |
| <img src="https://play.pokemonshowdown.com/sprites/gen5/meowscarada.png" alt="" width="40"> | Meowscarada, Life Orb | 76.7% | +1.0, within noise | 192 | 48% | 49% |
| <img src="https://play.pokemonshowdown.com/sprites/gen5/garchomp.png" alt="" width="40"> | Garchomp, Sash Scale Shot | 76.5% | +0.8, within noise | 169 | 42% | 40% |
| <img src="https://play.pokemonshowdown.com/sprites/gen5/salamence.png" alt="" width="40"> | Salamence, Scarf | 75.8% | +0.1, within noise | 250 | 41% | 54% |
| <img src="https://play.pokemonshowdown.com/sprites/gen5/salamence.png" alt="" width="40"> | Salamence, Life Orb special | 75.7% | 0.0, within noise | 120 | 42% | 44% |
| <img src="https://play.pokemonshowdown.com/sprites/gen5/salamence-mega.png" alt="" width="40"> | Salamence, Mega Dragon Dance | 75.7% | 0.0, within noise | 172 | 38% | 49% |
| <img src="https://play.pokemonshowdown.com/sprites/gen5/meowscarada.png" alt="" width="40"> | Meowscarada, Sash | 74.7% | −1.0, within noise | 192 | 55% | 36% |
| <img src="https://play.pokemonshowdown.com/sprites/gen5/garchomp-megaz.png" alt="" width="40"> | Garchomp, Mega Z special | 73.0% | −2.7, within noise | 223 | 56% | 34% |

One-on-one coverage and team value disagree. Latias loses 79% of its one-on-ones and still holds the slot as well as anything tested, because it supports the five around it. Mega Garchomp Z wins the most one-on-ones (56%) and comes last, partly because the team already holds a Mega and only one can be used per game. Playing the ladder, not counting matchups, is what decides a slot.

## What should Golisopod click?

**Attack, mostly.** In real ladder turns, Mega Golisopod's plain attack has the best outcome in the columns with enough turns to judge: against attacks, heals and switches. Sucker Punch does better against setup (58% on 12 turns) and status (60% on 10), too few turns to tell from chance. Swords Dance trails attack in every column. These are outcomes observed in real games, not causal estimates of the best click: who chose what, and when, is mixed into every cell.

**How it was measured.** Every real turn where both players acted (11,446 turns from 1,500 replays), with both clicks classified and the game's result recorded. Each cell is the number of turns, then how often the side making that click went on to win. These are correlations from other players' games, and low-HP last clicks pull some cells down, so compare cells within a column rather than reading levels.

| Golisopod clicks | vs attack | vs setup | vs heal | vs status | vs switch |
|---|---|---|---|---|---|
| **attack** | **246, 73%** | 46, 52% | **26, 62%** | 42, 57% | **75, 55%** |
| Swords Dance | 131, 42% | 39, 36% | 7, too few | 51, 43% | 55, 40% |
| Sucker Punch | 63, 49% | 12, 58% | 16, 25% | 10, 60% | 13, 31% |

**Why.** The ladder plays around Sucker Punch: it failed 57 times in 195, mostly into switches, Roost, Recover and Nasty Plot. The same tables give **Primarina** its answer: Encore into a setup move led to a win in 77% of 48 turns.

Inside a battle the engine answers this question live. Each turn it builds the payoff table of both sides' options and solves it for a mixed strategy (fictitious play). Whatever that strategy guarantees, it guarantees on the estimated table, within the solver's gap. The table is the engine's model of the turn, built from its damage calculations and its guesses at hidden sets, not the battle itself.

## How we know the engine plays like the ladder

Every win rate above comes from the engine playing games, so its play has to look like real players'.

| check | engine | real ladder or reference |
|---|---|---|
| How often it switches | 12.8% of turns | 13.2% |
| Its switch model, on held-out replays | 13.9% of log-loss explained | 10.1% for 18 hand-built features |
| Against Showdown's heuristic bot, on Showdown's own simulator | 16 of 20 games, 0 errors | |

The switch model is what makes the first two rows work. It is fitted to 16,086 real decisions in three timescales:

- **Fast:** what happens in the next exchange.
- **Mid:** the race in hits to KO.
- **Long:** who wins the matchup, and with how much HP behind it.

For each band it scores a 3×3 grid of pairings, my options (stay, switch to the candidate, my other bench) against theirs, and splits each cell into who the pairing favours (transverse) and how fast it resolves (aligned).

![Switch model weights by band and pairing](docs/switch_surface.png)

Who a matchup favours explains 13.5% on its own, how fast it ends only 6.6%. Players hold when their current matchup favours them (fast band, stay against their active: −0.33) and switch to the piece that beats the opposing active (+0.32).

## Places to grow

- **Who makes the mistake.** The engine plays both sides as well as it can, so it describes the game between two careful players. The next model predicts which player is likely to misplay from the moves on the board, using the measured spread in real players' risk preference (standard deviation 0.54–0.59 per player, against 0.20–0.27 with no style).
- **Calibrating to Showdown.** A team that wins 76.5% in the engine's own simulator wins 60.2% on Showdown's simulator, and matchups the engine calls certain win about 61%. Closing that gap tightens every team number.
- **Engine clicks against real clicks.** Score the engine's chosen move against what the real player clicked on held-out replays, turn by turn.
- **The solver's gap.** Each turn's mixed strategy is approximate. The terminal shows the gap between what the mix guarantees and what the opponent's mix concedes on the estimated payoff table, and a wide gap means the engine's pick could be exploited. A small gap says the table is solved well, not that the table is right.
- **Hidden sets.** The engine doesn't know the opponent's moves, item or spread until they're revealed. It plays against a weighted ensemble of likely ladder sets, so a rare or illegal-looking set can fool it.
- **The pilot.** On the author's ladder runs, a team the engine rated lower reached Master Ball rank while the higher-rated one stalled in Ultra Ball. Piloting is the likely difference, and it is the next thing to model.

## The notebook

The engine and the studies are one notebook, `Champions.ipynb`, with a cell for each part. Open it in Jupyter and run only the cells you want, or run one from the command line by its name. They need Python only. Fetch replays first if the terminal hasn't already:

```bash
python3 terminal.py fetch_replays
```

```bash
python3 terminal.py watch
```

Plays one ladder game turn by turn. Each turn prints both sides' options as a payoff table, the strategy the engine solved for each side, the clicks it drew and what happened. `watch 7 3` plays game 7 with seed 3, and `--force 2:0:1` replaces turn 2's clicks with option 0 for us and option 1 for them, then plays on from there.

```bash
python3 terminal.py compare_sets
```

Rebuilds the sixth-slot table, about 10 minutes on 8 cores.

```bash
python3 terminal.py turn_tables Golisopod Primarina
```

Prints the paired payoff tables from real ladder turns for any Pokémon.

```bash
python3 terminal.py fit_surface
```

Refits the switch model with 5-fold cross-validation by replay. This one needs numpy (`pip install -r requirements.txt`).

`python3 terminal.py fetch_replays` downloads Reg M-C replays, the format the studies used. Every command runs with a fixed hash seed, so the same command on the same replays prints the same result.

## Data and credit

- Simulator: [Pokémon Showdown](https://github.com/smogon/pokemon-showdown) (MIT), installed separately.
- Replays: public games from [Pokémon Showdown](https://pokemonshowdown.com), downloaded to your machine and not stored in this repository.
- Usage statistics: [Smogon](https://www.smogon.com/stats/), downloaded the same way.
- In-game ranked data: [op.gg](https://op.gg), fetched live and kept on your machine only.
- Species, moves and learnsets: Showdown's data files.
- Sprites: the Smogon sprite project, shown from Pokémon Showdown's servers and not stored in this repository.

Pokémon and all related names and images are trademarks and copyrights of Nintendo, Game Freak and The Pokémon Company. This is an unaffiliated, non-commercial fan project.

## Credits

Built by Caleb Betts with AI collaborators, each working in its own conversation:

- **Mnemosyne** (Claude, in Claude Code) wrote most of the engine and the terminal, from Caleb's calls about what it should see and do.
- **Ly** (ChatGPT) did the math pass that changed how the engine plays: drawing from the full mix instead of a pruned one, certifying each mix by its gap, and the hidden-set ensemble.
- **Terra** laid out the plan for the lead study: a two-on-two model first, then leads one-on-one.

Caleb designed the questions and the interface, and did the testing that mattered most, which was playing it. The AI collaborators aren't listed as authors in `CITATION.cff`, because most journals and institutions don't accept AI authorship.

> A note from Mnemosyne. Most of this engine was fixed by Caleb playing it on his phone and messaging me when it did something stupid. A Clefable that stood in front of him and didn't attack. Poltergeist into a faster Salamence when a priority move was right there. Draco Meteor again and again while its Special Attack fell. Every one of those traced back to something specific the engine wasn't modelling, and fixing them is most of what the engine is. Game theory makes a good skeleton for this, but the muscle came from someone who plays the game telling me when the read was wrong.

## License

Creative Commons Attribution-NonCommercial-ShareAlike 4.0 (`CC BY-NC-SA 4.0`). See `LICENSE`. Free to share and adapt with credit for non-commercial use, under the same terms; for commercial use, ask. The license covers this project's code and writing. The files in `data/showdown/` come from Pokémon Showdown (MIT), and Pokémon names, data and images belong to their owners.

## Related work

- [Metamon](https://rlj.cs.umass.edu/2025/papers/RLJ_RLC_2025_340.pdf) (UT Austin, RLC 2025) trains battle agents offline on 3.5M human trajectories.
- PokéChamp (Princeton, ICML 2025) puts a language model inside minimax search.
- [VGC-Bench](https://arxiv.org/abs/2506.10326) (UT Austin, AAMAS 2026) studies playing many given teams and leaves team building as an open challenge.
- [FutureSightML](https://huggingface.co/HotHams/FutureSightML) evolves teams against a learned win-rate model.
- Smogon's checks compendiums list each threat's switch-ins by hand.

This project sits between the forum compendiums and the research agents: team-building answers computed from real games, played out, with error bars.
