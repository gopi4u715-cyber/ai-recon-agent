# Reconciliation exceptions memo

Cases investigated: 45 (5 major breaks, 40 likely date shifts). Failed: 0.
Numbers quoted in evidence: 637; found in tool results: 615 (97%).

## Verdicts

- timing_difference: 25
- unclear: 16
- both_sources_agree_on_move: 2
- source_error_suspected: 2

## Major breaks

### EURUSD 2025-03-05: both_sources_agree_on_move (medium confidence)
- Both sources rose on 2025-03-05: Yahoo ret 0.0135389 (1.0485 to 1.0627) and FRED ret 0.0222138 (1.0534 to 1.0768). The direction matches, but the size differs.
- The gap widened to diff_pct -1.309 on 03-05. Neighbouring days ran from -0.783 to 0.218, and FRED is mostly above Yahoo.
- GBPUSD (-0.54207) and USDJPY (0.657839) also broke on 03-05. Equity and VIX rows matched, so the break looks specific to FX.
- Next step: Pull the intraday EURUSD series and each source's snapshot time for 2025-03-05 to test whether a timing offset explains the extra 0.87% FRED move. Escalate to the vendor if it does not.

### USDJPY 2025-04-03: timing_difference (medium confidence)
- Both sources fell on 2025-04-03, but by different amounts. A went 149.783 to 147.872. B went 149.98 to 146.04. The gap is diff_pct 1.254.
- The gap reverses and shrinks nearby. diff_pct is 0.206 on 04-04, -1.708 on 04-07 and 0.523 on 04-08. That looks like noisy offsets rather than a persistent level error.
- On the same date EURUSD (diff -1.29665, Date shift likely) and GBPUSD (-0.508543, Minor break) also differ. Their sign is consistent with USD being stronger in A than in B, as with USDJPY.
- Dow Jones, Nasdaq, S&P 500 and VIX match exactly. Only FX pairs break, which points to an FX-specific snapshot-time effect and not a feed-wide error.
- Next step: Confirm the FRED series' observation time and Yahoo's close cutoff for FX. Then compare against an intraday USDJPY source for 2025-04-03 to see whether 146.04 or 147.872 matches the relevant timestamp.

### EURUSD 2025-04-10: timing_difference (medium confidence)
- EURUSD diff_pct is -2.144 on 2025-04-10. It narrows to -0.593 on 2025-04-11, when Yahoo ret is 0.0279194 against FRED 0.0118835, so Yahoo catches up.
- USDJPY breaks on the same date (2.1193% diff) and GBPUSD does too (-0.885269%). The USD-pair breaks are consistent with a USD move, not an EURUSD-only error.
- Both sources show the same EURUSD direction on 04-09 (FRED ret 0.0117302, Yahoo 0.00596245). On 04-10 they split: FRED 0.0137681, Yahoo -0.00258472.
- Dow Jones, Nasdaq, S&P 500 and VIX match exactly on 04-10. The break is confined to FX pairs, so this is not a feed-wide failure.
- Next step: Confirm the FRED and Yahoo snapshot times for FX on 2025-04-10. Pull an intraday EURUSD series to see whether the Yahoo close lags the FRED noon-style fix. If not, escalate as a Yahoo error.

### USDJPY 2025-04-10: timing_difference (medium confidence)
- USDJPY 2025-04-10: price_a 147.399 vs price_b 144.34 (diff_pct 2.119). Neighbouring days differ by only 0.123 to 0.523, except 04-07 at -1.708.
- Source A swung 145.845 → 147.399 → 143.747 over 04-09 to 04-11. Source B drifted down steadily: 145.09 → 144.34 → 143.57. The gap closes by 04-11.
- EURUSD breaks on the same date in the opposite direction (-2.14383%, Major break). GBPUSD is also off by -0.885269%. This points to a USD-wide move between the two sampling times.
- Dow Jones, Nasdaq, S&P 500 and VIX all match on 04-10. The break is confined to FX, so it doesn't look like a pipeline-wide fault.
- Next step: Confirm the actual snapshot times of the Yahoo close and the FRED series. Then compare against an intraday USDJPY and EURUSD source for 2025-04-10 to confirm the USD move.

### VIX 2026-02-06: source_error_suspected (medium confidence)
- VIX matches exactly on every other day from 2026-02-02 to 2026-02-11, such as 21.77 on 02-05 and 17.36 on 02-09. A fixed timing offset would show up on other days too.
- On 2026-02-06 VIX shows price_a 20.37 against price_b 17.76, a diff_pct of 14.696 and a Major break. It is a one-day, one-instrument outlier.
- S&P 500 (6932.3), Nasdaq (23031.2) and Dow Jones (50115.7) match exactly on the break date. The equity indices don't show the same disagreement.
- Only FX has other breaks that day: GBPUSD is a Minor break and EURUSD, USDJPY and US 10Y are Matches. None of them is near the size of the VIX gap.
- Next step: Pull the official VIX close for 2026-02-06 from the primary source (Cboe) to see whether Yahoo's 20.37 or FRED's 17.76 is wrong. Then correct or flag that source's value.

## Date shifts by instrument

- EURUSD: 4 x timing_difference
- EURUSD: 2 x unclear
- GBPUSD: 3 x timing_difference
- GBPUSD: 4 x unclear
- US 10Y: 1 x unclear
- USDJPY: 1 x both_sources_agree_on_move
- USDJPY: 1 x source_error_suspected
- USDJPY: 15 x timing_difference
- USDJPY: 9 x unclear
