# 2026-12-04 Phase0 rule evidence cross-check (not training certification)

Source: Equim-chan/Mortal fixed upstream 0cff2b52982be5b1163aa9a62fb01f03ce91e0d2, libriichi/src/arena/game.rs (64–172, 222–228), board.rs (241–290, 342–430, 513–610), mortal/train.py (49–56, 154–198). Product source 618eb5b33a4c41b6a758e730deb5d4252cc14909:index.html (rule defaults 580–630, terminal 1938–1993, multiple ron 2088–2100 and 2206–2218, selected rule 5011). Pinned S42 checkpoint public card/config verified separately in 47124719077. Actual complete training corpus rule composition is not proven by upstream arena source: upstream trainer reads configurable datasets. Do not claim training rules equal arena settings.

| Item | upstream arena | product development | evidence disposition |
|---|---|---|---|
| 4-player hanchan, starting score | BatchGame::tenhou_hanchan length 8, [25000;4] | 4 players / real and coach length 2 (8 scheduled rounds), 25000 | static alignment to arena only |
| Bankruptcy | score <0 | score <0 | static alignment |
| Extra rounds | 30000 threshold, dealer continuation priority, max west 4 | extension mode 2, 30000, max west 4 | static close; exact corner fixtures needed |
| End on dealer continuation | dealer top and >=30000; initial fixed seat priority | oyaIsTop via guanjun (initial order), >=30000, no sole-top override | static close; tie/abortive/exhaustive branch coverage needed |
| Exhaustive draw | dealer tenpai continuation, 3000 transfer, nagashi mangan | renchan mode 2, noten transfer and nagashi enabled | fixture needed |
| Multiple ron | board handle_hora iterates up to three winners in order; first gets sticks/honba | max simultaneous wins 2; three ron abortive draw including chankan in Tenhou research rule | concrete upstream arena discrepancy; do not silently change rules |
| Red, kuikae, furiten, kan, yakuman details | not all checked | red m/p/s 1, kuitan true, no kuikae, double yakuman false | open |
| Evaluation reward | checkpoint config rank 6/4/2/0 gamma1 GRP | raw Q comparison; no conversion from score/tenhou pt | formal gate closed |

What this establishes: comparable upstream baseline for a bounded compatibility audit; not exact checkpoint training conditions. Preserve separate unverified rule profile. No official skill or calibrated educational importance scores. No additional data acquisition / research experiment in this audit. Use already established 1679/6990 evidence only within its stated scope; native candidate and product browser runs are synthetic developmental coverage, not independent human calibration. Product code changes continue on dedicated branch. Final distribution/real iPhone gate remains open.
