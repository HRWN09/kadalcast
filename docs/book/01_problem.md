# Chapter 1: The problem

## 1.1 The ocean is a heat battery
Sea water stores heat far better than air. The top few metres of the ocean hold as much heat as the whole atmosphere
above them, which makes sea-surface temperature (**SST**) slow-moving and *persistent*. Remember that word: it is the
reason SST forecasting is possible at all, and also the reason simple forecasts are hard to beat.

## 1.2 What is a marine heatwave?
A **marine heatwave (MHW)** is a stretch of days when the sea is unusually warm *for that place and that time of year*.
"Unusually" is made precise in Chapter 3: warmer than 90% of the historical values for that calendar day, for at
least five days in a row (Hobday et al., 2016). Two points matter:

* It is **relative to the season**. 29 °C in May off Malpe may be normal, while 29 °C in August (when the monsoon
  normally cools the sea) can be a heatwave.
* It is **relative to place**. Each 25 km cell has its own threshold.

## 1.3 Why the Karnataka coast?
The south-eastern Arabian Sea supports one of India's richest pelagic fisheries: oil sardine (ಬೂತಾಯಿ), Indian mackerel
(ಬಂಗುಡೆ) and anchovies, landed at Malpe, Gangolli, Mangaluru, Karwar and Kerala's harbours. These small fish live near
the surface and follow cool, food-rich upwelled water. When the surface overheats they move deeper, further offshore or
away, and catches swing wildly. Corals at **Netrani Island** (Karnataka's only coral patch) and the **Lakshadweep**
atolls bleach when heat builds up.

KadalCast's own analysis (Chapter 3) shows the problem is getting worse fast: the Karnataka shelf spent about
**13 days a year** in heatwave conditions in 1982–1991 and about **133 days a year** in 2017–2026. In 2026, a
*Severe* heatwave began on 16 April and was still running on 18 December, **247 days** later.

## 1.4 What already exists, and the gap
India's **INCOIS** (Indian National Centre for Ocean Information Services) publishes heatwave *monitoring* (what is
happening now, with Watch/Alert/Warning levels) and sends **Potential Fishing Zone** advisories by SMS, including in
Kannada, to around 8 lakh fishers. What is not openly available is a **verified, probabilistic forecast weeks ahead,
per harbour**, that works on a cheap phone with poor network. That is KadalCast's niche. It is designed to *complement*
INCOIS, uses the same level names, and always tells users to follow official advisories.

## 1.5 What "forecasting" means in this project
On an **issue date** *t* (the newest day of satellite data), the system predicts each of the next 28 days
(the **leads** L = 1…28). For every one of 9,145 ocean cells and every lead, it gives:

* the expected **SST anomaly** (how far above or below normal), and its uncertainty;
* the **probability** that the cell is in heatwave conditions (above the 90th-percentile threshold);
* the probabilities of the INCOIS-style **Alert** (+0.5 °C above threshold) and **Warning** (+1 °C) levels.

For people, this is summarised per harbour as "chance of heatwave conditions in week 1, 2, 3, 4", in Kannada and English.

## 1.6 Why probabilities, not yes/no?
A forecaster that says "heatwave: yes" is either right or wrong. One that says "70% chance" can be **checked
statistically**: across all the days it said 70%, did heatwaves happen about 70% of the time? That property is
**calibration** (Chapter 6). Probabilities also let users decide. A reef monitor might act at 40%, while a boat owner
might wait for 70%.

## 1.7 The design goals
1. **Real data only**: NOAA's reference satellite product, the full 45-year record.
2. **Honest skill**: strict time-based splits and strong baselines. The test years are never touched during training or tuning.
3. **Useful where it matters**: per-harbour forecasts, Kannada, SMS-length text, works offline on budget phones.
4. **Cheap to run forever**: no GPU, no paid servers. A daily GitHub Action produces a static website.

## 1.8 Checkpoint
You should now be able to explain, in two sentences each: what a marine heatwave is, why the Karnataka coast cares,
what INCOIS already does, and what exactly KadalCast predicts.
