# Strategy knobs

Every knob the `channel_trend` strategy accepts, grouped by the word in front of the name.
All of them are off or neutral by default except the shipped ones (channel 30, stop 3 ATR,
trailing 4 ATR, ADX 14 above 25, 200-bar trend filter, no Sunday fills, BTC volatility
percentile at most 90, Chandelier exit confirm, Know Sure Thing confirm).

The research rounds add families; a family is only switched on in the live paper profile
when its idea passed every bar of the gate. See `docs/research/` for each round and
`docs/ESTRATEGIA_REFERENCIA.md` for the shipped rules.

| Family | Knob | What it does |
|---|---|---|
| adx | `adx_period` | ADX filter period (0=off) |
| adx | `adx_min` | Minimum ADX allowed |
| adx | `adx_max` | Maximum ADX allowed (0=off) |
| alt | `alt_days` | Lookback days of the alt/BTC relative return |
| alt | `alt_min` | Alt/BTC relative return threshold in percent for the alt_mode filter |
| alt | `alt_mode` | Alt/BTC relative return over alt_days: above or below alt_min (off=no filter) |
| ao | `ao_fast` | Awesome Oscillator fast SMA bars |
| ao | `ao_slow` | Awesome Oscillator slow SMA bars |
| ao | `ao_mode` | Awesome Oscillator filter: above 0, below 0, confirm the trade side, or off |
| arkk | `arkk_days` | SMA days of ARKK |
| arkk | `arkk_mode` | ARKK against its SMA filter |
| aroon | `aroon_bars` | Aroon bars |
| aroon | `aroon_min` | Aroon oscillator threshold for the aroon_mode filter |
| aroon | `aroon_mode` | Aroon filter: oscillator above the threshold, below the threshold, confirm the trade side, or off |
| atr | `atr_period` | ATR period |
| atr | `atr_pct_min` | Skip entries when ATR/close*100 is below this percent |
| atr | `atr_pct_max` | Skip entries when ATR/close*100 is above this percent |
| atr | `atr_ratio_max` | Skip entries when ATR is above this multiple of its 50-bar average (0=off) |
| autocorr | `autocorr_bars` | Return autocorrelation bars |
| autocorr | `autocorr_min` | Return autocorrelation threshold for the autocorr_mode filter |
| autocorr | `autocorr_mode` | Return autocorrelation filter: above the threshold or below it |
| basis | `basis_bps_max` | Skip longs when the BTC perp basis is above this many bps and shorts when below minus this (0=off) |
| bb | `bb_bars` | Bollinger band bars |
| bb | `bb_k` | Bollinger band standard deviations |
| bb | `bb_min` | Bollinger %B floor for the bb_mode filter |
| bb | `bb_max` | Bollinger %B cap for the bb_mode filter |
| bb | `bb_mode` | Bollinger %B filter: above the floor, below the cap, confirm the trade side, or off |
| body | `body_min` | Minimum close position in the bar range: 0.7 means the top or bottom 30% (0=off) |
| bop | `bop_bars` | Balance of Power EMA bars |
| bop | `bop_min` | Balance of Power threshold for the bop_mode filter |
| bop | `bop_mode` | Balance of Power filter: above the threshold, below the threshold, confirm the trade side, or off |
| breadth | `breadth_min` | Skip entries when market breadth (share of coins above SMA(200)) is below this percent (0=off) |
| breadth | `breadth_max` | Skip entries when market breadth is above this percent (0=off) |
| btc | `btc_corr_days` | Days of daily returns for the BTC correlation |
| btc | `btc_corr_max` | Skip entries when the correlation with BTC is above this (0=off) |
| btc | `btc_corr_min` | Skip entries when the correlation with BTC is below this (0=off) |
| carry | `carry_days` | SMA days of the AUD/JPY carry pair |
| carry | `carry_mode` | AUD/JPY against its SMA filter |
| cci | `cci_bars` | Commodity Channel Index bars |
| cci | `cci_min` | CCI floor for the cci_mode filter |
| cci | `cci_max` | CCI cap for the cci_mode filter |
| cci | `cci_mode` | Commodity Channel Index filter: above the floor, below the cap, confirm the trade side, or off |
| chaikin | `chaikin_fast` | Chaikin oscillator fast EMA bars |
| chaikin | `chaikin_slow` | Chaikin oscillator slow EMA bars |
| chaikin | `chaikin_min` | Chaikin oscillator threshold for the chaikin_mode filter |
| chaikin | `chaikin_mode` | Chaikin oscillator filter: above the threshold, below the threshold, confirm the trade side, or off |
| chandelier | `chandelier_bars` | Chandelier exit bars |
| chandelier | `chandelier_mult` | Chandelier exit ATR multiple |
| chandelier | `chandelier_mode` | Chandelier exit filter: up only, down only, confirm the trade side, or off |
| channel | `channel` | Channel bars |
| cmf | `cmf_bars` | Chaikin Money Flow bars |
| cmf | `cmf_min` | Chaikin Money Flow floor for the cmf_mode filter |
| cmf | `cmf_max` | Chaikin Money Flow cap for the cmf_mode filter |
| cmf | `cmf_mode` | Chaikin Money Flow filter: above the floor, below the cap, confirm the trade side, or off |
| cog | `cog_bars` | Center of Gravity bars |
| cog | `cog_min` | Center of Gravity floor for the cog_mode filter |
| cog | `cog_max` | Center of Gravity cap for the cog_mode filter |
| cog | `cog_mode` | Center of Gravity filter: above the floor, below the cap, confirm the trade side, or off |
| copper | `copper_days` | SMA days of the copper/gold ratio |
| copper | `copper_mode` | Copper/gold ratio against its SMA: which side needs which regime (off=no filter) |
| credit | `credit_days` | SMA days of the HYG/LQD credit ratio |
| credit | `credit_mode` | Credit ratio (HYG/LQD) against its SMA: which side needs which regime (off=no filter) |
| curve | `curve_min` | 10-year minus 3-month yield threshold for the curve_mode filter |
| curve | `curve_mode` | 10-year minus 3-month yield: which side needs which side of the threshold (off=no filter) |
| dispersion | `dispersion_days` | Lookback days of the cross-sectional dispersion |
| dispersion | `dispersion_min` | Cross-sectional dispersion threshold in percent for the dispersion_mode filter |
| dispersion | `dispersion_mode` | Cross-sectional dispersion over dispersion_days: above or below dispersion_min (off=no filter) |
| dollar | `dollar_vol_bars` | Bars of the dollar volume median |
| dollar | `dollar_vol_min` | Skip entries when the median dollar volume is below this many millions (0=off) |
| dpo | `dpo_bars` | Detrended price oscillator bars |
| dpo | `dpo_min` | Detrended price oscillator threshold in percent for the dpo_mode filter |
| dpo | `dpo_mode` | Detrended price oscillator filter: above the threshold, below the threshold, confirm the trade side, or off |
| dvol | `dvol_max` | Skip entries when the BTC implied volatility (DVOL) close is above this (0=off) |
| dxy | `dxy_days` | SMA days of the dollar index |
| dxy | `dxy_mode` | DXY against its SMA: which side needs which regime (off=no filter) |
| eem | `eem_days` | SMA days of the emerging markets ETF |
| eem | `eem_mode` | EEM against its SMA filter |
| entropy | `entropy_bars` | Return entropy bars |
| entropy | `entropy_min` | Return entropy floor for the entropy_mode filter |
| entropy | `entropy_max` | Return entropy cap for the entropy_mode filter |
| entropy | `entropy_mode` | Return entropy filter: above the floor, below the cap, confirm an ordered tape, or off |
| entry | `entry_hours` | Only take entries that fill in these UTC hours (empty=all) |
| entry | `entry_weekdays` | Only take entries that fill on these ISO weekdays 0..6 (empty=all) |
| eom | `eom_bars` | Ease of Movement bars |
| eom | `eom_min` | Ease of Movement threshold for the eom_mode filter |
| eom | `eom_mode` | Ease of Movement filter: above the threshold, below the threshold, confirm the trade side, or off |
| er | `er_bars` | Kaufman efficiency ratio bars |
| er | `er_min` | Efficiency ratio floor for the er_mode filter |
| er | `er_max` | Efficiency ratio cap for the er_mode filter |
| er | `er_mode` | Kaufman efficiency ratio filter: above the floor or below the cap |
| etf | `etf_days` | Days of the ETF net flow sum |
| etf | `etf_mode` | ETF net flow over the days: which side needs which regime (off=no filter) |
| eth | `eth_btc_corr_days` | Days of daily returns for the ETH/BTC correlation |
| eth | `eth_btc_corr_max` | Skip entries when the BTC/ETH correlation is above this (0=off) |
| eth | `eth_btc_corr_min` | Skip entries when the BTC/ETH correlation is below this (0=off) |
| ethbtc | `ethbtc_mode` | ETH/BTC against its SMA(200): which side needs which regime (off=no filter) |
| excluded | `excluded_weekdays` | UTC weekdays with no new entries (0=Monday .. 6=Sunday) |
| excluded | `excluded_entry_weekdays` | UTC weekdays with no new entries at the fill bar (0=Monday .. 6=Sunday) |
| excluded | `excluded_entry_months` | UTC months with no new entries at the fill bar (1=January .. 12=December) |
| excluded | `excluded_entry_hours` | UTC hours with no new entries at the fill bar (0..23) |
| excluded | `excluded_entry_days` | UTC days of the month with no new entries at the fill bar (1..31) |
| filter | `filter` | Trend filter bars (0=off) |
| filter | `filter_days` | Trend filter in days (0=off; overrides filter bars) |
| filter | `filter_slope_bars` | Bars back for the trend filter slope check (0=off) |
| filter | `ma_sep_fast` | Fast SMA bars for the MA separation filter |
| filter | `ma_sep_min` | Skip entries when the fast SMA is closer than this percent to the trend filter SMA (0=off) |
| fisher | `fisher_bars` | Fisher transform bars |
| fisher | `fisher_min` | Fisher transform threshold for the fisher_mode filter |
| fisher | `fisher_mode` | Fisher transform filter: above the threshold, below the threshold, confirm the trade side, or off |
| force | `force_bars` | Elder Force Index EMA bars |
| force | `force_min` | Elder Force Index threshold for the force_mode filter |
| force | `force_mode` | Elder Force Index filter: above the threshold, below the threshold, confirm the trade side, or off |
| funding | `funding_max_bps` | Skip longs when the funding rate is above this many bps and shorts when below minus this (0=off) |
| funding | `funding_oi_bps` | Extreme funding in bps for the combined funding and open interest filter (0=off) |
| funding | `funding_oi_change` | Min BTC open interest 24h change % for the combined funding and open interest filter (0=off) |
| gk | `gk_bars` | Garman-Klass volatility bars |
| gk | `gk_min` | Garman-Klass volatility floor in percent for the gk_mode filter |
| gk | `gk_max` | Garman-Klass volatility cap in percent for the gk_mode filter |
| gk | `gk_mode` | Garman-Klass volatility filter: above the floor or below the cap |
| gold | `gold_days` | SMA days of gold |
| gold | `gold_mode` | Gold against its SMA: which side needs which regime (off=no filter) |
| halving | `halving_days` | Days since the last halving threshold for the halving_mode filter |
| halving | `halving_mode` | Halving cycle filter: only trade after (above) or within (below) this many days of a halving |
| high | `high_dist_max` | Skip longs when the close is more than this percent below its 365-day high and shorts when more than this percent above its 365-day low (0=off) |
| hurst | `hurst_bars` | Hurst exponent bars |
| hurst | `hurst_min` | Hurst exponent threshold for the hurst_mode filter |
| hurst | `hurst_max` | Hurst exponent cap for the hurst_mode filter |
| hurst | `hurst_mode` | Hurst exponent filter: above the threshold, below the cap, confirm a persistent tape, or off |
| hyg | `hyg_days` | SMA days of the high yield credit ETF |
| hyg | `hyg_mode` | HYG against its SMA filter |
| ichi | `ichi_tenkan` | Ichimoku tenkan bars |
| ichi | `ichi_kijun` | Ichimoku kijun bars |
| ichi | `ichi_senkou` | Ichimoku senkou span bars |
| ichi | `ichi_mode` | Ichimoku cloud filter: above the cloud, below the cloud, confirm the trade side, or off |
| keltner | `keltner_bars` | Keltner channel EMA bars |
| keltner | `keltner_mult` | Keltner channel ATR multiple |
| keltner | `keltner_min` | Keltner channel position floor for the keltner_mode filter |
| keltner | `keltner_max` | Keltner channel position cap for the keltner_mode filter |
| keltner | `keltner_mode` | Keltner channel filter: above the floor, below the cap, confirm the trade side, or off |
| klinger | `klinger_fast` | Klinger volume oscillator fast EMA bars |
| klinger | `klinger_slow` | Klinger volume oscillator slow EMA bars |
| klinger | `klinger_signal` | Klinger volume oscillator signal EMA bars |
| klinger | `klinger_min` | Klinger oscillator threshold for the klinger_mode filter |
| klinger | `klinger_mode` | Klinger volume oscillator filter: above the threshold, below the threshold, confirm the trade side, or off |
| kst | `kst_signal` | Know Sure Thing signal SMA bars |
| kst | `kst_min` | Know Sure Thing threshold for the kst_mode filter |
| kst | `kst_mode` | Know Sure Thing filter: above the threshold, below the threshold, confirm the trade side, or off |
| long | `long_only` | Take long breakouts only |
| macd | `macd_fast` | MACD fast EMA bars |
| macd | `macd_slow` | MACD slow EMA bars |
| macd | `macd_signal` | MACD signal EMA bars |
| macd | `macd_mode` | MACD histogram filter: above, below, confirm the trade side, or off |
| mass | `mass_bars` | Mass index sum bars |
| mass | `mass_min` | Mass index floor for the mass_mode filter |
| mass | `mass_max` | Mass index cap for the mass_mode filter |
| mass | `mass_mode` | Mass index filter: above the floor or below the cap |
| max | `max_breakout_atr` | Maximum close beyond the channel edge, in ATR (0=off) |
| mfi | `mfi_bars` | Money Flow Index bars |
| mfi | `mfi_min` | MFI floor for the mfi_mode filter |
| mfi | `mfi_max` | MFI cap for the mfi_mode filter |
| mfi | `mfi_mode` | Money Flow Index filter: above the floor, below the cap, confirm the trade side, or off |
| min | `min_breakout_atr` | Minimum close beyond the channel edge, in ATR |
| momentum | `momentum_days` | Momentum lookback in calendar days (0=off) |
| momentum | `momentum_min` | Min absolute return % over the momentum lookback |
| move | `move_days` | SMA days of the MOVE index |
| move | `move_mode` | MOVE index against its SMA filter |
| obv | `obv_bars` | SMA bars of the on-balance volume |
| obv | `obv_mode` | OBV against its SMA: above or below for all entries, confirm for longs above and shorts below (off=no filter) |
| oi | `oi_change_max` | Skip entries when BTC open interest 24h change % is above this (0=off) |
| oi | `oi_percentile_max` | Skip entries when BTC open interest percentile over a year is above this (0=off) |
| oi | `oi_percentile_min` | Skip entries when BTC open interest percentile over a year is below this (0=off) |
| oil | `oil_days` | SMA days of WTI crude oil |
| oil | `oil_mode` | WTI oil against its SMA filter |
| parkinson | `parkinson_bars` | Parkinson volatility bars |
| parkinson | `parkinson_min` | Parkinson volatility floor in percent for the parkinson_mode filter |
| parkinson | `parkinson_max` | Parkinson volatility cap in percent for the parkinson_mode filter |
| parkinson | `parkinson_mode` | Parkinson volatility filter: only trade above the floor or below the cap |
| psar | `psar_step` | Parabolic SAR acceleration step |
| psar | `psar_max` | Parabolic SAR maximum acceleration |
| psar | `psar_mode` | Parabolic SAR filter: up only, down only, confirm the trade side, or off |
| pvt | `pvt_bars` | Price Volume Trend SMA bars |
| pvt | `pvt_min` | Price Volume Trend threshold in percent for the pvt_mode filter |
| pvt | `pvt_mode` | Price Volume Trend filter: above the threshold, below the threshold, confirm the trade side, or off |
| realized | `realized_skew_bars` | Realized skewness bars |
| realized | `realized_skew_min` | Realized skewness threshold for the realized_skew_mode filter |
| realized | `realized_skew_mode` | Realized skewness filter: above the threshold or below it |
| roc | `roc_bars` | Rate of change bars |
| roc | `roc_min` | Rate of change floor in percent for the roc_mode filter |
| roc | `roc_max` | Rate of change cap in percent for the roc_mode filter |
| roc | `roc_mode` | Rate of change filter: above the floor, below the cap, confirm the trade side, or off |
| rr | `rr` | Target in multiples of risk |
| rsi | `rsi_period` | RSI filter period (0=off) |
| rsi | `rsi_min` | Minimum RSI allowed |
| rsi | `rsi_max` | Maximum RSI allowed |
| rsi | `rsi_div_bars` | Bars of the RSI divergence window (0=off) |
| rsi | `rsi_div_min` | Min RSI gap in points for a divergence to block the entry (0=any gap) |
| rut | `rut_days` | SMA days of the Russell 2000 |
| rut | `rut_mode` | Russell 2000 against its SMA filter |
| rvi | `rvi_bars` | Relative Vigor Index bars |
| rvi | `rvi_min` | Relative Vigor Index threshold for the rvi_mode filter |
| rvi | `rvi_mode` | Relative Vigor Index filter: above the threshold, below it, confirm the trade side, or off |
| skew | `skew_days` | SMA days of the SKEW index |
| skew | `skew_mode` | SKEW index against its SMA filter |
| slv | `slv_days` | SMA days of the silver ETF |
| slv | `slv_mode` | SLV against its SMA filter |
| smh | `smh_days` | SMA days of the semiconductor ETF |
| smh | `smh_mode` | SMH against its SMA filter |
| spx | `spx_corr_days` | Days of daily returns for the SPX correlation |
| spx | `spx_corr_max` | Skip entries when the SPX correlation is above this (0=off) |
| spx | `spx_corr_min` | Skip entries when the SPX correlation is below this (0=off) |
| spx | `spx_days` | SMA days of the S&P 500 |
| spx | `spx_mode` | S&P 500 against its SMA: which side needs which regime (off=no filter) |
| squeeze | `squeeze_bars` | Bars in the squeeze window (0=off) |
| squeeze | `squeeze_lookback` | Bars of squeeze history for the percentile |
| squeeze | `squeeze_max` | Skip entries when the squeeze percentile is above this (0=off) |
| squeeze | `squeeze_min` | Skip entries when the squeeze percentile is below this (0=off) |
| stables | `stables_days` | Days of the stablecoin supply change |
| stables | `stables_mode` | Stablecoin supply change over the days: which side needs which regime (off=no filter) |
| stoch | `stoch_k` | Stochastic %K bars |
| stoch | `stoch_d` | Stochastic %D bars |
| stoch | `stoch_min` | Stochastic %K floor for the stoch_mode filter |
| stoch | `stoch_max` | Stochastic %K cap for the stoch_mode filter |
| stoch | `stoch_mode` | Stochastic filter: above the floor, below the cap, confirm the trade side, or off |
| stochrsi | `stochrsi_bars` | Stochastic RSI bars |
| stochrsi | `stochrsi_min` | Stochastic RSI floor for the stochrsi_mode filter |
| stochrsi | `stochrsi_max` | Stochastic RSI cap for the stochrsi_mode filter |
| stochrsi | `stochrsi_mode` | Stochastic RSI filter: above the floor, below the cap, confirm the trade side, or off |
| stop | `stop_atr` | Stop on multiples of ATR |
| stop | `stop_mode` | Stop at a multiple of ATR or at the opposite channel edge |
| streak | `streak_max` | Skip entries when the last N bars all closed in the trade direction (0=off) |
| supertrend | `supertrend_bars` | Supertrend ATR bars |
| supertrend | `supertrend_mult` | Supertrend ATR multiple |
| supertrend | `supertrend_mode` | Supertrend filter: up only, down only, confirm the trade side, or off |
| taker | `taker_min` | Taker buy/sell volume ratio threshold: above, below or confirm (longs need at least this, shorts at most its inverse) |
| taker | `taker_mode` | Taker buy/sell ratio: above or below for all entries, confirm for longs above and shorts below (off=no filter) |
| target | `target_mode` | fixed: exit at the rr target; trailing: no target, the trailing stop closes the trade |
| tlt | `tlt_days` | SMA days of the long bond ETF |
| tlt | `tlt_mode` | TLT against its SMA filter |
| top | `top_trader_level` | Top trader long/short ratio threshold for the top_trader_mode filter |
| top | `top_trader_mode` | Top trader long/short ratio: which side needs which side of the level (off=no filter) |
| trail | `trail_atr_k` | ATR trailing stop multiple (0=off) |
| trix | `trix_bars` | TRIX triple EMA bars |
| trix | `trix_min` | TRIX floor in percent for the trix_mode filter |
| trix | `trix_mode` | TRIX filter: above the floor, below the floor, confirm the trade side, or off |
| ttm | `ttm_bars` | TTM squeeze Bollinger and Keltner bars |
| ttm | `ttm_k` | TTM squeeze Bollinger standard deviation multiple |
| ttm | `ttm_kc_mult` | TTM squeeze Keltner ATR multiple |
| ttm | `ttm_mode` | TTM squeeze filter: only trade while the squeeze is on, only when it is off, or off |
| ulcer | `ulcer_bars` | Ulcer index bars |
| ulcer | `ulcer_min` | Ulcer index floor for the ulcer_mode filter |
| ulcer | `ulcer_max` | Ulcer index cap for the ulcer_mode filter |
| ulcer | `ulcer_mode` | Ulcer index filter: above the floor or below the cap |
| usdjpy | `usdjpy_days` | SMA days of the dollar-yen pair |
| usdjpy | `usdjpy_mode` | USDJPY against its SMA filter |
| vix | `vix_max` | Skip entries when the VIX close is above this (0=off) |
| vix | `vix_term_min` | VIX/VIX3M ratio threshold for the vix_term_mode filter |
| vix | `vix_term_mode` | VIX term structure filter: skip when the VIX/VIX3M ratio is above or below the threshold |
| vix9d | `vix9d_min` | VIX9D/VIX ratio threshold for the vix9d_mode filter |
| vix9d | `vix9d_mode` | VIX9D term structure filter: skip when the VIX9D/VIX ratio is above or below the threshold |
| vol | `vol_period` | Volume SMA period (0=off) |
| vol | `vol_mult` | Min volume as multiple of its SMA |
| vol | `vol_percentile_max` | Skip entries when BTC 30-day realized volatility percentile over 1 year is above this (0=off) |
| vol | `vol_percentile_min` | Skip entries when BTC 30-day realized volatility percentile over 1 year is below this (0=off) |
| vol | `vol_rank_bars` | Bars of the relative volume window |
| vol | `vol_rank_min` | Skip entries when the bar volume percentile is below this (0=off) |
| vol | `vol_rank_max` | Skip entries when the bar volume percentile is above this (0=off) |
| vortex | `vortex_bars` | Vortex oscillator bars |
| vortex | `vortex_min` | Vortex oscillator threshold for the vortex_mode filter |
| vortex | `vortex_mode` | Vortex filter: oscillator above the threshold, below the threshold, confirm the trade side, or off |
| vrp | `vrp_days` | Days of realized volatility for the variance risk premium |
| vrp | `vrp_min` | Variance risk premium threshold in vol points for the vrp_mode filter |
| vrp | `vrp_mode` | Variance risk premium filter: above the threshold or below it |
| vvix | `vvix_days` | SMA days of the VVIX index |
| vvix | `vvix_mode` | VVIX against its SMA filter |
| vwap | `vwap_bars` | VWAP lookback bars |
| vwap | `vwap_max` | Skip longs when the close is more than this percent above the VWAP and shorts when more than this percent below (0=off) |
| vxn | `vxn_min` | VXN/VIX ratio threshold for the vxn_mode filter |
| vxn | `vxn_mode` | VXN/VIX ratio filter: skip when the tech implied volatility ratio is above or below the threshold |
| wgmi | `wgmi_days` | SMA days of the crypto miners ETF |
| wgmi | `wgmi_mode` | WGMI against its SMA filter |
| wick | `wick_max` | Skip entries when the wick against the trade side is above this percent of the bar range (0=off) |
| willr | `willr_bars` | Williams %R bars |
| willr | `willr_min` | Williams %R floor for the willr_mode filter |
| willr | `willr_max` | Williams %R cap for the willr_mode filter |
| willr | `willr_mode` | Williams %R filter: above the floor, below the cap, confirm the trade side, or off |
| xs | `xs_momentum_days` | Cross-sectional momentum lookback in days (0=off) |
| xs | `xs_momentum_min` | Min cross-sectional momentum percentile for longs, mirrored for shorts (0=off) |
| xs | `xs_mode` | with: longs in the top and shorts in the bottom; against: the reverse |
| yield | `yield_days` | SMA days of the 10-year Treasury yield |
| yield | `yield_mode` | 10-year yield against its SMA: which side needs which regime (off=no filter) |
| zscore | `zscore_bars` | Z-score bars |
| zscore | `zscore_min` | Z-score floor for the zscore_mode filter |
| zscore | `zscore_max` | Z-score cap for the zscore_mode filter |
| zscore | `zscore_mode` | Z-score filter: above the floor, below the cap, confirm the trade side, or off |
